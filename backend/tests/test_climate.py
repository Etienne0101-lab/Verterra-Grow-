"""Tests for climate formulas — values checked against standard references."""
import math
import pytest
from verterra.climate import (saturation_vapour_pressure_kpa,
                              vapour_pressure_deficit_kpa, dli_from_ppfd,
                              ppfd_for_dli, vpd_status, PIDController)

def test_svp_at_25c():
    # SVP at 25 C is ~3.17 kPa (standard tables).
    assert saturation_vapour_pressure_kpa(25.0) == pytest.approx(3.17, abs=0.02)

def test_vpd_25c_60rh():
    # VPD = 3.17 * (1 - 0.60) ≈ 1.27 kPa.
    assert vapour_pressure_deficit_kpa(25.0, 60.0) == pytest.approx(1.27, abs=0.03)

def test_vpd_saturated_air_is_zero():
    assert vapour_pressure_deficit_kpa(22.0, 100.0) == pytest.approx(0.0)

def test_vpd_rejects_bad_rh():
    with pytest.raises(ValueError):
        vapour_pressure_deficit_kpa(22.0, 120.0)

def test_dli_roundtrip():
    # 200 umol/m2/s for 16 h = 11.52 mol/m2/d.
    assert dli_from_ppfd(200.0, 16.0) == pytest.approx(11.52, abs=0.01)
    assert ppfd_for_dli(11.52, 16.0) == pytest.approx(200.0, abs=0.5)

def test_dli_zero_light():
    assert dli_from_ppfd(0.0, 16.0) == 0.0

def test_vpd_status_bands():
    assert vpd_status(0.2) == "too_low"
    assert vpd_status(0.9) == "optimal"
    assert vpd_status(1.4) == "high"
    assert vpd_status(2.0) == "too_high"

def test_pid_drives_toward_setpoint():
    pid = PIDController(kp=2.0, ki=0.1, kd=0.0, setpoint=22.0)
    out = pid.update(18.0, dt_s=1.0)
    assert out > 0  # below setpoint -> positive output
    out2 = pid.update(26.0, dt_s=1.0)
    assert out2 < out  # above setpoint -> smaller output

def test_pid_output_clamped():
    pid = PIDController(kp=100.0, ki=0.0, kd=0.0, setpoint=22.0, output_limits=(0, 100))
    assert pid.update(0.0, dt_s=1.0) == 100.0

def test_pid_rejects_bad_dt():
    pid = PIDController(1, 0, 0, 22.0)
    with pytest.raises(ValueError):
        pid.update(20.0, dt_s=0)
