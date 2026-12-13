from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.intelligence import Event, EventObservation, ObjectObservation
from app.schemas.surveillance import EventOut


class EventService:
    """Retrieve correlated security events and chronological timelines."""

    def list_events(
        self,
        db: Session,
        *,
        limit: int = 20,
        offset: int = 0,
        event_type: str | None = None,
        zone: str | None = None,
        status: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        q: str | None = None,
    ) -> tuple[list[EventOut], int]:
        stmt = select(Event)
        if event_type:
            stmt = stmt.where(Event.event_type == event_type)
        if zone:
            stmt = stmt.where(Event.primary_zone.ilike(f"%{zone}%"))
        if status:
            stmt = stmt.where(Event.status == status)
        if start_time:
            stmt = stmt.where(Event.start_time >= start_time)
        if end_time:
            stmt = stmt.where(Event.end_time <= end_time)
        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(
                or_(
                    Event.title.ilike(pattern),
                    Event.summary.ilike(pattern),
                    Event.entity_key.ilike(pattern),
                    Event.primary_zone.ilike(pattern),
                )
            )

        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = db.scalars(
            stmt.order_by(Event.start_time.desc()).offset(offset).limit(limit)
        ).all()
        return [self._to_out(db, r) for r in rows], total

    def get_event(self, db: Session, event_id: str) -> EventOut:
        event = db.get(Event, event_id)
        if event is None:
            raise NotFoundError("Event", event_id)
        return self._to_out(db, event)

    def get_timeline(self, db: Session, limit: int = 50) -> list[EventOut]:
        rows = db.scalars(select(Event).order_by(Event.start_time.asc()).limit(limit)).all()
        return [self._to_out(db, r) for r in rows]

    @staticmethod
    def _to_out(db: Session, r: Event) -> EventOut:
        frame_ids = db.scalars(
            select(ObjectObservation.frame_id)
            .join(EventObservation, EventObservation.observation_id == ObjectObservation.id)
            .where(EventObservation.event_id == r.event_id)
            .order_by(ObjectObservation.observed_at.asc())
        ).all()
        return EventOut(
            event_id=r.event_id,
            event_type=r.event_type,
            entity_key=r.entity_key,
            title=r.title,
            summary=r.summary,
            primary_zone=r.primary_zone,
            zones_visited=r.zones_visited or [],
            status=r.status,
            severity_hint=r.severity_hint,
            confidence=r.confidence,
            observation_count=r.observation_count,
            start_time=r.start_time,
            end_time=r.end_time,
            supporting_frame_ids=list(dict.fromkeys(frame_ids)),
        )
