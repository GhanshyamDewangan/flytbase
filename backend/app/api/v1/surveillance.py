from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.processing.pipeline import FrameProcessingPipeline
from app.schemas.common import PaginatedResponse
from app.schemas.simulation import FrameInput, TelemetryInput
from app.schemas.surveillance import (
    AlertOut,
    AlertRuleOut,
    AlertRuleUpdate,
    EventOut,
    FrameDetailOut,
    FrameSummaryOut,
)
from app.services.alert_service import AlertService
from app.services.event_service import EventService
from app.services.search_service import FrameSearchService

frames_router = APIRouter(prefix="/frames", tags=["Frames"])
events_router = APIRouter(prefix="/events", tags=["Events"])
alerts_router = APIRouter(prefix="/alerts", tags=["Alerts"])

_search_svc = FrameSearchService()
_event_svc = EventService()
_alert_svc = AlertService()
_pipeline = FrameProcessingPipeline()


class FrameIngestRequest(BaseModel):
    frame: FrameInput
    telemetry: TelemetryInput | None = None


class FrameIngestResponse(BaseModel):
    frame_id: str
    duplicate: bool
    context_status: str
    events_created_or_updated: int
    alerts_triggered: int


@frames_router.post("/ingest", response_model=FrameIngestResponse)
async def ingest_frame(
    payload: FrameIngestRequest, db: Session = Depends(get_db)
) -> FrameIngestResponse:
    res = await _pipeline.process_frame(db, payload.frame, payload.telemetry)
    return FrameIngestResponse(
        frame_id=res.frame.frame_id,
        duplicate=res.duplicate,
        context_status=res.frame.context_status,
        events_created_or_updated=len(res.events),
        alerts_triggered=len(res.alerts),
    )


@frames_router.get("/search", response_model=PaginatedResponse[FrameSummaryOut])
def search_frames(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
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
    db: Session = Depends(get_db),
) -> PaginatedResponse[FrameSummaryOut]:
    items, total = _search_svc.list_frames(
        db,
        limit=limit,
        offset=offset,
        frame_id=frame_id,
        zone=zone,
        object_type=object_type,
        category=category,
        color=color,
        brand=brand,
        event_type=event_type,
        alert_severity=alert_severity,
        start_time=start_time,
        end_time=end_time,
        q=q,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@frames_router.get("", response_model=PaginatedResponse[FrameSummaryOut])
def list_frames(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    zone: str | None = None,
    object_type: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
) -> PaginatedResponse[FrameSummaryOut]:
    items, total = _search_svc.list_frames(
        db, limit=limit, offset=offset, zone=zone, object_type=object_type, q=q
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@frames_router.get("/{frame_id}/image")
def get_frame_image(frame_id: str) -> FileResponse:
    settings = get_settings()
    base_dir = Path(settings.frames_output_dir)
    if not base_dir.is_absolute():
        backend_rel = Path(__file__).resolve().parents[3] / base_dir
        if backend_rel.exists():
            base_dir = backend_rel
    base_resolved = base_dir.resolve()
    img_path = (base_resolved / f"{frame_id}.jpg").resolve()
    if not img_path.exists() or img_path.parent != base_resolved:
        raise NotFoundError("FrameImage", frame_id)
    return FileResponse(img_path, media_type="image/jpeg")


@frames_router.get("/{frame_id}", response_model=FrameDetailOut)
def get_frame(frame_id: str, db: Session = Depends(get_db)) -> FrameDetailOut:
    return _search_svc.get_frame_detail(db, frame_id)


@events_router.get("/timeline", response_model=list[EventOut])
def get_events_timeline(
    limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)
) -> list[EventOut]:
    return _event_svc.get_timeline(db, limit=limit)


@events_router.get("", response_model=PaginatedResponse[EventOut])
def list_events(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    event_type: str | None = None,
    zone: str | None = None,
    status: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
) -> PaginatedResponse[EventOut]:
    items, total = _event_svc.list_events(
        db,
        limit=limit,
        offset=offset,
        event_type=event_type,
        zone=zone,
        status=status,
        start_time=start_time,
        end_time=end_time,
        q=q,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@events_router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: str, db: Session = Depends(get_db)) -> EventOut:
    return _event_svc.get_event(db, event_id)


@alerts_router.get("/rules", response_model=list[AlertRuleOut])
def list_alert_rules(db: Session = Depends(get_db)) -> list[AlertRuleOut]:
    return _alert_svc.list_rules(db)


@alerts_router.patch("/rules/{rule_id}", response_model=AlertRuleOut)
def update_alert_rule(
    rule_id: str, payload: AlertRuleUpdate, db: Session = Depends(get_db)
) -> AlertRuleOut:
    return _alert_svc.update_rule(db, rule_id, payload)


@alerts_router.get("", response_model=PaginatedResponse[AlertOut])
def list_alerts(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    severity: str | None = None,
    status: str | None = None,
    location: str | None = None,
    db: Session = Depends(get_db),
) -> PaginatedResponse[AlertOut]:
    items, total = _alert_svc.list_alerts(
        db, limit=limit, offset=offset, severity=severity, status=status, location=location
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@alerts_router.get("/{alert_id}", response_model=AlertOut)
def get_alert(alert_id: str, db: Session = Depends(get_db)) -> AlertOut:
    return _alert_svc.get_alert(db, alert_id)


@alerts_router.patch("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(alert_id: str, db: Session = Depends(get_db)) -> AlertOut:
    return _alert_svc.acknowledge_alert(db, alert_id)


@alerts_router.patch("/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(alert_id: str, db: Session = Depends(get_db)) -> AlertOut:
    return _alert_svc.resolve_alert(db, alert_id)
