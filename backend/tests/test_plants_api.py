"""API smoke tests for the v1.1.0 plant database endpoints."""
from fastapi.testclient import TestClient

from app import app

c = TestClient(app)

NEW_PLANT = {
    "slug": "test-plant-api", "common_name": "Test Plant", "scientific_name": "Testus plantus",
    "family": "Testaceae", "category": "herbs", "edible_part": "leaf",
    "growth_habit": "bushy", "life_cycle": "annual",
    "systems": {"nft": "good", "dwc": "good", "aeroponic": "good",
                "substrate": "excellent", "soil-field": "excellent"},
    "dli_mol_m2_day": [12, 16], "photoperiod_h": [14, 16],
    "temp_day_c": [20, 25], "temp_night_c": [16, 20], "rh_pct": [60, 70],
    "vpd_kpa_target": 1.0, "ec_ds_m": [1.2, 1.8], "ph": [5.8, 6.5],
    "days_to_germination": [5, 10], "days_to_harvest": [30, 50],
    "spacing_cm": [15, 20], "expected_yield_g_per_plant": [50, 100],
    "water_use": "medium", "confidence": "low",
    "traits": {"leaf_shape": "oval", "leaf_arrangement": "opposite",
               "flower_colour": "white", "height_cm": [30, 50], "season": ["summer"]},
}


def test_plants_list_full_catalog():
    r = c.get("/api/v1/plants", params={"limit": 500})
    assert r.status_code == 200
    assert r.json()["total"] >= 150
    assert len(r.json()["plants"]) >= 150


def test_plants_filters_and_pagination():
    r = c.get("/api/v1/plants", params={"category": "berries", "limit": 5, "offset": 0})
    assert r.status_code == 200
    assert all(p["category"] == "berries" for p in r.json()["plants"])
    r2 = c.get("/api/v1/plants", params={"category": "berries", "limit": 5, "offset": 5})
    assert {p["slug"] for p in r.json()["plants"]}.isdisjoint(
        {p["slug"] for p in r2.json()["plants"]})
    r = c.get("/api/v1/plants", params={"system": "nft", "limit": 500})
    assert all(p["systems"]["nft"] in ("excellent", "good", "fair")
               for p in r.json()["plants"])


def test_plant_detail_and_404():
    r = c.get("/api/v1/plants/tomato")
    assert r.status_code == 200 and r.json()["scientific_name"] == "Solanum lycopersicum"
    assert c.get("/api/v1/plants/no-such-plant").status_code == 404


def test_plant_search():
    r = c.get("/api/v1/plants/search", params={"q": "basil"})
    assert r.status_code == 200
    assert r.json()["results"][0]["plant"]["slug"] == "basil"
    r = c.get("/api/v1/plants/search", params={"q": "zzzzqqq"})
    assert r.json()["count"] == 0


def test_identify_endpoint():
    r = c.post("/api/v1/identify", json={
        "leaf_shape": "compound", "leaf_arrangement": "alternate",
        "flower_colour": "yellow", "edible_part": "fruit",
        "plant_height_cm": 150, "season": "summer"})
    assert r.status_code == 200
    assert "tomato" in [x["plant"]["slug"] for x in r.json()["candidates"][:3]]
    r = c.post("/api/v1/identify", json={})
    assert r.status_code == 200 and r.json()["count"] == 0


def test_optimize_crop_endpoint():
    r = c.post("/api/v1/optimize/crop", json={
        "crop": "tomato", "temp_day_c": 35, "ec_ds_m": 4.0, "ph": 5.8})
    assert r.status_code == 200
    assert any(rec["parameter"] == "temp_day_c" for rec in r.json()["recommendations"])
    assert c.post("/api/v1/optimize/crop", json={"crop": "nope"}).status_code == 404


def test_optimize_zone_endpoint():
    r = c.post("/api/v1/optimize/zone", json={
        "crops": ["butterhead-lettuce", "spinach", "arugula"]})
    assert r.status_code == 200
    assert r.json()["compatibility_score"] >= 50
    r = c.post("/api/v1/optimize/zone", json={"crops": ["tomato", "butterhead-lettuce"]})
    assert r.json()["conflicts"]
    assert "rotation" in r.json()


def test_optimize_rotation_and_estimate():
    r = c.post("/api/v1/optimize/rotation", json={"previous_family": "Solanaceae"})
    assert r.status_code == 200
    assert all(p["family"] != "Solanaceae" for p in r.json()["suggested"])
    r = c.post("/api/v1/optimize/estimate", json={
        "crop": "tomato", "dli_mol_m2_day": 22, "mean_temp_c": 24, "plants": 10})
    assert r.status_code == 200 and r.json()["estimated_total_yield_g"] > 0


def test_db_stats():
    r = c.get("/api/v1/db/stats")
    assert r.status_code == 200
    assert r.json()["counts"]["plants"] >= 150
    assert r.json()["db_path"].endswith(".db")


def test_import_rejects_duplicate_and_accepts_new():
    r = c.post("/api/v1/plants/import", json=NEW_PLANT)
    if r.status_code == 409:
        return  # already inserted by a previous run against the shared DB
    assert r.status_code == 201, r.text
    r2 = c.post("/api/v1/plants/import", json=NEW_PLANT)
    assert r2.status_code == 409


def test_import_rejects_invalid():
    bad = dict(NEW_PLANT, slug="bad-plant-x", dli_mol_m2_day=[20, 10])
    r = c.post("/api/v1/plants/import", json=bad)
    assert r.status_code == 422


def test_recipes_still_work_from_db():
    r = c.get("/api/v1/recipes")
    assert r.status_code == 200 and r.json()["count"] == 12
    r = c.get("/api/v1/recipes/butterhead-lettuce")
    assert r.status_code == 200 and r.json()["dli_mol_m2_day"] == 14
    assert r.json()["stage_days"]["germination"] == [0, 4]
