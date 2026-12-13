from datetime import datetime

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.models.intelligence import Alert, DetectedObject, Event, EventObservation, ObjectObservation
from app.models.surveillance import VideoFrame
from app.schemas.surveillance import DetectedObjectOut, FrameDetailOut, FrameSummaryOut, TelemetryOut


class FrameSearchService:
    """Indexed frame retrieval and multi-criteria search."""

    def list_frames(
        self,
        db: Session,
        *,
        limit: int = 20,
        offset: int = 0,
        frame_id: str | None = None,
        zone: str | None = None,
        object_type: str | None = None,
        category: str | None = None,
        color: str | None = None,
        brand: str | None = None,
        event_type: str | None = None,
        alert_severity: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        q: str | None = None,
    ) -> tuple[list[FrameSummaryOut], int]:
        stmt = select(VideoFrame).options(selectinload(VideoFrame.detected_objects))

        if frame_id:
            stmt = stmt.where(VideoFrame.frame_id.ilike(f"%{frame_id}%"))
        if zone:
            stmt = stmt.where(VideoFrame.monitored_zone.ilike(f"%{zone}%"))
        if start_time:
            stmt = stmt.where(VideoFrame.captured_at >= start_time)
        if end_time:
            stmt = stmt.where(VideoFrame.captured_at <= end_time)
        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(
                or_(
                    VideoFrame.frame_id.ilike(pattern),
                    VideoFrame.raw_description.ilike(pattern),
                    VideoFrame.monitored_zone.ilike(pattern),
                    VideoFrame.indexed_summary.ilike(pattern),
                )
            )

        if any([object_type, category, color, brand]):
            obj_sub = select(DetectedObject.frame_id)
            if object_type:
                obj_sub = obj_sub.where(DetectedObject.object_type.ilike(f"%{object_type}%"))
            if category:
                obj_sub = obj_sub.where(DetectedObject.category.ilike(f"%{category}%"))
            if color:
                obj_sub = obj_sub.where(DetectedObject.color.ilike(f"%{color}%"))
            if brand:
                obj_sub = obj_sub.where(DetectedObject.brand.ilike(f"%{brand}%"))
            stmt = stmt.where(VideoFrame.frame_id.in_(obj_sub))

        if event_type:
            evt_frames = (
                select(ObjectObservation.frame_id)
                .join(EventObservation, EventObservation.observation_id == ObjectObservation.id)
                .join(Event, Event.event_id == EventObservation.event_id)
                .where(Event.event_type == event_type)
            )
            stmt = stmt.where(VideoFrame.frame_id.in_(evt_frames))

        if alert_severity:
            alerts = db.scalars(select(Alert).where(Alert.severity == alert_severity)).all()
            alert_frame_ids = {fid for a in alerts for fid in (a.supporting_frame_ids or [])}
            if not alert_frame_ids:
                return [], 0
            stmt = stmt.where(VideoFrame.frame_id.in_(alert_frame_ids))

        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = db.scalars(
            stmt.order_by(VideoFrame.captured_at.desc()).offset(offset).limit(limit)
        ).all()

        return [self._to_summary(row) for row in rows], total

    def get_frame_detail(self, db: Session, frame_id: str) -> FrameDetailOut:
        frame = db.scalar(
            select(VideoFrame)
            .options(
                selectinload(VideoFrame.detected_objects),
                selectinload(VideoFrame.telemetry),
            )
            .where(VideoFrame.frame_id == frame_id)
        )
        if frame is None:
            raise NotFoundError("Frame", frame_id)

        event_ids = db.scalars(
            select(EventObservation.event_id)
            .join(ObjectObservation, ObjectObservation.id == EventObservation.observation_id)
            .where(ObjectObservation.frame_id == frame_id)
            .distinct()
        ).all()

        alerts = db.scalars(select(Alert)).all()
        related_alert_ids = [
            a.alert_id for a in alerts if frame_id in (a.supporting_frame_ids or [])
        ]

        summary = self._to_summary(frame)
        telemetry_out = (
            TelemetryOut(
                id=frame.telemetry.id,
                frame_id=frame.telemetry.frame_id,
                drone_id=frame.telemetry.drone_id,
                timestamp=frame.telemetry.timestamp,
                latitude=frame.telemetry.latitude,
                longitude=frame.telemetry.longitude,
                altitude=frame.telemetry.altitude,
                heading=frame.telemetry.heading,
                speed=frame.telemetry.speed,
                drone_status=frame.telemetry.drone_status,
                monitored_zone=frame.telemetry.monitored_zone,
            )
            if frame.telemetry
            else None
        )

        return FrameDetailOut(
            **summary.model_dump(),
            telemetry=telemetry_out,
            related_event_ids=list(event_ids),
            related_alert_ids=related_alert_ids,
            extra_metadata=frame.extra_metadata,
        )

    @staticmethod
    def _to_summary(frame: VideoFrame) -> FrameSummaryOut:
        return FrameSummaryOut(
            frame_id=frame.frame_id,
            session_id=frame.session_id,
            drone_id=frame.drone_id,
            captured_at=frame.captured_at,
            source_type=frame.source_type,
            raw_description=frame.raw_description,
            monitored_zone=frame.monitored_zone,
            processing_status=frame.processing_status,
            context_status=frame.context_status,
            perception_confidence=frame.perception_confidence,
            indexed_summary=frame.indexed_summary,
            detected_objects=[
                DetectedObjectOut(
                    id=o.id,
                    object_type=o.object_type,
                    category=o.category,
                    color=o.color,
                    brand=o.brand,
                    model=o.model,
                    confidence=o.confidence,
                    attributes=o.attributes,
                )
                for o in frame.detected_objects
            ],
        )
