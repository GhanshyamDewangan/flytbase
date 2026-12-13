from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database_health
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/ready", response_model=ReadinessResponse)
def readiness_check() -> ReadinessResponse:
    settings = get_settings()
    db_ok = check_database_health()
    return ReadinessResponse(
        status="ready" if db_ok else "degraded",
        database="connected" if db_ok else "unavailable",
        ai_provider=settings.ai_provider,
        timestamp=datetime.now(timezone.utc),
    )
