"""Verterra 7-day simulated grow — CLI demo.

Runs the digital twin for 7 simulated days (1 tick = 1 simulated hour),
prints a daily summary table. Everything here is SIMULATED.
Usage: python simulator.py [--zone zone-1] [--recipe butterhead-lettuce]
"""
import argparse
from verterra.twin import DigitalTwin, TwinConfig
from verterra.lighting import build_schedule
from verterra.growth import stage_for_day, forecast_yield_g_per_plant
from verterra.nutrients import water_balance
import json
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zone", default="zone-1")
    ap.add_argument("--recipe", default="butterhead-lettuce")
    args = ap.parse_args()
    recipe = json.loads((Path(__file__).parent / "recipes" / f"{args.recipe}.json").read_text())
    sched = build_schedule(recipe["dli_mol_m2_day"], recipe["photoperiod_h"])
    twin = DigitalTwin(args.zone, TwinConfig(setpoint_temp_c=recipe["temp_day_c"],
                                             target_ec=recipe["ec_ds_m"]))
    print(f"Verterra simulated grow — {recipe['crop']} in {args.zone} (SIMULATION, not measured)")
    print(f"Target DLI {recipe['dli_mol_m2_day']} mol/m2/d, photoperiod {recipe['photoperiod_h']} h, "
          f"required PPFD {sched.required_ppfd:.0f} umol/m2/s")
    print(f"{'Day':>3} {'Temp C':>7} {'RH %':>5} {'VPD':>5} {'EC':>5} {'pH':>5} {'CO2':>5}  Stage")
    total_water = 0.0
    for day in range(1, 8):
        for hour in range(24):
            twin.state.lights_on = sched.on_hour <= (hour % 24) < sched.off_hour
            twin.step(3600.0)
        s = twin.state
        wb = water_balance(irrigation_l=12.0, uptake_fraction=0.6, drain_fraction=0.25,
                           recovery_fraction=0.8)
        total_water += wb.net_fresh_water_l
        stage = stage_for_day(day, recipe["stage_days"])
        print(f"{day:>3} {s.temp_c:>7.1f} {s.rh_pct:>5.0f} {s.vpd_kpa:>5.2f} {s.ec:>5.2f} "
              f"{s.ph:>5.2f} {s.co2_ppm:>5.0f}  {stage}")
    forecast = forecast_yield_g_per_plant(recipe["fresh_weight_g_per_plant"],
                                          recipe["dli_mol_m2_day"], recipe["dli_mol_m2_day"],
                                          recipe["temp_day_c"], recipe["temp_day_c"],
                                          recipe["temp_day_c"] - 8, recipe["temp_day_c"] + 8)
    print(f"\n7-day fresh-water draw (modelled, 80% recovery): {total_water:.1f} L")
    print(f"Forecast yield at harvest (MODEL ESTIMATE): {forecast:.0f} g/plant "
          f"at day {recipe['days_to_harvest']}")

if __name__ == "__main__":
    main()
