from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.schemas.simulation import FrameInput, ScenarioSummary, TelemetryInput
from app.services.correlation_service import PROPERTY_ZONES


@dataclass
class SimulatedStep:
    frame: FrameInput
    telemetry: TelemetryInput | None


@dataclass
class ScenarioDefinition:
    scenario_id: str
    name: str
    description: str
    highlights: list[str]
    steps: list[SimulatedStep]

    def summary(self) -> ScenarioSummary:
        return ScenarioSummary(
            scenario_id=self.scenario_id,
            name=self.name,
            description=self.description,
            frame_count=len(self.steps),
            highlights=self.highlights,
        )


def _step(
    *,
    frame_id: str,
    drone_id: str,
    ts: datetime,
    zone: str,
    description: str,
    altitude: float = 35.0,
    speed: float = 6.5,
    heading: float = 90.0,
    drone_status: str = "patrolling",
    entity_hints: dict[str, str] | None = None,
    omit_telemetry: bool = False,
) -> SimulatedStep:
    lat, lon = PROPERTY_ZONES.get(zone, (37.4220, -122.0841))
    frame = FrameInput(
        frame_id=frame_id,
        drone_id=drone_id,
        timestamp=ts,
        description=description,
        source_type="simulated_text",
        entity_hints=entity_hints or {},
    )
    telemetry = (
        None
        if omit_telemetry
        else TelemetryInput(
            frame_id=frame_id,
            timestamp=ts,
            drone_id=drone_id,
            latitude=lat,
            longitude=lon,
            altitude=altitude,
            heading=heading,
            speed=speed,
            drone_status=drone_status,
            monitored_zone=zone,
        )
    )
    return SimulatedStep(frame=frame, telemetry=telemetry)


def build_scenarios(drone_id: str = "DRONE-FLYT-01") -> dict[str, ScenarioDefinition]:
    today = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0)
    midnight = today.replace(hour=0, minute=5) + timedelta(days=1)

    full_day_steps = [
        _step(
            frame_id="F001",
            drone_id=drone_id,
            ts=today,
            zone="Main Gate",
            description="A blue Ford F150 is visible entering near the Main Gate.",
            entity_hints={"vehicle": "veh:blue-ford-f150"},
        ),
        _step(
            frame_id="F002",
            drone_id=drone_id,
            ts=today + timedelta(minutes=1),
            zone="Parking Area",
            description="The blue Ford F150 is moving inside the property through the Parking Area.",
            entity_hints={"vehicle": "veh:blue-ford-f150"},
        ),
        _step(
            frame_id="F003",
            drone_id=drone_id,
            ts=today + timedelta(minutes=2),
            zone="Garage",
            description="The same blue Ford F150 truck is parked near the Garage.",
            speed=0.0,
            drone_status="hovering",
            entity_hints={"vehicle": "veh:blue-ford-f150"},
        ),
        _step(
            frame_id="F004",
            drone_id=drone_id,
            ts=today + timedelta(minutes=15),
            zone="Warehouse",
            description="A person is standing near the Warehouse entrance.",
            entity_hints={"person": "person:warehouse-01"},
        ),
        _step(
            frame_id="F005",
            drone_id=drone_id,
            ts=today + timedelta(minutes=30),
            zone="Parking Area",
            description="A white car enters the Parking Area.",
            entity_hints={"vehicle": "veh:white-car-01"},
        ),
        _step(
            frame_id="F006",
            drone_id=drone_id,
            ts=today + timedelta(minutes=45),
            zone="Loading Zone",
            description="A silver Mercedes Sprinter van is stopped at the Loading Zone.",
            speed=0.0,
            entity_hints={"vehicle": "veh:silver-mercedes-sprinter"},
        ),
        _step(
            frame_id="F007",
            drone_id=drone_id,
            ts=today + timedelta(hours=3),
            zone="Main Gate",
            description="The blue Ford F150 is visible entering the Main Gate again.",
            entity_hints={"vehicle": "veh:blue-ford-f150"},
        ),
        _step(
            frame_id="F008",
            drone_id=drone_id,
            ts=midnight,
            zone="Main Gate",
            description="A person appears near the Main Gate at midnight.",
            altitude=28.0,
            entity_hints={"person": "person:midnight-gate-01"},
        ),
        _step(
            frame_id="F009",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=6),
            zone="Main Gate",
            description="The same person remains near the Main Gate after five minutes.",
            altitude=28.0,
            speed=0.0,
            drone_status="hovering",
            entity_hints={"person": "person:midnight-gate-01"},
        ),
        _step(
            frame_id="F010",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=8),
            zone="Main Gate",
            description="The person leaves the Main Gate area.",
            entity_hints={"person": "person:midnight-gate-01"},
        ),
        _step(
            frame_id="F011",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=12),
            zone="Boundary Area",
            description="A person is detected walking near the Boundary Area fence.",
            entity_hints={"person": "person:boundary-01"},
        ),
        _step(
            frame_id="F012",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=18),
            zone="Main Gate",
            description="Routine perimeter patrol completed with no active movement.",
            drone_status="returning_to_dock",
        ),
    ]

    nighttime_steps = [
        _step(
            frame_id="N001",
            drone_id=drone_id,
            ts=midnight,
            zone="Main Gate",
            description="A person appears near the Main Gate at midnight.",
            entity_hints={"person": "person:night-01"},
        ),
        _step(
            frame_id="N002",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=6),
            zone="Main Gate",
            description="The same person remains near the Main Gate after six minutes.",
            speed=0.0,
            drone_status="hovering",
            entity_hints={"person": "person:night-01"},
        ),
        _step(
            frame_id="N003",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=10),
            zone="Boundary Area",
            description="A person is detected near the Boundary Area perimeter.",
            entity_hints={"person": "person:night-02"},
        ),
        _step(
            frame_id="N004",
            drone_id=drone_id,
            ts=midnight + timedelta(minutes=14),
            zone="Warehouse",
            description="A person enters the restricted Warehouse zone.",
            entity_hints={"person": "person:night-02"},
        ),
    ]

    incomplete_steps = [
        _step(
            frame_id="E001",
            drone_id=drone_id,
            ts=today,
            zone="Main Gate",
            description="A white Toyota Camry enters the Main Gate.",
            entity_hints={"vehicle": "veh:white-toyota-camry"},
        ),
        _step(
            frame_id="E002",
            drone_id=drone_id,
            ts=today + timedelta(minutes=2),
            zone="Loading Zone",
            description="A truck is visible near the Loading Zone.",
            omit_telemetry=True,
        ),
        _step(
            frame_id="E003",
            drone_id=drone_id,
            ts=today + timedelta(minutes=4),
            zone="Parking Area",
            description="The white Toyota Camry is parked in the Parking Area.",
            entity_hints={"vehicle": "veh:white-toyota-camry"},
        ),
    ]

    return {
        "full_day_patrol": ScenarioDefinition(
            scenario_id="full_day_patrol",
            name="Full-Day Industrial Property Patrol",
            description=(
                "Covers all 6 property zones including Ford F150 tracking, repeated entry, "
                "Warehouse entry, midnight Main Gate loitering, and Boundary Area activity."
            ),
            highlights=[
                "Blue Ford F150 tracked across Main Gate -> Parking Area -> Garage",
                "Repeated vehicle entry notice",
                "Restricted Warehouse person alert",
                "Midnight Main Gate loitering (>5 min) high-priority alert",
                "Nighttime Boundary Area medium-priority alert",
            ],
            steps=full_day_steps,
        ),
        "nighttime_intrusion": ScenarioDefinition(
            scenario_id="nighttime_intrusion",
            name="Nighttime Perimeter & Intrusion Response",
            description="Focused nighttime scenario testing loitering, boundary, and warehouse rules.",
            highlights=[
                "Main Gate loitering alert",
                "Boundary Area nighttime alert",
                "Warehouse restricted entry alert",
            ],
            steps=nighttime_steps,
        ),
        "incomplete_telemetry_edge": ScenarioDefinition(
            scenario_id="incomplete_telemetry_edge",
            name="Missing Telemetry Resilience Scenario",
            description="Demonstrates explicit incomplete_context handling when drone telemetry drops.",
            highlights=[
                "Normal telemetry correlation",
                "Explicit incomplete_context flagging on missing telemetry",
            ],
            steps=incomplete_steps,
        ),
    }
