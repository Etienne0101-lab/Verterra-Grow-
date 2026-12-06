from fastapi.testclient import TestClient
from verterra.twin import DigitalTwin

def test_twin_steps_and_stays_bounded():
    twin = DigitalTwin("zone-test")
    for _ in range(200):
        s = twin.step(60.0)
    assert 5.0 < s.temp_c < 40.0
    assert 30.0 <= s.rh_pct <= 98.0
    assert s.tick == 200
    assert s.vpd_kpa >= 0

def test_twin_lights_raise_temp_and_co2():
    twin = DigitalTwin("zone-test")
    twin.state.lights_on = True
    t0 = twin.state.temp_c
    for _ in range(120):
        twin.step(60.0)
    assert twin.state.temp_c > t0

def test_api_smoke():
    from app import app
    c = TestClient(app)
    r = c.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    r = c.get("/api/v1/recipes")
    assert r.status_code == 200 and r.json()["count"] >= 12
    r = c.get("/api/v1/recipes/butterhead-lettuce")
    assert r.status_code == 200 and r.json()["dli_mol_m2_day"] == 14
    r = c.get("/api/v1/recipes/not-a-crop")
    assert r.status_code == 404
    r = c.post("/api/v1/zones", json={"zone_id": "zone-1"})
    assert r.status_code == 201
    r = c.get("/api/v1/zones/zone-1")
    assert r.status_code == 200 and "vpd_kpa" in r.json()
    r = c.post("/api/v1/zones/zone-1/actuators", json={"lights_on": True, "fan_percent": 50})
    assert r.status_code == 200 and r.json()["state"]["lights_on"] is True
    r = c.get("/api/v1/zones/zone-1/safety")
    assert r.status_code == 200 and r.json()["safe_state_required"] is False
    r = c.post("/api/v1/batches", json={"crop": "basil", "zone_id": "zone-1"})
    assert r.status_code == 201
    bid = r.json()["batch_id"]
    r = c.get(f"/api/v1/batches/{bid}")
    assert r.status_code == 200 and "forecast_yield_g_per_plant" in r.json()
    r = c.post(f"/api/v1/batches/{bid}/advance", params={"days": 10})
    assert r.json()["stage"] == "seedling"
    r = c.post("/api/v1/tasks", json={"kind": "scout", "zone_id": "zone-1", "detail": "vision pass"})
    assert r.status_code == 201 and r.json()["status"] == "queued"
    r = c.post("/api/v1/simulate/step", json={"zone_id": "zone-1", "ticks": 10})
    assert r.status_code == 200 and r.json()["ticks"] == 10
    r = c.get("/api/v1/audit")
    assert r.status_code == 200 and len(r.json()["entries"]) > 0
