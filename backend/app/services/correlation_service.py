from dataclasses import dataclass
from datetime import datetime, timezone
from math import hypot

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.surveillance import TelemetryRecord
from app.schemas.perception import PerceptionResult
from app.schemas.simulation import FrameInput, TelemetryInput

PROPERTY_ZONES: dict[str, tuple[float, float]] = {
    "Main Gate": (37.4225, -122.0845),
    "Parking Area": (37.4222, -122.0840),
    "Warehouse": (37.4218, -122.0835),
    "Garage": (37.4220, -122.0838),
    "Boundary Area": (37.4229, -122.0850),
    "Loading Zone": (37.4215, -122.0832),
}


@dataclass
class CorrelationOutcome:
    telemetry_record: TelemetryRecord | None
    monitored_zone: str
    context_status: str  # complete | incomplete_context | timestamp_mismatch
    notes: list[str]


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def map_gps_to_zone(latitude: float, longitude: float) -> str:
    """Map simulated drone GPS coordinates to the nearest predefined property zone."""
    best_zone = "Unknown"
    best_dist = float("inf")
    for zone_name, (z_lat, z_lon) in PROPERTY_ZONES.items():
        dist = hypot(latitude - z_lat, longitude - z_lon)
        if dist < best_dist:
            best_dist = dist
            best_zone = zone_name
    return best_zone


class TelemetryCorrelationService:
    """Associates video frames with drone telemetry and resolves monitored zone context."""

    MAX_TIMESTAMP_DRIFT_SECONDS = 15.0

    def correlate(
        self,
        db: Session,
        frame: FrameInput,
        perception: PerceptionResult,
        telemetry_input: TelemetryInput | None = None,
    ) -> CorrelationOutcome:
        notes: list[str] = []
        record: TelemetryRecord | None = None

        if telemetry_input is not None:
            existing = db.scalar(
                select(TelemetryRecord).where(
                    TelemetryRecord.frame_id == telemetry_input.frame_id,
                    TelemetryRecord.drone_id == telemetry_input.drone_id,
                )
            )
            if existing is not None:
                record = existing
            else:
                record = TelemetryRecord(
                    frame_id=telemetry_input.frame_id,
                    drone_id=telemetry_input.drone_id,
                    timestamp=_ensure_utc(telemetry_input.timestamp),
                    latitude=telemetry_input.latitude,
                    longitude=telemetry_input.longitude,
                    altitude=telemetry_input.altitude,
                    heading=telemetry_input.heading,
                    speed=telemetry_input.speed,
                    drone_status=telemetry_input.drone_status,
                    monitored_zone=telemetry_input.monitored_zone,
                    raw_payload=telemetry_input.model_dump(mode="json"),
                )
                db.add(record)
                db.flush()
        else:
            record = db.scalar(
                select(TelemetryRecord).where(
                    TelemetryRecord.frame_id == frame.frame_id,
                    TelemetryRecord.drone_id == frame.drone_id,
                )
            )

        if record is None:
            fallback_zone = perception.location_context or "Unknown"
            notes.append(
                "Telemetry missing for frame; zone inferred from perception context if available."
            )
            return CorrelationOutcome(
                telemetry_record=None,
                monitored_zone=fallback_zone,
                context_status="incomplete_context",
                notes=notes,
            )

        frame_ts = _ensure_utc(frame.timestamp)
        tel_ts = _ensure_utc(record.timestamp)
        drift = abs((frame_ts - tel_ts).total_seconds())
        zone = record.monitored_zone or map_gps_to_zone(record.latitude, record.longitude)

        if drift > self.MAX_TIMESTAMP_DRIFT_SECONDS:
            notes.append(
                f"Telemetry timestamp drift of {drift:.1f}s exceeds {self.MAX_TIMESTAMP_DRIFT_SECONDS}s."
            )
            return CorrelationOutcome(
                telemetry_record=record,
                monitored_zone=zone,
                context_status="timestamp_mismatch",
                notes=notes,
            )

        return CorrelationOutcome(
            telemetry_record=record,
            monitored_zone=zone,
            context_status="complete",
            notes=notes,
        )
