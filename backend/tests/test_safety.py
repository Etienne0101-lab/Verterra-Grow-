from verterra.safety import check_interlocks, requires_safe_state, SAFE_STATE, Limits

def test_all_clear():
    assert check_interlocks(22.0, 65.0, 1.8, 6.0, 70.0) == []

def test_over_temp_is_critical():
    hits = check_interlocks(38.0, 65.0, 1.8, 6.0, 70.0)
    assert any(i.code == "OVER_TEMP" and i.severity == "critical" for i in hits)
    assert requires_safe_state(hits) is True

def test_flood_is_critical():
    hits = check_interlocks(22.0, 65.0, 1.8, 6.0, 99.0)
    assert any(i.code == "FLOOD_RISK" for i in hits)
    assert requires_safe_state(hits) is True

def test_ec_high_locks_dosing():
    hits = check_interlocks(22.0, 65.0, 4.5, 6.0, 70.0)
    assert any(i.code == "EC_HIGH" for i in hits)

def test_dose_cap():
    hits = check_interlocks(22.0, 65.0, 1.8, 6.0, 70.0, dose_ml=80.0)
    assert any(i.code == "DOSE_LIMIT" for i in hits)

def test_warning_only_does_not_require_safe_state():
    hits = check_interlocks(22.0, 97.0, 1.8, 6.0, 70.0)
    assert hits and requires_safe_state(hits) is False

def test_safe_state_is_actually_safe():
    assert SAFE_STATE.lights_on is False
    assert SAFE_STATE.pumps_on is False
    assert SAFE_STATE.dosing_enabled is False
    assert SAFE_STATE.vents_open is True
