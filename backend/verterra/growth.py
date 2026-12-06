"""Crop growth-stage state machine and yield forecast.

Stages are driven by days since sowing/transplant and the recipe's stage
boundaries. The yield forecast is a transparent, labelled MODEL: expected
fresh weight scales with realised DLI vs target DLI and with a temperature
suitability factor. It is a design-target estimator, not a measured result.
"""
from dataclasses import dataclass, field

STAGES = ("seed", "germination", "seedling", "vegetative", "flowering", "harvest_ready")

@dataclass
class CropStage:
    name: str
    day_start: int
    day_end: int

def stage_for_day(day: int, stage_days: dict) -> str:
    """Return the growth stage for a given day-since-sowing.

    stage_days maps stage name -> (start_day, end_day) inclusive.
    Days before germination start are 'seed'; past the last stage is 'harvest_ready'.
    """
    if day < 0:
        raise ValueError("day must be >= 0")
    for name in STAGES:
        if name in stage_days:
            start, end = stage_days[name]
            if start <= day <= end:
                return name
    if day < min(s for s, _ in stage_days.values()):
        return "seed"
    return "harvest_ready"

def temperature_suitability(temp_c: float, t_opt: float, t_min: float, t_max: float) -> float:
    """0..1 suitability: 1 at optimum, linear falloff to 0 at min/max, 0 outside."""
    if temp_c <= t_min or temp_c >= t_max:
        return 0.0
    if temp_c <= t_opt:
        return (temp_c - t_min) / (t_opt - t_min) if t_opt > t_min else 1.0
    return (t_max - temp_c) / (t_max - t_opt) if t_max > t_opt else 1.0

def forecast_yield_g_per_plant(target_fresh_weight_g: float,
                               realised_dli: float, target_dli: float,
                               mean_temp_c: float, t_opt: float,
                               t_min: float, t_max: float) -> float:
    """Forecast fresh weight (g/plant) — MODEL ESTIMATE, not a measured yield.

    Scales the recipe's nominal weight by DLI attainment (capped at 1.1 for
    modest over-lighting benefit) and temperature suitability.
    """
    if target_dli <= 0:
        raise ValueError("target_dli must be > 0")
    dli_factor = min(1.1, realised_dli / target_dli)
    temp_factor = temperature_suitability(mean_temp_c, t_opt, t_min, t_max)
    return target_fresh_weight_g * dli_factor * temp_factor

@dataclass
class Batch:
    """A tracked crop batch — the unit of traceability (see SAFETY.md)."""
    batch_id: str
    crop: str
    zone_id: str
    day: int = 0
    stage: str = "seed"
    events: list = field(default_factory=list)

    def advance(self, days: int, stage_days: dict) -> None:
        self.day += days
        self.stage = stage_for_day(self.day, stage_days)
        self.events.append(f"day {self.day}: stage {self.stage}")
