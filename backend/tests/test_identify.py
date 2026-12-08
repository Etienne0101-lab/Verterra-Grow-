"""Tests for plant identification (v1.1.0): name search + trait matching."""
from verterra.identify import search_plants, identify_by_traits
from verterra.store import load_catalog

PLANTS = load_catalog()


def test_name_search_finds_tomato():
    res = search_plants(PLANTS, "tomato")
    assert res and res[0]["plant"]["slug"] == "tomato"
    assert res[0]["score"] >= 0.9


def test_name_search_fuzzy_typo():
    res = search_plants(PLANTS, "tomatoe")  # typo
    assert res and res[0]["plant"]["slug"] == "tomato"


def test_name_search_scientific():
    res = search_plants(PLANTS, "Ocimum basilicum")
    assert res and res[0]["plant"]["slug"] == "basil"


def test_name_search_nonsense_returns_empty():
    assert search_plants(PLANTS, "zzzzqqq") == []
    assert search_plants(PLANTS, "") == []


def test_trait_set_resolves_tomato_in_top3():
    traits = {"leaf_shape": "compound", "leaf_arrangement": "alternate",
              "flower_colour": "yellow", "edible_part": "fruit",
              "plant_height_cm": 150, "season": "summer",
              "growth_habit": "bushy"}
    res = identify_by_traits(PLANTS, traits)
    assert res, "expected candidates"
    assert "tomato" in [r["plant"]["slug"] for r in res[:3]]
    top = res[0]
    assert top["score"] >= 50
    assert top["matched_traits"], "matches must be explainable"


def test_trait_set_resolves_lettuce_in_top3():
    traits = {"leaf_shape": "round", "leaf_arrangement": "rosette",
              "edible_part": "leaf", "plant_height_cm": 22,
              "season": "spring"}
    res = identify_by_traits(PLANTS, traits)
    assert res
    assert "butterhead-lettuce" in [r["plant"]["slug"] for r in res[:3]]


def test_unknown_traits_return_empty_or_low_score():
    # Contradictory / impossible trait set: no plant should score well.
    traits = {"leaf_shape": "needle", "leaf_arrangement": "whorled",
              "flower_colour": "black", "edible_part": "bark",
              "plant_height_cm": 5000, "season": "winter"}
    res = identify_by_traits(PLANTS, traits)
    assert res == [] or all(r["score"] < 50 for r in res)


def test_no_traits_returns_empty():
    assert identify_by_traits(PLANTS, {}) == []
    assert identify_by_traits(PLANTS, {"leaf_shape": None}) == []


def test_mismatches_are_reported():
    traits = {"leaf_shape": "compound", "flower_colour": "purple",
              "edible_part": "fruit"}
    res = identify_by_traits(PLANTS, traits)
    assert res
    assert any(r["mismatched_traits"] for r in res)
