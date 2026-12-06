"""Safety interlocks and failsafe safe-state.

Every check is a pure function over readings + limits, returning a list of
triggered interlocks. When ANY interlock is active the zone must be driven
to SAFE STATE: lights off, pumps off, dosing locked out, vents open,
alert raised. This module never touches hardware itself — the gateway and
firmware apply the safe state; this module decides it.
"""
from dataclasses import dataclass, field

@dataclass
class Limits:
    max_temp_c: float = 35.0
    min_temp_c: float = 5.0
    max_humidity_pct: float = 95.0
    max_ec: float = 4.0          # dS/m — above this, dosing is locked out
    min_ph: float = 5.0
    max_ph: float = 7.5
    max_water_level_pct: float = 95.0   # flood threshold
    max_single_dose_ml: float = 50.0

@dataclass
class Interlock:
    code: str
    severity: str  # "critical" | "warning"
    message: str

@dataclass
class SafeState:
    lights_on: bool = False
    pumps_on: bool = False
    dosing_enabled: bool = False
    vents_open: bool = True
    co2_enabled: bool = False

SAFE_STATE = SafeState()

def check_interlocks(temp_c: float, rh_pct: float, ec: float, ph: float,
                     water_level_pct: float, dose_ml: float = 0.0,
                     limits: Limits = Limits()) -> list:
    """Evaluate all interlocks. Returns triggered Interlocks (empty = all clear)."""
    out = []
    if temp_c > limits.max_temp_c:
        out.append(Interlock("OVER_TEMP", "critical", f"Air temp {temp_c:.1f} C exceeds {limits.max_temp_c} C"))
    if temp_c < limits.min_temp_c:
        out.append(Interlock("UNDER_TEMP", "warning", f"Air temp {temp_c:.1f} C below {limits.min_temp_c} C"))
    if rh_pct > limits.max_humidity_pct:
        out.append(Interlock("HIGH_HUMIDITY", "warning", f"RH {rh_pct:.0f}% exceeds {limits.max_humidity_pct}%"))
    if ec > limits.max_ec:
        out.append(Interlock("EC_HIGH", "critical", f"EC {ec:.2f} dS/m exceeds {limits.max_ec} — dosing locked out"))
    if ph < limits.min_ph or ph > limits.max_ph:
        out.append(Interlock("PH_OUT_OF_RANGE", "warning", f"pH {ph:.2f} outside {limits.min_ph}-{limits.max_ph}"))
    if water_level_pct > limits.max_water_level_pct:
        out.append(Interlock("FLOOD_RISK", "critical", f"Water level {water_level_pct:.0f}% — flood risk, pumps off"))
    if dose_ml > limits.max_single_dose_ml:
        out.append(Interlock("DOSE_LIMIT", "critical", f"Dose {dose_ml:.0f} mL exceeds single-dose cap {limits.max_single_dose_ml} mL"))
    return out

def requires_safe_state(interlocks: list) -> bool:
    return any(i.severity == "critical" for i in interlocks)
