import pytest
from verterra.nutrients import ec_dose_ml, ph_dose_ml, water_balance

def test_ec_dose():
    # deficit 0.4 dS/m, 50 L tank, 0.05 per mL/L -> 0.4/0.05*50 = 400 mL
    assert ec_dose_ml(1.4, 1.8, 50.0) == pytest.approx(400.0)

def test_ec_dose_zero_when_at_target():
    assert ec_dose_ml(1.8, 1.8, 50.0) == 0.0
    assert ec_dose_ml(2.0, 1.8, 50.0) == 0.0

def test_ph_dose():
    # 0.5 pH over target, 50 L, 0.02 per mL/L -> 0.5/0.02*50 = 1250 mL
    assert ph_dose_ml(6.5, 6.0, 50.0) == pytest.approx(1250.0)

def test_ph_dose_zero_when_low():
    assert ph_dose_ml(5.5, 6.0, 50.0) == 0.0

def test_water_balance_recapture_beats_no_recapture():
    with_rec = water_balance(100.0, 0.6, 0.25, 0.8)
    without = water_balance(100.0, 0.6, 0.25, 0.0)
    assert with_rec.net_fresh_water_l < without.net_fresh_water_l
    assert with_rec.net_fresh_water_l < 100.0
    assert 0 < with_rec.recovery_fraction <= 1

def test_water_balance_rejects_bad_fractions():
    with pytest.raises(ValueError):
        water_balance(100.0, 0.8, 0.5, 0.5)
