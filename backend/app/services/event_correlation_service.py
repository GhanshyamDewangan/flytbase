import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import (
    DetectedObject,
    Event,
    EventObservation,
    ObjectObservation,
)
from app.schemas.perception import PerceivedObject, PerceptionResult
from app.schemas.simulation import FrameInput


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class TemporalEventCorrelationService:
    """
    Correlates object observations across consecutive frames into logical security events.
    Distinguishes controlled simulation entity identities from ambiguous observations.
    """

    CORRELATION_WINDOW_MINUTES = 20

    def correlate_frame_observations(
        self,
        db: Session,
        frame: FrameInput,
        perception: PerceptionResult,
        detected_objects: list[DetectedObject],
        monitored_zone: str,
    ) -> list[Event]:
        observed_at = _ensure_utc(frame.timestamp)
        primary_activity = (
            perception.activities[0].activity_type if perception.activities else "observation"
        )
        touched_events: list[Event] = []

        for det_obj, perc_obj in zip(detected_objects, perception.objects, strict=False):
            if perc_obj.object_type == "unknown":
                continue

            entity_key, tracking_conf = self._resolve_entity_key(frame, perc_obj)
            obs = ObjectObservation(
                frame_id=frame.frame_id,
                detected_object_id=det_obj.id,
                entity_key=entity_key,
                object_type=perc_obj.object_type,
                activity_type=primary_activity,
                description=frame.description,
                zone=monitored_zone,
                tracking_confidence=tracking_conf,
                observed_at=observed_at,
            )
            db.add(obs)
            db.flush()

            event = self._attach_to_event(db, obs, perc_obj)
            if event not in touched_events:
                touched_events.append(event)

        return touched_events

    def _resolve_entity_key(
        self, frame: FrameInput, obj: PerceivedObject
    ) -> tuple[str, str]:
        if obj.entity_hint:
            return obj.entity_hint, "controlled"

        if obj.object_type == "vehicle":
            parts = [p for p in (obj.color, obj.brand, obj.model, obj.category) if p]
            if obj.brand or obj.color:
                slug = "-".join(p.lower().replace(" ", "-") for p in parts)
                return f"veh:{slug}", "attribute_matched"
            return f"veh:unidentified-{frame.frame_id.lower()}", "low"

        if obj.object_type == "person":
            return f"person:unidentified-{frame.frame_id.lower()}", "low"

        return f"{obj.object_type}:{frame.frame_id.lower()}", "low"

    def _attach_to_event(
        self, db: Session, obs: ObjectObservation, obj: PerceivedObject
    ) -> Event:
        window_start = obs.observed_at - timedelta(minutes=self.CORRELATION_WINDOW_MINUTES)

        existing_event = None
        if obs.tracking_confidence != "low":
            existing_event = db.scalar(
                select(Event)
                .where(
                    Event.entity_key == obs.entity_key,
                    Event.status == "active",
                    Event.end_time >= window_start,
                )
                .order_by(Event.end_time.desc())
            )

        if existing_event is None:
            event_id = f"EVT-{uuid.uuid4().hex[:8].upper()}"
            event_type = (
                "vehicle_activity" if obs.object_type == "vehicle" else "person_activity"
            )
            title = self._build_title(obj, obs.zone)
            summary = self._build_summary(obj, [obs.zone], 1, obs.description)
            event = Event(
                event_id=event_id,
                event_type=event_type,
                entity_key=obs.entity_key,
                title=title,
                summary=summary,
                primary_zone=obs.zone,
                zones_visited=[obs.zone],
                status="active",
                severity_hint="info",
                confidence=obj.confidence,
                observation_count=1,
                start_time=obs.observed_at,
                end_time=obs.observed_at,
                extra_data={"tracking_confidence": obs.tracking_confidence},
            )
            db.add(event)
            db.flush()
            db.add(
                EventObservation(
                    event_id=event.event_id,
                    observation_id=obs.id,
                    sequence_order=1,
                )
            )
            db.flush()
            return event

        # Update existing correlated event
        zones = list(existing_event.zones_visited or [])
        if obs.zone not in zones:
            zones.append(obs.zone)
        existing_event.zones_visited = zones
        existing_event.observation_count += 1
        existing_event.end_time = max(_ensure_utc(existing_event.end_time), obs.observed_at)
        existing_event.summary = self._build_summary(
            obj, zones, existing_event.observation_count, obs.description
        )
        db.add(
            EventObservation(
                event_id=existing_event.event_id,
                observation_id=obs.id,
                sequence_order=existing_event.observation_count,
            )
        )
        db.flush()
        return existing_event

    @staticmethod
    def _build_title(obj: PerceivedObject, zone: str) -> str:
        if obj.object_type == "vehicle":
            desc = " ".join(p for p in (obj.color, obj.brand, obj.model, obj.category) if p)
            return f"{desc.title()} Activity — {zone}"
        if obj.object_type == "person":
            return f"Person Activity — {zone}"
        return f"{obj.category.title()} Observation — {zone}"

    @staticmethod
    def _build_summary(
        obj: PerceivedObject, zones: list[str], count: int, latest_desc: str
    ) -> str:
        if obj.object_type == "vehicle":
            label = " ".join(p for p in (obj.color, obj.brand, obj.model) if p) or obj.category
            if len(zones) == 1:
                return (
                    f"The {label} was observed in {zones[0]} ({count} observation"
                    f"{'s' if count > 1 else ''}). Latest: {latest_desc}"
                )
            path = " -> ".join(zones)
            return (
                f"The {label} was tracked across {path} ({count} correlated observations). "
                f"Latest: {latest_desc}"
            )
        if len(zones) == 1:
            return (
                f"A person was observed in {zones[0]} across {count} frame"
                f"{'s' if count > 1 else ''}. Latest: {latest_desc}"
            )
        return (
            f"A person was observed across {' -> '.join(zones)} ({count} correlated frames). "
            f"Latest: {latest_desc}"
        )
