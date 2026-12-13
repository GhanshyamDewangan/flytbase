from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.surveillance import SimulationSession
from app.schemas.simulation import (
    ScenarioSummary,
    SimulationControlResponse,
    SimulationSessionOut,
    SimulationStartRequest,
)
from app.simulation.manager import simulation_manager

router = APIRouter(prefix="/simulation", tags=["Simulation"])


@router.get("/scenarios", response_model=list[ScenarioSummary])
def list_scenarios() -> list[ScenarioSummary]:
    return simulation_manager.list_scenarios()


@router.post("/start", response_model=SimulationControlResponse)
async def start_simulation(payload: SimulationStartRequest) -> SimulationControlResponse:
    return await simulation_manager.start(
        scenario_id=payload.scenario_id,
        speed_multiplier=payload.speed_multiplier,
        drone_id=payload.drone_id,
    )


@router.post("/pause", response_model=SimulationControlResponse)
async def pause_simulation() -> SimulationControlResponse:
    return await simulation_manager.pause()


@router.post("/resume", response_model=SimulationControlResponse)
async def resume_simulation() -> SimulationControlResponse:
    return await simulation_manager.resume()


@router.post("/stop", response_model=SimulationControlResponse)
async def stop_simulation() -> SimulationControlResponse:
    return await simulation_manager.stop()


@router.post("/reset", response_model=SimulationControlResponse)
async def reset_simulation(clear_data: bool = True) -> SimulationControlResponse:
    return await simulation_manager.reset(clear_data=clear_data)


@router.post("/replay", response_model=SimulationControlResponse)
async def replay_simulation(speed_multiplier: float | None = None) -> SimulationControlResponse:
    return await simulation_manager.replay(speed_multiplier=speed_multiplier)


@router.get("/status", response_model=SimulationControlResponse)
def get_simulation_status() -> SimulationControlResponse:
    return simulation_manager.get_status()


@router.get("/sessions", response_model=list[SimulationSessionOut])
def list_simulation_sessions(db: Session = Depends(get_db)) -> list[SimulationSessionOut]:
    rows = db.scalars(
        select(SimulationSession).order_by(SimulationSession.created_at.desc()).limit(30)
    ).all()
    return [
        SimulationSessionOut(
            id=r.id,
            drone_id=r.drone_id,
            scenario_id=r.scenario_id,
            scenario_name=r.scenario_name,
            status=r.status,
            speed_multiplier=r.speed_multiplier,
            current_frame_index=r.current_frame_index,
            total_frames=r.total_frames,
            started_at=r.started_at,
            ended_at=r.ended_at,
            created_at=r.created_at,
        )
        for r in rows
    ]
