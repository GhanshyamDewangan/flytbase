from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.intelligence import AlertRule
from app.models.surveillance import Drone


def seed_initial_data(db: Session) -> None:
    """Idempotently seed default drone and configurable security alert rules."""
    settings = get_settings()

    drone = db.get(Drone, "DRONE-FLYT-01")
    if drone is None:
        db.add(
            Drone(
                id="DRONE-FLYT-01",
                name="FlytGuard Perimeter Alpha",
                model="FlytDock-X1",
                dock_location="Main Dock - North Roof",
                status="docked",
                home_latitude=37.4220,
                home_longitude=-122.0841,
            )
        )

    default_rules = [
        {
            "rule_id": "RULE_NIGHTTIME_LOITERING",
            "name": "Nighttime Loitering",
            "description": (
                "Triggers a high-priority alert when a person remains in the Main Gate zone "
                "beyond the configured duration threshold during nighttime hours."
            ),
            "rule_type": "loitering",
            "severity": "high",
            "enabled": True,
            "parameters": {
                "zone": "Main Gate",
                "min_duration_seconds": settings.loitering_threshold_seconds,
                "night_start_hour": settings.nighttime_start_hour,
                "night_end_hour": settings.nighttime_end_hour,
            },
        },
        {
            "rule_id": "RULE_RESTRICTED_AREA_ENTRY",
            "name": "Restricted Area Entry",
            "description": (
                "Triggers a high-priority alert when a person is detected entering a restricted "
                "zone such as the Warehouse."
            ),
            "rule_type": "restricted_entry",
            "severity": "high",
            "enabled": True,
            "parameters": {
                "restricted_zones": ["Warehouse"],
            },
        },
        {
            "rule_id": "RULE_NIGHTTIME_BOUNDARY_ACTIVITY",
            "name": "Nighttime Boundary Activity",
            "description": (
                "Triggers a medium-priority alert when a person is detected near the Boundary Area "
                "during configured restricted nighttime hours."
            ),
            "rule_type": "boundary_night_activity",
            "severity": "medium",
            "enabled": True,
            "parameters": {
                "zone": "Boundary Area",
                "night_start_hour": settings.nighttime_start_hour,
                "night_end_hour": settings.nighttime_end_hour,
            },
        },
        {
            "rule_id": "RULE_REPEATED_VEHICLE_ENTRY",
            "name": "Repeated Vehicle Entry",
            "description": (
                "Generates an informational notice when an identifiable vehicle is observed "
                "entering the property multiple times. Not auto-classified as a threat."
            ),
            "rule_type": "repeated_vehicle",
            "severity": "info",
            "enabled": True,
            "parameters": {
                "min_entries": settings.repeated_vehicle_threshold,
            },
        },
    ]

    for rule_data in default_rules:
        if db.get(AlertRule, rule_data["rule_id"]) is None:
            db.add(AlertRule(**rule_data))

    db.commit()
