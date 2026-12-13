from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.intelligence import Alert, DetectedObject, Event
from app.models.surveillance import VideoFrame
from app.schemas.surveillance import DailySummaryOut
from app.services.analytics_service import AnalyticsService


class DailySummaryService:
    """Generates a grounded daily surveillance summary from persisted DB records."""

    MIN_FRAMES_FOR_SUMMARY = 2

    def __init__(self) -> None:
        self._analytics = AnalyticsService()

    def generate_daily_summary(
        self, db: Session, target_date: str | None = None
    ) -> DailySummaryOut:
        date_str = target_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")

        frames = db.scalars(select(VideoFrame).order_by(VideoFrame.captured_at.asc())).all()
        events = db.scalars(select(Event).order_by(Event.start_time.asc())).all()
        alerts = db.scalars(select(Alert).order_by(Alert.triggered_at.asc())).all()
        vehicles = self._analytics.get_vehicle_activity(db)

        total_frames = len(frames)
        vehicles_count = (
            db.query(DetectedObject).filter(DetectedObject.object_type == "vehicle").count()
        )
        persons_count = (
            db.query(DetectedObject).filter(DetectedObject.object_type == "person").count()
        )

        if total_frames < self.MIN_FRAMES_FOR_SUMMARY:
            return DailySummaryOut(
                date=date_str,
                sufficient_data=False,
                data_limitation_note=(
                    f"Insufficient source data ({total_frames} processed frame(s); "
                    f"minimum {self.MIN_FRAMES_FOR_SUMMARY} required for a reliable summary)."
                ),
                total_frames=total_frames,
                vehicles_observed=vehicles_count,
                persons_observed=persons_count,
                significant_activities=[e.summary for e in events],
                security_alerts_count=len(alerts),
                repeated_vehicle_observations=[],
                unusual_events=[],
                narrative_summary=(
                    "Insufficient surveillance data has been recorded to generate a complete daily summary."
                ),
                supporting_event_ids=[e.event_id for e in events],
            )

        repeated = [
            f"{v.entity_key} observed {v.observation_count} times across {', '.join(v.zones_visited)}"
            for v in vehicles
            if v.observation_count >= 2
        ]
        unusual = [
            f"[{a.severity.upper()}] {a.title} at {a.location} ({a.triggered_at.strftime('%H:%M UTC')})"
            for a in alerts
            if a.severity in ("high", "medium")
        ]
        significant = [e.summary for e in events[:8]]

        narrative_parts = [
            f"Surveillance summary for {date_str}: {total_frames} frames were processed, "
            f"recording {vehicles_count} vehicle detection(s) and {persons_count} person detection(s) "
            f"across {len(events)} correlated event(s).",
        ]
        if alerts:
            narrative_parts.append(
                f"{len(alerts)} security alert(s) were generated"
                + (f", including: {'; '.join(unusual[:3])}." if unusual else ".")
            )
        else:
            narrative_parts.append("No security alerts were triggered.")

        if repeated:
            narrative_parts.append(f"Repeated vehicle activity: {'; '.join(repeated)}.")

        return DailySummaryOut(
            date=date_str,
            sufficient_data=True,
            data_limitation_note=None,
            total_frames=total_frames,
            vehicles_observed=vehicles_count,
            persons_observed=persons_count,
            significant_activities=significant,
            security_alerts_count=len(alerts),
            repeated_vehicle_observations=repeated,
            unusual_events=unusual,
            narrative_summary=" ".join(narrative_parts),
            supporting_event_ids=[e.event_id for e in events],
        )
