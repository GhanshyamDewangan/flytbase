from fastapi import APIRouter

from app.api.v1.footage import router as footage_router
from app.api.v1.health import router as health_router
from app.api.v1.intelligence import analytics_router, assistant_router, summary_router
from app.api.v1.simulation import router as simulation_router
from app.api.v1.surveillance import alerts_router, events_router, frames_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(simulation_router)
api_v1_router.include_router(footage_router)
api_v1_router.include_router(frames_router)
api_v1_router.include_router(events_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(summary_router)
