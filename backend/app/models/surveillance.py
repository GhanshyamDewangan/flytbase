from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import JSONType


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Drone(Base):
    __tablename__ = "drones"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="FlytDock-X1")
    dock_location: Mapped[str] = mapped_column(String(120), nullable=False, default="Main Dock")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="docked")
    home_latitude: Mapped[float] = mapped_column(Float, nullable=False, default=37.4220)
    home_longitude: Mapped[float] = mapped_column(Float, nullable=False, default=-122.0841)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    telemetry_records: Mapped[list["TelemetryRecord"]] = relationship(back_populates="drone")
    frames: Mapped[list["VideoFrame"]] = relationship(back_populates="drone")


class SimulationSession(Base):
    __tablename__ = "simulation_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    drone_id: Mapped[str] = mapped_column(ForeignKey("drones.id", ondelete="CASCADE"), nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")
    speed_multiplier: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    current_frame_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_frames: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class TelemetryRecord(Base):
    __tablename__ = "telemetry_records"
    __table_args__ = (
        UniqueConstraint("frame_id", "drone_id", name="uq_telemetry_frame_drone"),
        Index("ix_telemetry_records_drone_id", "drone_id"),
        Index("ix_telemetry_records_timestamp", "timestamp"),
        Index("ix_telemetry_records_monitored_zone", "monitored_zone"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    frame_id: Mapped[str] = mapped_column(String(64), nullable=False)
    drone_id: Mapped[str] = mapped_column(ForeignKey("drones.id", ondelete="CASCADE"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude: Mapped[float] = mapped_column(Float, nullable=False)
    heading: Mapped[float] = mapped_column(Float, nullable=False)
    speed: Mapped[float] = mapped_column(Float, nullable=False)
    drone_status: Mapped[str] = mapped_column(String(32), nullable=False)
    monitored_zone: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_payload: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    drone: Mapped["Drone"] = relationship(back_populates="telemetry_records")
    frame: Mapped["VideoFrame | None"] = relationship(back_populates="telemetry", uselist=False)


class VideoFrame(Base):
    __tablename__ = "video_frames"
    __table_args__ = (
        Index("ix_video_frames_captured_at", "captured_at"),
        Index("ix_video_frames_drone_id", "drone_id"),
        Index("ix_video_frames_monitored_zone", "monitored_zone"),
        Index("ix_video_frames_session_id", "session_id"),
    )

    frame_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("simulation_sessions.id", ondelete="SET NULL"), nullable=True
    )
    drone_id: Mapped[str] = mapped_column(ForeignKey("drones.id", ondelete="CASCADE"), nullable=False)
    telemetry_id: Mapped[int | None] = mapped_column(
        ForeignKey("telemetry_records.id", ondelete="SET NULL"), nullable=True, unique=True
    )
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated_text")
    raw_description: Mapped[str] = mapped_column(Text, nullable=False)
    monitored_zone: Mapped[str] = mapped_column(String(64), nullable=False, default="Unknown")
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="processed")
    context_status: Mapped[str] = mapped_column(String(32), nullable=False, default="complete")
    perception_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    indexed_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extra_metadata: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    drone: Mapped["Drone"] = relationship(back_populates="frames")
    telemetry: Mapped["TelemetryRecord | None"] = relationship(back_populates="frame")
    detected_objects: Mapped[list["DetectedObject"]] = relationship(
        back_populates="frame", cascade="all, delete-orphan"
    )
    observations: Mapped[list["ObjectObservation"]] = relationship(
        back_populates="frame", cascade="all, delete-orphan"
    )
    ai_logs: Mapped[list["AIProcessingLog"]] = relationship(
        back_populates="frame", cascade="all, delete-orphan"
    )
