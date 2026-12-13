from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Drone Security Analyst"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    database_url: str = "sqlite+pysqlite:///./drone_security.db"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    max_request_size_bytes: int = 1_048_576
    rate_limit_requests_per_minute: int = 120

    ai_provider: Literal["deterministic", "openai", "anthropic", "groq"] = "deterministic"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 15.0
    ai_max_retries: int = 2
    openai_api_key: str = Field(default="", repr=False)
    anthropic_api_key: str = Field(default="", repr=False)
    groq_api_key: str = Field(default="", repr=False)

    simulation_default_interval_seconds: float = 1.5
    nighttime_start_hour: int = 22
    nighttime_end_hour: int = 6
    loitering_threshold_seconds: int = 300
    repeated_vehicle_threshold: int = 2
    alert_dedup_window_seconds: int = 600

    footage_dir: str = "../footage"
    frames_output_dir: str = "./data/frames"
    yolo_model_path: str = "./models/yolov8n.onnx"
    supabase_url: str = ""
    supabase_storage_bucket: str = "footage"

    @field_validator("cors_origins")
    @classmethod
    def _clean_cors(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
