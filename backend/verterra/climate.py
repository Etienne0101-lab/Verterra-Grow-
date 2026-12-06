"""Climate physics and control for Verterra.

Formulas are standard horticultural physics (Buck/Magnus saturation vapour
pressure, DLI = PPFD x photoperiod). Pure functions — no hardware access.
All values are computed, not measured, until real sensors are attached.
"""
import math

def saturation_vapour_pressure_kpa(temp_c: float) -> float:
    """Saturation vapour pressure (kPa) via the Magnus formula (Buck 1981)."""
    return 0.6108 * math.exp(17.27 * temp_c / (temp_c + 237.3))

def vapour_pressure_deficit_kpa(temp_c: float, rh_percent: float) -> float:
    """VPD in kPa from air temperature and relative humidity (0-100)."""
    if not 0.0 <= rh_percent <= 100.0:
        raise ValueError("RH must be in 0..100")
    svp = saturation_vapour_pressure_kpa(temp_c)
    return svp * (1.0 - rh_percent / 100.0)

def dli_from_ppfd(ppfd_umol_m2_s: float, photoperiod_h: float) -> float:
    """Daily Light Integral (mol/m^2/day) from PPFD and photoperiod hours."""
    if ppfd_umol_m2_s < 0 or photoperiod_h < 0:
        raise ValueError("PPFD and photoperiod must be >= 0")
    return ppfd_umol_m2_s * photoperiod_h * 3600.0 / 1_000_000.0

def ppfd_for_dli(target_dli: float, photoperiod_h: float) -> float:
    """PPFD (umol/m^2/s) required to hit a target DLI in a given photoperiod."""
    if photoperiod_h <= 0:
        raise ValueError("photoperiod must be > 0")
    if target_dli < 0:
        raise ValueError("target DLI must be >= 0")
    return target_dli * 1_000_000.0 / (photoperiod_h * 3600.0)

def vpd_status(vpd_kpa: float) -> str:
    """Qualitative VPD band used by the dashboard (typical leafy-green bands)."""
    if vpd_kpa < 0.4:
        return "too_low"      # disease / condensation risk
    if vpd_kpa <= 1.2:
        return "optimal"
    if vpd_kpa <= 1.6:
        return "high"
    return "too_high"         # stomatal closure / stress risk

class PIDController:
    """Discrete PID controller with integral clamping (anti-windup).

    Output is clamped to ``output_limits``. Pure computation — the caller
    applies the output to a real or simulated actuator.
    """

    def __init__(self, kp: float, ki: float, kd: float,
                 setpoint: float, output_limits=(0.0, 100.0)):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.setpoint = setpoint
        self.output_limits = output_limits
        self._integral = 0.0
        self._prev_error = None

    def reset(self) -> None:
        self._integral = 0.0
        self._prev_error = None

    def update(self, measurement: float, dt_s: float) -> float:
        if dt_s <= 0:
            raise ValueError("dt_s must be > 0")
        error = self.setpoint - measurement
        self._integral += error * dt_s
        # Anti-windup: clamp integral so output cannot exceed limits via I term.
        lo, hi = self.output_limits
        if self.ki != 0:
            i_lo = (lo - self.kp * error) / self.ki if self.ki else 0.0
            i_hi = (hi - self.kp * error) / self.ki if self.ki else 0.0
            self._integral = max(min(self._integral, max(i_lo, i_hi)),
                                 min(i_lo, i_hi))
        derivative = 0.0 if self._prev_error is None else (error - self._prev_error) / dt_s
        self._prev_error = error
        output = self.kp * error + self.ki * self._integral + self.kd * derivative
        return max(lo, min(hi, output))
