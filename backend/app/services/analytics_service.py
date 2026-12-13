from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.intelligence import Alert, DetectedObject, Event, ObjectObservation
from app.models.surveillance import VideoFrame
from app.schemas.surveillance import (
    ActivityBucketOut,
    AlertAnalyticsOut,
    AnalyticsOverviewOut,
    VehicleActivityOut,
)


class AnalyticsService:
    """Computes live operational metrics strictly from persisted database records."""

    def get_overview(self, db: Session) -> AnalyticsOverviewOut:
        total_frames = db.scalar(select(func.count(VideoFrame.frame_id))) or 0
        total_events = db.scalar(select(func.count(Event.event_id))) or 0
        vehicles_detected = (
            db.scalar(
                select(func.count(DetectedObject.id)).where(DetectedObject.object_type == "vehicle")
            )
            or 0
        )
        persons_detected = (
            db.scalar(
                select(func.count(DetectedObject.id)).where(DetectedObject.object_type == "person")
            )
            or 0
        )
        active_alerts = (
            db.scalar(select(func.count(Alert.alert_id)).where(Alert.status == "active")) or 0
        )
        high_priority = (
            db.scalar(
                select(func.count(Alert.alert_id)).where(
                    Alert.severity == "high", Alert.status != "resolved"
                )
            )
            or 0
        )
        incomplete_frames = (
            db.scalar(
                select(func.count(VideoFrame.frame_id)).where(
                    VideoFrame.context_status != "complete"
                )
            )
            or 0
        )

        zone_rows = db.execute(
            select(VideoFrame.monitored_zone, func.count(VideoFrame.frame_id)).group_by(
                VideoFrame.monitored_zone
            )
        ).all()
        zone_distribution = {zone: count for zone, count in zone_rows}

        obj_rows = db.execute(
            select(DetectedObject.category, func.count(DetectedObject.id)).group_by(
                DetectedObject.category
            )
        ).all()
        object_distribution = {cat: count for cat, count in obj_rows}

        return AnalyticsOverviewOut(
            total_frames=total_frames,
            total_events=total_events,
            vehicles_detected=vehicles_detected,
            persons_detected=persons_detected,
            active_alerts=active_alerts,
            high_priority_incidents=high_priority,
            incomplete_context_frames=incomplete_frames,
            zone_distribution=zone_distribution,
            object_distribution=object_distribution,
        )

    def get_activity_by_zone(self, db: Session) -> list[ActivityBucketOut]:
        frames_by_zone = dict(
            db.execute(
                select(VideoFrame.monitored_zone, func.count(VideoFrame.frame_id)).group_by(
                    VideoFrame.monitored_zone
                )
            ).all()
        )
        events_by_zone = dict(
            db.execute(
                select(Event.primary_zone, func.count(Event.event_id)).group_by(Event.primary_zone)
            ).all()
        )
        alerts_by_zone = dict(
            db.execute(
                select(Alert.location, func.count(Alert.alert_id)).group_by(Alert.location)
            ).all()
        )

        all_zones = sorted(set(frames_by_zone) | set(events_by_zone) | set(alerts_by_zone))
        return [
            ActivityBucketOut(
                label=z,
                frames=frames_by_zone.get(z, 0),
                events=events_by_zone.get(z, 0),
                alerts=alerts_by_zone.get(z, 0),
            )
            for z in all_zones
        ]

    def get_vehicle_activity(self, db: Session) -> list[VehicleActivityOut]:
        obs_rows = db.scalars(
            select(ObjectObservation)
            .where(ObjectObservation.object_type == "vehicle")
            .order_by(ObjectObservation.observed_at.asc())
        ).all()

        grouped: dict[str, list[ObjectObservation]] = defaultdict(list)
        for row in obs_rows:
            grouped[row.entity_key].append(row)

        results: list[VehicleActivityOut] = []
        for entity_key, items in grouped.items():
            det = db.get(DetectedObject, items[0].detected_object_id) if items[0].detected_object_id else None
            zones = list(dict.fromkeys(i.zone for i in items))
            results.append(
                VehicleActivityOut(
                    entity_key=entity_key,
                    category=det.category if det else "vehicle",
                    color=det.color if det else None,
                    brand=det.brand if det else None,
                    model=det.model if det else None,
                    observation_count=len(items),
                    zones_visited=zones,
                    first_seen=items[0].observed_at,
                    last_seen=items[-1].observed_at,
                )
            )
        return sorted(results, key=lambda x: x.observation_count, reverse=True)

    def get_alert_analytics(self, db: Session) -> AlertAnalyticsOut:
        total = db.scalar(select(func.count(Alert.alert_id))) or 0
        by_sev = dict(
            db.execute(select(Alert.severity, func.count(Alert.alert_id)).group_by(Alert.severity)).all()
        )
        by_status = dict(
            db.execute(select(Alert.status, func.count(Alert.alert_id)).group_by(Alert.status)).all()
        )
        by_rule = dict(
            db.execute(select(Alert.rule_id, func.count(Alert.alert_id)).group_by(Alert.rule_id)).all()
        )
        return AlertAnalyticsOut(
            total_alerts=total,
            by_severity=by_sev,
            by_status=by_status,
            by_rule=by_rule,
        )
