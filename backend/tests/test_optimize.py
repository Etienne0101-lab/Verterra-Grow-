"""Tests for the optimiser (v1.1.0): gap analysis, zone compatibility,
rotation rules, yield/water estimation."""
from verterra.optimize import (estimate_yield_water, gap_analysis,
                               rotation_suggestions, zone_compatibility)
from verterra.store import load_catalog

BY_SLUG = {p["slug"]: p for p in load_catalog()}
PLANTS = load_catalog()


def test_gap_analysis_all_in_range():
    tomato = BY_SLUG["tomato"]
    res = gap_analysis(tomato, {"temp_day_c": 24, "temp_night_c": 19, "rh_pct": 65,
                                "ec_ds_m": 2.4, "ph": 5.8, "dli_mol_m2_day": 22,
                                "photoperiod_h": 16})
    assert res["recommendations"] == [] and res["out_of_range"] == []


def test_gap_analysis_flags_hot_and_high_ec():
    tomato = BY_SLUG["tomato"]
    res = gap_analysis(tomato, {"temp_day_c": 35, "ec_ds_m": 4.0, "ph": 5.8})
    params = [r["parameter"] for r in res["recommendations"]]
    assert "temp_day_c" in params and "ec_ds_m" in params
    hot = next(r for r in res["recommendations"] if r["parameter"] == "temp_day_c")
    assert hot["change"] < 0 and "lower" in hot["action"]
    assert hot["priority"] in ("high", "medium")
    assert all("expected_effect" in r for r in res["recommendations"])


def test_zone_compatibility_similar_crops_score_high():
    res = zone_compatibility([BY_SLUG["butterhead-lettuce"], BY_SLUG["spinach"],
                              BY_SLUG["arugula"]])
    assert res["compatibility_score"] >= 50
    assert res["conflicts"] == []
    assert 18 <= res["setpoints"]["temp_day_c"] <= 24


def test_zone_compatibility_conflicting_crops_flagged():
    res = zone_compatibility([BY_SLUG["tomato"], BY_SLUG["butterhead-lettuce"]])
    assert res["compatibility_score"] < 100
    assert res["conflicts"], "tomato vs lettuce DLI/EC should conflict"
    assert any(c["parameter"] == "dli_mol_m2_day" for c in res["conflicts"])
    assert res["verdict"]


def test_zone_compatibility_identical_crop_is_100():
    res = zone_compatibility([BY_SLUG["basil"], BY_SLUG["basil"]])
    assert res["compatibility_score"] == 100.0
    assert res["conflicts"] == []


def test_rotation_flags_same_family():
    res = rotation_suggestions(PLANTS, "Solanaceae", limit=5)
    assert all(p["family"] != "Solanaceae" for p in res["suggested"])
    flagged = {p["slug"] for p in res["flagged_same_family"]}
    assert "tomato" in flagged and "eggplant" in flagged
    assert "flag" in res["flagged_same_family"][0]


def test_rotation_no_previous_family_suggests_any():
    res = rotation_suggestions(PLANTS, None, limit=5)
    assert len(res["suggested"]) == 5 and res["flagged_same_family"] == []


def test_estimate_yield_scales_with_dli():
    tomato = BY_SLUG["tomato"]
    full = estimate_yield_water(tomato, dli=22, mean_temp_c=24, plants_count=10)
    half = estimate_yield_water(tomato, dli=11, mean_temp_c=24, plants_count=10)
    assert full["estimated_yield_g_per_plant"] > half["estimated_yield_g_per_plant"]
    assert full["estimated_total_yield_g"] == full["estimated_yield_g_per_plant"] * 10
    assert full["estimated_water_l_per_day"] > 0
    assert "MODEL ESTIMATE" in full["estimate_type"]
    assert "formula" in full


def test_estimate_yield_zero_at_lethal_temp():
    tomato = BY_SLUG["tomato"]
    res = estimate_yield_water(tomato, dli=22, mean_temp_c=45)
    assert res["estimated_yield_g_per_plant"] == 0
    assert res["temperature_suitability"] == 0
