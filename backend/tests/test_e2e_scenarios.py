from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _ingest(
    client: TestClient,
    *,
    frame_id: str,
    ts: datetime,
    zone: str,
    description: str,
    entity_hints: dict[str, str] | None = None,
    omit_telemetry: bool = False,
):
    payload: dict = {
        "frame": {
            "frame_id": frame_id,
            "drone_id": "DRONE-FLYT-01",
            "timestamp": ts.isoformat(),
            "description": description,
            "source_type": "simulated_text",
            "entity_hints": entity_hints or {},
        },
        "telemetry": None
        if omit_telemetry
        else {
            "frame_id": frame_id,
            "timestamp": ts.isoformat(),
            "drone_id": "DRONE-FLYT-01",
            "latitude": 37.4225,
            "longitude": -122.0845,
            "altitude": 35.0,
            "heading": 90.0,
            "speed": 5.0,
            "drone_status": "patrolling",
            "monitored_zone": zone,
        },
    }
    return client.post("/api/v1/frames/ingest", json=payload)


def test_scenario_1_and_2_truck_entry_and_multi_frame_correlation(client: TestClient):
    t0 = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)

    r1 = _ingest(
        client,
        frame_id="S1-F001",
        ts=t0,
        zone="Main Gate",
        description="A blue Ford F150 is visible entering near the Main Gate.",
        entity_hints={"vehicle": "veh:blue-ford-f150"},
    )
    assert r1.status_code == 200
    assert r1.json()["duplicate"] is False

    r2 = _ingest(
        client,
        frame_id="S1-F002",
        ts=t0 + timedelta(minutes=1),
        zone="Garage",
        description="The same blue Ford F150 truck is parked near the Garage.",
        entity_hints={"vehicle": "veh:blue-ford-f150"},
    )
    assert r2.status_code == 200

    # Verify correlated into a single logical event spanning Main Gate -> Garage
    events = client.get("/api/v1/events").json()["items"]
    assert len(events) == 1
    assert events[0]["observation_count"] == 2
    assert events[0]["zones_visited"] == ["Main Gate", "Garage"]
    assert set(events[0]["supporting_frame_ids"]) == {"S1-F001", "S1-F002"}


def test_scenario_3_nighttime_loitering_alert(client: TestClient):
    midnight = datetime(2026, 12, 12, 0, 5, tzinfo=timezone.utc)
    _ingest(
        client,
        frame_id="S3-F001",
        ts=midnight,
        zone="Main Gate",
        description="A person appears near the Main Gate at midnight.",
        entity_hints={"person": "person:gate-loiterer"},
    )
    _ingest(
        client,
        frame_id="S3-F002",
        ts=midnight + timedelta(minutes=6),
        zone="Main Gate",
        description="The same person remains near the Main Gate after five minutes.",
        entity_hints={"person": "person:gate-loiterer"},
    )

    alerts = client.get("/api/v1/alerts?severity=high").json()["items"]
    assert len(alerts) == 1
    assert alerts[0]["rule_id"] == "RULE_NIGHTTIME_LOITERING"
    assert alerts[0]["status"] == "active"

    # Acknowledge and resolve workflow
    aid = alerts[0]["alert_id"]
    ack = client.patch(f"/api/v1/alerts/{aid}/acknowledge")
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    res = client.patch(f"/api/v1/alerts/{aid}/resolve")
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"


def test_scenario_4_restricted_warehouse_entry_alert(client: TestClient):
    daytime = datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc)
    _ingest(
        client,
        frame_id="S4-F001",
        ts=daytime,
        zone="Warehouse",
        description="A person is standing near the Warehouse entrance.",
        entity_hints={"person": "person:wh-01"},
    )
    alerts = client.get("/api/v1/alerts").json()["items"]
    assert any(a["rule_id"] == "RULE_RESTRICTED_AREA_ENTRY" and a["severity"] == "high" for a in alerts)


def test_scenario_5_and_6_search_and_assistant_counts(client: TestClient):
    t0 = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
    _ingest(
        client,
        frame_id="S5-F001",
        ts=t0,
        zone="Main Gate",
        description="A blue Ford F150 is visible near the Main Gate.",
        entity_hints={"vehicle": "veh:blue-ford-f150"},
    )
    _ingest(
        client,
        frame_id="S5-F002",
        ts=t0 + timedelta(minutes=10),
        zone="Parking Area",
        description="A white car enters the Parking Area.",
        entity_hints={"vehicle": "veh:white-car-01"},
    )

    # Scenario 5: Search truck events/frames
    truck_frames = client.get("/api/v1/frames/search?category=truck").json()
    assert truck_frames["total"] == 1
    assert truck_frames["items"][0]["frame_id"] == "S5-F001"

    # Scenario 6: Assistant answers with database-backed count
    chat = client.post(
        "/api/v1/assistant/chat",
        json={"query": "How many vehicles entered today?"},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert "2" in body["answer"]
    assert "get_vehicle_activity" in body["tools_used"]
    assert "S5-F001" in body["supporting_frame_ids"]


def test_scenario_7_deterministic_processing_without_llm(client: TestClient):
    t0 = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
    resp = _ingest(
        client,
        frame_id="S7-F001",
        ts=t0,
        zone="Loading Zone",
        description="A silver Mercedes Sprinter van is stopped at the Loading Zone.",
    )
    assert resp.status_code == 200
    detail = client.get("/api/v1/frames/S7-F001").json()
    assert detail["detected_objects"][0]["brand"] == "Mercedes"
    assert detail["detected_objects"][0]["model"] == "Sprinter"


def test_scenario_8_duplicate_frame_idempotency(client: TestClient):
    t0 = datetime(2026, 12, 12, 13, 0, tzinfo=timezone.utc)
    r1 = _ingest(
        client,
        frame_id="S8-F001",
        ts=t0,
        zone="Main Gate",
        description="A blue Ford F150 is visible near the Main Gate.",
    )
    r2 = _ingest(
        client,
        frame_id="S8-F001",
        ts=t0,
        zone="Main Gate",
        description="A blue Ford F150 is visible near the Main Gate.",
    )
    assert r1.json()["duplicate"] is False
    assert r2.json()["duplicate"] is True
    assert client.get("/api/v1/analytics/overview").json()["total_frames"] == 1


def test_scenario_9_missing_telemetry_explicit_status(client: TestClient):
    t0 = datetime(2026, 12, 12, 14, 0, tzinfo=timezone.utc)
    r = _ingest(
        client,
        frame_id="S9-F001",
        ts=t0,
        zone="Loading Zone",
        description="A truck is visible near the Loading Zone.",
        omit_telemetry=True,
    )
    assert r.status_code == 200
    assert r.json()["context_status"] == "incomplete_context"
    detail = client.get("/api/v1/frames/S9-F001").json()
    assert detail["telemetry"] is None
    assert detail["context_status"] == "incomplete_context"


def test_scenario_10_no_matching_search_results_no_fabrication(client: TestClient):
    empty_search = client.get("/api/v1/frames/search?color=purple").json()
    assert empty_search["total"] == 0
    assert empty_search["items"] == []

    chat = client.post(
        "/api/v1/assistant/chat",
        json={"query": "Show all purple trucks"},
    )
    assert chat.status_code == 200
    assert "No matching records found" in chat.json()["answer"]
