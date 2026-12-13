from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.assistant import SecurityAssistantAgent
from app.core.database import get_db
from app.schemas.surveillance import (
    ActivityBucketOut,
    AlertAnalyticsOut,
    AnalyticsOverviewOut,
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantMessageOut,
    DailySummaryOut,
    VehicleActivityOut,
)
from app.services.analytics_service import AnalyticsService
from app.services.summary_service import DailySummaryService

analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])
assistant_router = APIRouter(prefix="/assistant", tags=["AI Assistant"])
summary_router = APIRouter(prefix="/summary", tags=["Daily Summary"])

_analytics = AnalyticsService()
_assistant = SecurityAssistantAgent()
_summary = DailySummaryService()


@analytics_router.get("/overview", response_model=AnalyticsOverviewOut)
def get_overview(db: Session = Depends(get_db)) -> AnalyticsOverviewOut:
    return _analytics.get_overview(db)


@analytics_router.get("/activity", response_model=list[ActivityBucketOut])
def get_activity(db: Session = Depends(get_db)) -> list[ActivityBucketOut]:
    return _analytics.get_activity_by_zone(db)


@analytics_router.get("/vehicles", response_model=list[VehicleActivityOut])
def get_vehicles(db: Session = Depends(get_db)) -> list[VehicleActivityOut]:
    return _analytics.get_vehicle_activity(db)


@analytics_router.get("/alerts", response_model=AlertAnalyticsOut)
def get_alert_analytics(db: Session = Depends(get_db)) -> AlertAnalyticsOut:
    return _analytics.get_alert_analytics(db)


@assistant_router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(
    payload: AssistantChatRequest, db: Session = Depends(get_db)
) -> AssistantChatResponse:
    return await _assistant.chat(db, payload.query, payload.session_id)


@assistant_router.get("/history", response_model=list[AssistantMessageOut])
def assistant_history(
    session_id: str = Query("default"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[AssistantMessageOut]:
    rows = _assistant.get_history(db, session_id=session_id, limit=limit)
    return [
        AssistantMessageOut(
            id=r.id,
            session_id=r.session_id,
            role=r.role,
            content=r.content,
            tools_used=r.tools_used or [],
            supporting_frame_ids=r.supporting_frame_ids or [],
            supporting_event_ids=r.supporting_event_ids or [],
            created_at=r.created_at,
        )
        for r in rows
    ]


@summary_router.get("/daily", response_model=DailySummaryOut)
def get_daily_summary(
    date: str | None = None, db: Session = Depends(get_db)
) -> DailySummaryOut:
    return _summary.generate_daily_summary(db, target_date=date)
