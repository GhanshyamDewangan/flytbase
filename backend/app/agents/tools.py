from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.services.alert_service import AlertService
from app.services.analytics_service import AnalyticsService
from app.services.event_service import EventService
from app.services.search_service import FrameSearchService
from app.services.summary_service import DailySummaryService
from app.simulation.manager import simulation_manager


class AssistantToolRegistry:
    """
    Strictly read-only backend tools for the AI Security Assistant.
    Prevents raw SQL execution and grounds all responses in persisted records.
    """

    def __init__(self) -> None:
        self.frames = FrameSearchService()
        self.events = EventService()
        self.alerts = AlertService()
        self.analytics = AnalyticsService()
        self.summary = DailySummaryService()

    def search_frames(
        self,
        db: Session,
        *,
        zone: str | None = None,
        object_type: str | None = None,
        category: str | None = None,
        color: str | None = None,
        brand: str | None = None,
        q: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 15,
    ) -> dict[str, Any]:
        items, total = self.frames.list_frames(
            db,
            limit=limit,
            zone=zone,
            object_type=object_type,
            category=category,
            color=color,
            brand=brand,
            q=q,
            start_time=start_time,
            end_time=end_time,
        )
        return {
            "total": total,
            "frames": [
                {
                    "frame_id": f.frame_id,
                    "timestamp": f.captured_at.isoformat(),
                    "zone": f.monitored_zone,
                    "description": f.raw_description,
                    "objects": [
                        {
                            "type": o.object_type,
                            "category": o.category,
                            "color": o.color,
                            "brand": o.brand,
                            "model": o.model,
                        }
                        for o in f.detected_objects
                    ],
                }
                for f in items
            ],
        }

    def search_events(
        self,
        db: Session,
        *,
        event_type: str | None = None,
        zone: str | None = None,
        q: str | None = None,
        limit: int = 15,
    ) -> dict[str, Any]:
        items, total = self.events.list_events(
            db, limit=limit, event_type=event_type, zone=zone, q=q
        )
        return {
            "total": total,
            "events": [
                {
                    "event_id": e.event_id,
                    "type": e.event_type,
                    "title": e.title,
                    "summary": e.summary,
                    "zones_visited": e.zones_visited,
                    "start_time": e.start_time.isoformat(),
                    "end_time": e.end_time.isoformat(),
                    "frame_ids": e.supporting_frame_ids,
                }
                for e in items
            ],
        }

    def search_alerts(
        self,
        db: Session,
        *,
        severity: str | None = None,
        status: str | None = None,
        location: str | None = None,
        limit: int = 15,
    ) -> dict[str, Any]:
        items, total = self.alerts.list_alerts(
            db, limit=limit, severity=severity, status=status, location=location
        )
        return {
            "total": total,
            "alerts": [
                {
                    "alert_id": a.alert_id,
                    "title": a.title,
                    "severity": a.severity,
                    "status": a.status,
                    "location": a.location,
                    "reason": a.reason,
                    "triggered_at": a.triggered_at.isoformat(),
                    "frame_ids": a.supporting_frame_ids,
                    "event_ids": a.related_event_ids,
                }
                for a in items
            ],
        }

    def get_vehicle_activity(self, db: Session) -> dict[str, Any]:
        vehicles = self.analytics.get_vehicle_activity(db)
        return {
            "total_unique_vehicles": len(vehicles),
            "vehicles": [v.model_dump(mode="json") for v in vehicles],
        }

    def get_location_activity(self, db: Session, zone: str) -> dict[str, Any]:
        frames_res = self.search_frames(db, zone=zone, limit=20)
        events_res = self.search_events(db, zone=zone, limit=20)
        alerts_res = self.search_alerts(db, location=zone, limit=20)
        return {
            "zone": zone,
            "frames": frames_res["frames"],
            "events": events_res["events"],
            "alerts": alerts_res["alerts"],
        }

    def get_daily_summary(self, db: Session) -> dict[str, Any]:
        return self.summary.generate_daily_summary(db).model_dump(mode="json")

    def get_event_timeline(self, db: Session) -> dict[str, Any]:
        timeline = self.events.get_timeline(db, limit=30)
        return {"events": [e.model_dump(mode="json") for e in timeline]}

    def get_simulation_status(self) -> dict[str, Any]:
        return simulation_manager.get_status().model_dump(mode="json")
