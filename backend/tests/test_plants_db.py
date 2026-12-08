"""Tests for the SQLite plant store (v1.1.0). Uses temp DB files, cleaned up."""
import json
import os
import tempfile
from pathlib import Path

import pytest

from verterra.store import Store, load_catalog

CATALOG = load_catalog()


@pytest.fixture()
def store(tmp_path):
    return Store(tmp_path / "test.db")


def test_seed_count_at_least_150(store):
    n = store.seed_plants(CATALOG)
    assert n >= 150
    assert store.plant_count() == n


def test_seed_is_idempotent(store):
    assert store.seed_plants(CATALOG) >= 150
    assert store.seed_plants(CATALOG) == 0  # second seed inserts nothing
    assert store.plant_count() >= 150


def test_get_plant_roundtrip(store):
    store.seed_plants(CATALOG)
    tomato = store.get_plant("tomato")
    assert tomato["scientific_name"] == "Solanum lycopersicum"
    assert tomato["systems"]["substrate"] == "excellent"
    assert tomato["has_recipe"] is True
    assert store.get_plant("not-a-plant") is None


def test_list_filters(store):
    store.seed_plants(CATALOG)
    leafy = store.list_plants(category="leafy-greens", limit=500)
    assert leafy and all(p["category"] == "leafy-greens" for p in leafy)
    nft = store.list_plants(system="nft", limit=500)
    assert nft and all(p["systems"]["nft"] in ("excellent", "good", "fair") for p in nft)
    soil_only = store.list_plants(system="soil-field", limit=500)
    assert len(soil_only) >= 150  # every crop grows in soil/field
    page1 = store.list_plants(limit=10, offset=0)
    page2 = store.list_plants(limit=10, offset=10)
    assert len(page1) == 10 and {p["slug"] for p in page1}.isdisjoint({p["slug"] for p in page2})


def test_import_validation_rejects_bad_plant():
    from pydantic import ValidationError
    from verterra.plants import Plant
    bad = {"slug": "bad plant!", "common_name": "Bad", "scientific_name": "Badus",
           "family": "X", "category": "herbs", "edible_part": "leaf",
           "growth_habit": "bushy", "life_cycle": "annual",
           "systems": {"nft": "good"},  # incomplete systems
           "dli_mol_m2_day": [20, 10],  # inverted range
           "photoperiod_h": [14, 16], "temp_day_c": [20, 25], "temp_night_c": [16, 20],
           "rh_pct": [60, 70], "vpd_kpa_target": 1.0, "ec_ds_m": [1.0, 2.0],
           "ph": [5.5, 6.5], "days_to_germination": [5, 10],
           "days_to_harvest": [30, 50], "spacing_cm": [15, 20]}
    with pytest.raises(ValidationError):
        Plant(**bad)


def test_upsert_and_persistence_across_reopen(tmp_path):
    path = tmp_path / "reopen.db"
    s1 = Store(path)
    s1.seed_plants(CATALOG)
    s1.save_zone("zone-1", 22.0, 1.8, '{"temp_c": 21.5}', "2026-12-06T00:00:00Z")
    s1.log_audit("2026-12-06T00:00:00Z", "test.action", "hello")
    s1.conn.close()
    s2 = Store(path)  # reopen
    assert s2.plant_count() >= 150
    assert s2.get_plant("basil")["common_name"] == "Basil"
    assert len(s2.load_zones()) == 1
    assert s2.load_audit()[0]["detail"] == "hello"
    s2.conn.close()


def test_zones_batches_tasks_persist(store):
    store.save_zone("z1", 22.0, 1.8, "{}", "2026-12-06T00:00:00Z")
    store.save_batch("VT-1", "basil", "z1", 3, "seedling", "[]", "2026-12-06T00:00:00Z")
    store.save_task({"id": "t1", "kind": "scout", "zone_id": "z1",
                     "detail": "pass", "status": "queued",
                     "created": "2026-12-06T00:00:00Z"})
    assert store.load_zones()[0]["zone_id"] == "z1"
    assert store.load_batches()[0]["crop"] == "basil"
    assert store.load_tasks()[0]["kind"] == "scout"
    counts = store.counts()
    assert counts["zones"] == 1 and counts["batches"] == 1 and counts["tasks"] == 1
