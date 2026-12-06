"""Nutrient-solution dosing and water mass balance.

Dosing math is a simple linear stock-dilution model: a stock solution of
known EC contribution is metered into a tank of known volume. Constants are
configuration values for the stock in use — they must be calibrated per
stock batch on real hardware; defaults here are clearly labelled targets.
"""
from dataclasses import dataclass

# Default stock calibration (CONFIG — verify per stock batch on hardware).
STOCK_EC_PER_ML_PER_L = 0.05   # dS/m added per mL stock per litre of tank water
STOCK_PH_DOWN_PER_ML_PER_L = 0.02  # pH units lowered per mL pH-down per litre
MAX_SINGLE_DOSE_ML = 50.0      # safety cap per dosing event (see safety.py)

def ec_dose_ml(current_ec: float, target_ec: float, tank_volume_l: float,
               stock_ec_per_ml_per_l: float = STOCK_EC_PER_ML_PER_L) -> float:
    """mL of stock to add to raise EC from current to target. 0 if already at/above."""
    if tank_volume_l <= 0:
        raise ValueError("tank_volume_l must be > 0")
    deficit = target_ec - current_ec
    if deficit <= 0:
        return 0.0
    return deficit / stock_ec_per_ml_per_l * tank_volume_l

def ph_dose_ml(current_ph: float, target_ph: float, tank_volume_l: float,
               per_ml_per_l: float = STOCK_PH_DOWN_PER_ML_PER_L) -> float:
    """mL of pH-down to add to lower pH toward target. 0 if already at/below."""
    if tank_volume_l <= 0:
        raise ValueError("tank_volume_l must be > 0")
    excess = current_ph - target_ph
    if excess <= 0:
        return 0.0
    return excess / per_ml_per_l * tank_volume_l

@dataclass
class WaterBalance:
    """Closed-loop water mass balance for one zone over one period.

    All volumes in litres. Recapture = condensate + drain return actually
    recovered; the recovery fraction is a measured/estimated parameter.
    """
    irrigation_l: float
    transpiration_l: float
    evaporation_l: float
    drain_l: float
    recaptured_l: float
    fresh_top_up_l: float

    @property
    def consumed_l(self) -> float:
        return self.transpiration_l + self.evaporation_l

    @property
    def recovery_fraction(self) -> float:
        returned = self.drain_l + self.transpiration_l * 0.0  # transpiration leaves as vapour
        total_out = self.drain_l + self.consumed_l
        return self.recaptured_l / total_out if total_out > 0 else 0.0

    @property
    def net_fresh_water_l(self) -> float:
        """Fresh water actually drawn after recapture (the number that matters)."""
        return max(0.0, self.fresh_top_up_l)

def water_balance(irrigation_l: float, uptake_fraction: float,
                  drain_fraction: float, recovery_fraction: float) -> WaterBalance:
    """Build a WaterBalance from fractions of irrigation volume.

    uptake_fraction: share taken up by plants (then transpired).
    drain_fraction: share leaving as drain/runoff.
    recovery_fraction: share of (drain + condensate) actually recaptured.
    Remainder is evaporation loss. Fractions must sum to <= 1.
    """
    if not 0 <= uptake_fraction <= 1 or not 0 <= drain_fraction <= 1:
        raise ValueError("fractions must be in 0..1")
    if uptake_fraction + drain_fraction > 1:
        raise ValueError("uptake + drain fractions must be <= 1")
    transpired = irrigation_l * uptake_fraction
    drain = irrigation_l * drain_fraction
    evaporated = irrigation_l * (1 - uptake_fraction - drain_fraction)
    recaptured = (drain + evaporated * 0.5) * recovery_fraction  # half of evap recoverable as condensate
    top_up = max(0.0, irrigation_l - recaptured)
    return WaterBalance(irrigation_l, transpired, evaporated, drain, recaptured, top_up)
