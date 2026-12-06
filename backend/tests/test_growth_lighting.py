import pytest
from verterra.growth import stage_for_day, temperature_suitability, forecast_yield_g_per_plant
from verterra.lighting import build_schedule, lights_on_now

LETTUCE = {"germination": (0, 4), "seedling": (5, 12), "vegetative": (13, 30), "harvest_ready": (31, 35)}

def test_stage_progression():
    assert stage_for_day(0, LETTUCE) == "germination"
    assert stage_for_day(10, LETTUCE) == "seedling"
    assert stage_for_day(20, LETTUCE) == "vegetative"
    assert stage_for_day(33, LETTUCE) == "harvest_ready"
    assert stage_for_day(99, LETTUCE) == "harvest_ready"

def test_stage_rejects_negative_day():
    with pytest.raises(ValueError):
        stage_for_day(-1, LETTUCE)

def test_temp_suitability():
    assert temperature_suitability(22.0, 22.0, 14.0, 30.0) == pytest.approx(1.0)
    assert temperature_suitability(5.0, 22.0, 14.0, 30.0) == 0.0
    assert temperature_suitability(35.0, 22.0, 14.0, 30.0) == 0.0
    assert 0 < temperature_suitability(18.0, 22.0, 14.0, 30.0) < 1

def test_yield_forecast_scales_with_dli():
    full = forecast_yield_g_per_plant(180, 14, 14, 22, 22, 14, 30)
    half = forecast_yield_g_per_plant(180, 7, 14, 22, 22, 14, 30)
    assert full == pytest.approx(180.0)
    assert half == pytest.approx(90.0)

def test_yield_forecast_zero_at_lethal_temp():
    assert forecast_yield_g_per_plant(180, 14, 14, 40, 22, 14, 30) == 0.0

def test_lighting_schedule_ppfd():
    sched = build_schedule(14.0, 16.0, fixture_max_ppfd=800.0)
    assert sched.required_ppfd == pytest.approx(243.1, abs=0.5)
    assert sched.photoperiod_h == 16.0
    assert sched.dim_level_percent <= 100.0

def test_lighting_derates_when_fixture_too_weak():
    sched = build_schedule(30.0, 12.0, fixture_max_ppfd=200.0)
    assert sched.required_ppfd == 200.0
    assert sched.target_dli < 30.0  # shortfall reported, not hidden
    assert sched.dim_level_percent == 100.0

def test_lights_on_now():
    sched = build_schedule(14.0, 16.0, on_hour=6.0)
    assert lights_on_now(sched, 12.0) is True
    assert lights_on_now(sched, 2.0) is False
