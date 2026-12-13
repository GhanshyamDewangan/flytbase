import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.intelligence import Alert, AlertRule, Event, EventObservation, ObjectObservation


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_nighttime(ts: datetime, start_hour: int, end_hour: int) -> bool:
    """Return True if timestamp hour falls within configured nighttime window."""
    hour = _ensure_utc(ts).hour
    if start_hour > end_hour:
        return hour >= start_hour or hour < end_hour
    return start_hour <= hour < end_hour


class SecurityRuleEngine:
    """
    Deterministic, explainable security rule evaluator.
    Reads configurable rules from `alert_rules` and enforces duplicate alert suppression.
    """

    def evaluate(
        self,
        db: Session,
        events: list[Event],
        current_frame_id: str,
        observed_at: datetime,
    ) -> list[Alert]:
        rules = db.scalars(select(AlertRule).where(AlertRule.enabled.is_(True))).all()
        created_alerts: list[Alert] = []
        ts = _ensure_utc(observed_at)

        for event in events:
            frame_ids = self._get_event_frame_ids(db, event.event_id, current_frame_id)
            for rule in rules:
                alert = self._evaluate_rule(db, rule, event, frame_ids, ts)
                if alert is not None:
                    created_alerts.append(alert)

        return created_alerts

    def _evaluate_rule(
        self,
        db: Session,
        rule: AlertRule,
        event: Event,
        frame_ids: list[str],
        ts: datetime,
    ) -> Alert | None:
        params = rule.parameters or {}

        if rule.rule_type == "loitering" and event.event_type == "person_activity":
            target_zone = params.get("zone", "Main Gate")
            min_sec = int(params.get("min_duration_seconds", 300))
            night_start = int(params.get("night_start_hour", 22))
            night_end = int(params.get("night_end_hour", 6))

            if target_zone not in (event.zones_visited or []):
                return None
            if not is_nighttime(ts, night_start, night_end):
                return None

            duration = (_ensure_utc(event.end_time) - _ensure_utc(event.start_time)).total_seconds()
            if duration >= min_sec:
                dedup_key = f"{rule.rule_id}:{event.event_id}"
                return self._create_alert_if_not_suppressed(
                    db=db,
                    rule=rule,
                    dedup_key=dedup_key,
                    title=f"Nighttime Loitering at {target_zone}",
                    description=(
                        f"Person remained in {target_zone} for {int(duration)}s "
                        f"during nighttime hours ({night_start:02d}:00-{night_end:02d}:00)."
                    ),
                    location=target_zone,
                    reason=(
                        f"Duration {int(duration)}s >= threshold {min_sec}s in {target_zone} "
                        f"at {ts.strftime('%H:%M UTC')}."
                    ),
                    event_ids=[event.event_id],
                    frame_ids=frame_ids,
                    triggered_at=ts,
                )

        elif rule.rule_type == "restricted_entry" and event.event_type == "person_activity":
            restricted_zones = params.get("restricted_zones", ["Warehouse"])
            matched_zones = [z for z in (event.zones_visited or []) if z in restricted_zones]
            if matched_zones:
                loc = matched_zones[0]
                dedup_key = f"{rule.rule_id}:{event.event_id}:{loc}"
                return self._create_alert_if_not_suppressed(
                    db=db,
                    rule=rule,
                    dedup_key=dedup_key,
                    title=f"Restricted Area Entry — {loc}",
                    description=f"Person detected in restricted zone '{loc}'.",
                    location=loc,
                    reason=f"Person activity correlated in restricted zone '{loc}' ({event.event_id}).",
                    event_ids=[event.event_id],
                    frame_ids=frame_ids,
                    triggered_at=ts,
                )

        elif rule.rule_type == "boundary_night_activity" and event.event_type == "person_activity":
            target_zone = params.get("zone", "Boundary Area")
            night_start = int(params.get("night_start_hour", 22))
            night_end = int(params.get("night_end_hour", 6))

            if target_zone in (event.zones_visited or []) and is_nighttime(ts, night_start, night_end):
                dedup_key = f"{rule.rule_id}:{event.event_id}"
                return self._create_alert_if_not_suppressed(
                    db=db,
                    rule=rule,
                    dedup_key=dedup_key,
                    title=f"Nighttime Boundary Activity — {target_zone}",
                    description=(
                        f"Person detected near {target_zone} during restricted nighttime hours."
                    ),
                    location=target_zone,
                    reason=(
                        f"Person activity in {target_zone} at {ts.strftime('%H:%M UTC')} "
                        f"within restricted window {night_start:02d}:00-{night_end:02d}:00."
                    ),
                    event_ids=[event.event_id],
                    frame_ids=frame_ids,
                    triggered_at=ts,
                )

        elif rule.rule_type == "repeated_vehicle" and event.event_type == "vehicle_activity":
            if event.entity_key.startswith("veh:unidentified"):
                return None
            min_entries = int(params.get("min_entries", 2))
            matching_events = db.scalars(
                select(Event).where(Event.entity_key == event.entity_key)
            ).all()
            entry_observations = db.scalars(
                select(ObjectObservation).where(
                    ObjectObservation.entity_key == event.entity_key,
                    ObjectObservation.activity_type == "vehicle_entering",
                )
            ).all()

            distinct_entries = max(len(matching_events), len(entry_observations))
            if distinct_entries >= min_entries:
                dedup_key = f"{rule.rule_id}:{event.entity_key}"
                all_event_ids = [e.event_id for e in matching_events]
                all_frames = sorted(
                    {o.frame_id for o in entry_observations} | set(frame_ids)
                )
                return self._create_alert_if_not_suppressed(
                    db=db,
                    rule=rule,
                    dedup_key=dedup_key,
                    title=f"Repeated Vehicle Entry ({event.entity_key})",
                    description=(
                        f"Identifiable vehicle '{event.entity_key}' observed entering the property "
                        f"{distinct_entries} times. Logged for situational awareness (non-threat)."
                    ),
                    location=event.primary_zone,
                    reason=(
                        f"Entity '{event.entity_key}' reached {distinct_entries} entry observations "
                        f"(threshold: {min_entries})."
                    ),
                    event_ids=all_event_ids,
                    frame_ids=all_frames,
                    triggered_at=ts,
                )

        return None

    def _create_alert_if_not_suppressed(
        self,
        *,
        db: Session,
        rule: AlertRule,
        dedup_key: str,
        title: str,
        description: str,
        location: str,
        reason: str,
        event_ids: list[str],
        frame_ids: list[str],
        triggered_at: datetime,
    ) -> Alert | None:
        settings = get_settings()
        window_start = triggered_at - timedelta(seconds=settings.alert_dedup_window_seconds)

        existing = db.scalar(
            select(Alert)
            .where(
                Alert.dedup_key == dedup_key,
                Alert.triggered_at >= window_start,
            )
            .order_by(Alert.triggered_at.desc())
        )
        if existing is not None:
            # Update supporting frames/events on existing alert instead of creating a duplicate
            merged_frames = sorted(set(existing.supporting_frame_ids or []) | set(frame_ids))
            merged_events = sorted(set(existing.related_event_ids or []) | set(event_ids))
            existing.supporting_frame_ids = merged_frames
            existing.related_event_ids = merged_events
            db.flush()
            return None

        alert = Alert(
            alert_id=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            rule_id=rule.rule_id,
            dedup_key=dedup_key,
            title=title,
            description=description,
            severity=rule.severity,
            status="active",
            location=location,
            reason=reason,
            related_event_ids=event_ids,
            supporting_frame_ids=frame_ids,
            triggered_at=triggered_at,
        )
        db.add(alert)
        db.flush()
        return alert

    @staticmethod
    def _get_event_frame_ids(
        db: Session, event_id: str, current_frame_id: str
    ) -> list[str]:
        rows = db.scalars(
            select(ObjectObservation.frame_id)
            .join(EventObservation, EventObservation.observation_id == ObjectObservation.id)
            .where(EventObservation.event_id == event_id)
        ).all()
        return sorted(set(rows) | {current_frame_id})
