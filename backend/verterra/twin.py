"""Per-zone digital twin: simulated sensor stream + simple physics.

The twin steps a zone forward one tick (default 60 s simulated). Temperature
relaxes toward a setpoint with heater/cooler authority, humidity follows
transpiration + ventilation, EC drifts down as plants uptake nutrients, pH
drifts slowly. This is a SIMULATION for development, demo and control-loop
tuning — it is not a measurement and must never be presented as one.
"""
from dataclasses import dataclass, field
from .climate import vapour_pressure_deficit_kpa

@dataclass
class ZoneState:
    zone_id: str
    temp_c: float = 22.0
    rh_pct: float = 65.0
    co2_ppm: float = 800.0
    ec: float = 1.8
    ph: float = 6.0
    water_level_pct: float = 70.0
    ppfd: float = 0.0
    lights_on: bool = False
    heater_on: bool = False
    fan_percent: float = 30.0
    tick: int = 0

    @property
    def vpd_kpa(self) -> float:
        return vapour_pressure_deficit_kpa(self.temp_c, self.rh_pct)

@dataclass
class TwinConfig:
    setpoint_temp_c: float = 22.0
    setpoint_rh_pct: float = 65.0
    target_ec: float = 1.8
    target_ph: float = 6.0
    target_co2_ppm: float = 1000.0
    ambient_temp_c: float = 18.0

class DigitalTwin:
    """Steps one zone's simulated physics. Deterministic given the same inputs."""

    def __init__(self, zone_id: str, config: TwinConfig | None = None):
        self.state = ZoneState(zone_id=zone_id)
        self.config = config or TwinConfig()
        self.history: list = []

    def step(self, dt_s: float = 60.0) -> ZoneState:
        s, c = self.state, self.config
        dt_min = dt_s / 60.0
        # Temperature: relax toward setpoint (heater) or ambient (no heat), plus light heat.
        target = c.setpoint_temp_c + (1.5 if s.lights_on else 0.0)
        s.temp_c += (target - s.temp_c) * 0.02 * dt_min
        s.temp_c += (c.ambient_temp_c - s.temp_c) * 0.002 * dt_min
        # Humidity: transpiration pushes up when lights on; fan pulls toward 55%.
        s.rh_pct += (1.2 if s.lights_on else 0.3) * 0.02 * dt_min
        s.rh_pct += (55.0 - s.rh_pct) * (s.fan_percent / 100.0) * 0.05 * dt_min
        s.rh_pct = max(30.0, min(98.0, s.rh_pct))
        # CO2: enrichment toward target when lights on, depletion by photosynthesis.
        if s.lights_on:
            s.co2_ppm += (c.target_co2_ppm - s.co2_ppm) * 0.01 * dt_min
        else:
            s.co2_ppm += (420.0 - s.co2_ppm) * 0.01 * dt_min
        # Nutrients: slow uptake lowers EC; pH drifts up slowly.
        s.ec = max(0.5, s.ec - 0.00003 * dt_min)
        s.ph = min(7.2, s.ph + 0.000015 * dt_min)
        s.water_level_pct = max(10.0, s.water_level_pct - 0.005 * dt_min)
        s.tick += 1
        self.history.append((s.tick, round(s.temp_c, 2), round(s.rh_pct, 1),
                             round(s.ec, 3), round(s.ph, 2), round(s.vpd_kpa, 2)))
        return s
