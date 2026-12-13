"""
Reproducible experiment runner for Drone Security Analyst.
Executes real scenarios through FrameProcessingPipeline and measures:
1. Multi-frame event correlation compression ratio
2. Nighttime loitering threshold sensitivity (180s vs 300s vs 420s)
3. Alert deduplication effectiveness
4. Missing telemetry handling
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.intelligence import Alert, Event
from app.models.surveillance import VideoFrame
from app.processing.pipeline import FrameProcessingPipeline
from app.repositories.seed import seed_initial_data
from app.rules.engine import SecurityRuleEngine
from app.simulation.scenarios import build_scenarios


async def run_scenario_experiment(scenario_id: str, loitering_threshold_sec: int = 300) -> dict:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    with Session() as db:
        seed_initial_data(db)
        from app.models.intelligence import AlertRule

        rule = db.get(AlertRule, "RULE_NIGHTTIME_LOITERING")
        if rule:
            params = dict(rule.parameters)
            params["min_duration_seconds"] = loitering_threshold_sec
            rule.parameters = params
            db.commit()

        pipeline = FrameProcessingPipeline(rule_engine=SecurityRuleEngine())
        scenario = build_scenarios()[scenario_id]
        for step in scenario.steps:
            await pipeline.process_frame(db, step.frame, step.telemetry)

        frames = db.query(VideoFrame).all()
        events = db.query(Event).all()
        alerts = db.query(Alert).all()
        incomplete = sum(1 for f in frames if f.context_status != "complete")
        return {
            "scenario_id": scenario_id,
            "loitering_threshold_sec": loitering_threshold_sec,
            "frames": len(frames),
            "events": len(events),
            "alerts": len(alerts),
            "alert_rules": [a.rule_id for a in alerts],
            "incomplete_frames": incomplete,
        }


async def main() -> None:
    print("=== Experiment 1: Full-Day Patrol Compression & Alerting ===")
    res_full = await run_scenario_experiment("full_day_patrol", 300)
    print(res_full)

    print("\n=== Experiment 2: Loitering Threshold Sensitivity ===")
    for thresh in (180, 300, 420):
        res = await run_scenario_experiment("nighttime_intrusion", thresh)
        print(f"threshold={thresh}s -> alerts={res['alerts']}, rules={res['alert_rules']}")

    print("\n=== Experiment 3: Missing Telemetry Resilience ===")
    res_inc = await run_scenario_experiment("incomplete_telemetry_edge", 300)
    print(res_inc)


if __name__ == "__main__":
    asyncio.run(main())
