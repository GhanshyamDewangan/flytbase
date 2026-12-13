from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.security import RequestSizeLimitMiddleware, SimpleRateLimitMiddleware
from app.repositories.seed import seed_initial_data
from app.simulation.manager import simulation_manager

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_data(db)
    logger.info("Application started (env=%s, provider=%s)", settings.app_env, settings.ai_provider)
    yield
    await simulation_manager.stop()
    logger.info("Application shutdown complete.")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Agentic AI Surveillance Intelligence Platform for docked security drones.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    cors_list = settings.cors_origin_list
    allow_all = "*" in cors_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[] if allow_all else cors_list,
        allow_origin_regex=".*" if allow_all else None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.max_request_size_bytes)
    app.add_middleware(
        SimpleRateLimitMiddleware, max_requests_per_minute=settings.rate_limit_requests_per_minute
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
