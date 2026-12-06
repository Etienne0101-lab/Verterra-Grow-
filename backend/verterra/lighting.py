"""DLI lighting scheduler.

Given a crop recipe (target DLI + photoperiod), computes the required PPFD
and the on/off window. The scheduler is pure logic; the firmware switches
the actual LED drivers. All times are hours since local midnight.
"""
from dataclasses import dataclass
from .climate import ppfd_for_dli, dli_from_ppfd

@dataclass
class LightSchedule:
    on_hour: float      # lights on (h after midnight)
    off_hour: float     # lights off
    photoperiod_h: float
    required_ppfd: float
    target_dli: float
    dim_level_percent: float  # 0-100, derated if required PPFD exceeds fixture max

def build_schedule(target_dli: float, photoperiod_h: float,
                   on_hour: float = 6.0, fixture_max_ppfd: float = 800.0) -> LightSchedule:
    """Build a light schedule; derates (dims) if the fixture cannot reach the PPFD."""
    if not 0 < photoperiod_h <= 24:
        raise ValueError("photoperiod must be in (0, 24]")
    required = ppfd_for_dli(target_dli, photoperiod_h)
    if required <= fixture_max_ppfd:
        dim = 100.0 * required / fixture_max_ppfd if fixture_max_ppfd else 100.0
        dim = max(1.0, min(100.0, dim))
        return LightSchedule(on_hour, on_hour + photoperiod_h, photoperiod_h,
                             required, target_dli, dim)
    # Fixture cannot deliver: run at 100% and report the achievable DLI shortfall.
    achievable = dli_from_ppfd(fixture_max_ppfd, photoperiod_h)
    return LightSchedule(on_hour, on_hour + photoperiod_h, photoperiod_h,
                         fixture_max_ppfd, achievable, 100.0)

def lights_on_now(schedule: LightSchedule, hour: float) -> bool:
    """True if lights should be on at the given hour (handles midnight wrap)."""
    on, off = schedule.on_hour % 24, schedule.off_hour % 24
    if on <= off:
        return on <= hour < off
    return hour >= on or hour < off
