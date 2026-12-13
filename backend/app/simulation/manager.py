import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.intelligence import (
    AIProcessingLog,
    Alert,
    DetectedObject,
    Event,
    EventObservation,
    ObjectObservation,
)
from app.models.surveillance import SimulationSession, TelemetryRecord, VideoFrame
from app.processing.pipeline import FrameProcessingPipeline
from app.schemas.simulation import ScenarioSummary, SimulationControlResponse
from app.simulation.scenarios import ScenarioDefinition, build_scenarios

logger = get_logger(__name__)


class SimulationManager:
    """
    Backend-managed drone simulation state machine.
    Supports start, pause, resume, stop, reset, and replay with configurable speed.
    """

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._pause_event = asyncio.Event()
        self._pause_event.set()
        self._stop_requested = False
        self._active_session_id: str | None = None
        self._scenario: ScenarioDefinition | None = None
        self._current_index: int = 0
        self._speed_multiplier: float = 1.0
        self._status: str = "idle"
        self._last_frame_id: str | None = None
        self._last_frame_desc: str | None = None
        self._last_zone: str | None = None
        self._last_altitude: float | None = None
        self._last_timestamp: datetime | None = None
        self._last_error: str | None = None
        self._pipeline = FrameProcessingPipeline()

    def list_scenarios(self) -> list[ScenarioSummary]:
        return [s.summary() for s in build_scenarios().values()]

    async def start(
        self,
        scenario_id: str = "full_day_patrol",
        speed_multiplier: float = 1.0,
        drone_id: str = "DRONE-FLYT-01",
    ) -> SimulationControlResponse:
        if self._status in ("running", "paused"):
            raise ConflictError("A simulation is already active. Stop or reset it first.")

        scenarios = build_scenarios(drone_id=drone_id)
        scenario = scenarios.get(scenario_id)
        if scenario is None:
            raise NotFoundError("Scenario", scenario_id)

        session_id = f"SIM-{uuid.uuid4().hex[:8].upper()}"
        now = datetime.now(timezone.utc)
        with SessionLocal() as db:
            session_row = SimulationSession(
                id=session_id,
                drone_id=drone_id,
                scenario_id=scenario.scenario_id,
                scenario_name=scenario.name,
                status="running",
                speed_multiplier=speed_multiplier,
                current_frame_index=0,
                total_frames=len(scenario.steps),
                started_at=now,
            )
            db.add(session_row)
            db.commit()

        self._active_session_id = session_id
        self._scenario = scenario
        self._current_index = 0
        self._speed_multiplier = speed_multiplier
        self._status = "running"
        self._stop_requested = False
        self._last_error = None
        self._pause_event.set()

        self._task = asyncio.create_task(self._run_loop())
        return self.get_status()

    async def pause(self) -> SimulationControlResponse:
        if self._status != "running":
            raise ConflictError(f"Cannot pause simulation in state '{self._status}'.")
        self._pause_event.clear()
        self._status = "paused"
        self._persist_status("paused")
        return self.get_status()

    async def resume(self) -> SimulationControlResponse:
        if self._status != "paused":
            raise ConflictError(f"Cannot resume simulation in state '{self._status}'.")
        self._status = "running"
        self._pause_event.set()
        self._persist_status("running")
        return self.get_status()

    async def stop(self) -> SimulationControlResponse:
        if self._status not in ("running", "paused"):
            return self.get_status()
        self._stop_requested = True
        self._pause_event.set()
        if self._task and not self._task.done():
            await self._task
        self._status = "stopped"
        self._persist_status("stopped", ended=True)
        return self.get_status()

    async def reset(self, clear_data: bool = True) -> SimulationControlResponse:
        await self.stop()
        if clear_data:
            with SessionLocal() as db:
                db.execute(delete(AIProcessingLog))
                db.execute(delete(Alert))
                db.execute(delete(EventObservation))
                db.execute(delete(Event))
                db.execute(delete(ObjectObservation))
                db.execute(delete(DetectedObject))
                db.execute(delete(VideoFrame))
                db.execute(delete(TelemetryRecord))
                db.execute(delete(SimulationSession))
                db.commit()

        self._active_session_id = None
        self._scenario = None
        self._current_index = 0
        self._status = "idle"
        self._last_frame_id = None
        self._last_frame_desc = None
        self._last_zone = None
        self._last_altitude = None
        self._last_timestamp = None
        self._last_error = None
        return self.get_status()

    async def replay(self, speed_multiplier: float | None = None) -> SimulationControlResponse:
        scenario_id = self._scenario.scenario_id if self._scenario else "full_day_patrol"
        speed = speed_multiplier or self._speed_multiplier or 1.0
        await self.reset(clear_data=True)
        return await self.start(scenario_id=scenario_id, speed_multiplier=speed)

    def get_status(self) -> SimulationControlResponse:
        return SimulationControlResponse(
            session_id=self._active_session_id,
            scenario_id=self._scenario.scenario_id if self._scenario else None,
            scenario_name=self._scenario.name if self._scenario else None,
            status=self._status,
            speed_multiplier=self._speed_multiplier,
            current_frame_index=self._current_index,
            total_frames=len(self._scenario.steps) if self._scenario else 0,
            current_frame_id=self._last_frame_id,
            current_frame_description=self._last_frame_desc,
            current_zone=self._last_zone,
            current_altitude=self._last_altitude,
            current_timestamp=self._last_timestamp,
            last_error=self._last_error,
        )

    async def _run_loop(self) -> None:
        settings = get_settings()
        base_interval = settings.simulation_default_interval_seconds

        try:
            assert self._scenario is not None
            steps = self._scenario.steps
            for idx, step in enumerate(steps):
                await self._pause_event.wait()
                if self._stop_requested:
                    break

                with SessionLocal() as db:
                    await self._pipeline.process_frame(
                        db=db,
                        frame_input=step.frame,
                        telemetry_input=step.telemetry,
                        session_id=self._active_session_id,
                    )

                self._current_index = idx + 1
                self._last_frame_id = step.frame.frame_id
                self._last_frame_desc = step.frame.description
                self._last_zone = step.telemetry.monitored_zone if step.telemetry else "Unknown"
                self._last_altitude = step.telemetry.altitude if step.telemetry else None
                self._last_timestamp = step.frame.timestamp
                self._persist_progress(self._current_index)

                if idx < len(steps) - 1 and not self._stop_requested:
                    delay = max(0.05, base_interval / self._speed_multiplier)
                    await asyncio.sleep(delay)

            if not self._stop_requested:
                self._status = "completed"
                self._persist_status("completed", ended=True)
        except Exception as exc:
            logger.exception("Simulation loop failed")
            self._last_error = str(exc)
            self._status = "failed"
            self._persist_status("failed", ended=True)

    def _persist_progress(self, index: int) -> None:
        if not self._active_session_id:
            return
        with SessionLocal() as db:
            row = db.get(SimulationSession, self._active_session_id)
            if row:
                row.current_frame_index = index
                db.commit()

    def _persist_status(self, status_val: str, ended: bool = False) -> None:
        if not self._active_session_id:
            return
        with SessionLocal() as db:
            row = db.get(SimulationSession, self._active_session_id)
            if row:
                row.status = status_val
                if ended:
                    row.ended_at = datetime.now(timezone.utc)
                db.commit()


simulation_manager = SimulationManager()
