"""Growing optimisation for Verterra (v1.1.0).

REAL, transparent, labelled estimates — nothing here is a measured result.

(a) Per-crop gap analysis: measured zone conditions vs the crop's stored
ranges. Each out-of-range parameter yields one recommendation (what to
change, by how much, expected effect, priority high/medium/low).

(b) Zone compatibility: for a set of crops, the compromise shared setpoint
is the midpoint of the *overlap* of each range (or, where ranges do not
overlap, the midpoint of the union, flagged as a conflict). Score 0-100 is
the mean per-parameter overlap fraction across the crops.

(c) Rotation/succession: crops from a different family than the previous
crop rank first; same-family repeats are flagged (disease/soil-borne risk).

(d) Yield/water estimator: reuses growth.py's transparent DLI x temperature
model (forecast_yield_g_per_plant) over the crop's expected-yield range
midpoint; water is a per-plant daily estimate from the crop's water_use
band. Both are labelled ESTIMATE.
"""
from __future__ import annotations

from .climate import vapour_pressure_deficit_kpa
from .growth import forecast_yield_g_per_plant, temperature_suitability

# Mid-range daily water use per plant (L/day) by water_use band — rough
# planning figures for drip/NFT top-up sizing, NOT measured consumption.
WATER_L_PER_DAY = {"low": 0.3, "medium": 0.8, "high": 1.8}

# Parameters compared in gap analysis and zone compatibility, with units
# and a short "what to do" verb for the recommendation text.
PARAMS = ("temp_day_c", "temp_night_c", "rh_pct", "ec_ds_m", "ph",
          "dli_mol_m2_day", "photoperiod_h", "vpd_kpa_target")
PARAM_LABEL = {
    "temp_day_c": ("day temperature", "°C"), "temp_night_c": ("night temperature", "°C"),
    "rh_pct": ("relative humidity", "%"), "ec_ds_m": ("EC", "dS/m"),
    "ph": ("pH", ""), "dli_mol_m2_day": ("DLI", "mol/m²/day"),
    "photoperiod_h": ("photoperiod", "h"), "vpd_kpa_target": ("VPD", "kPa"),
}


def _mid(rng) -> float:
    return (rng[0] + rng[1]) / 2.0


def _range_of(plant: dict, key: str) -> list:
    v = plant[key]
    return v if isinstance(v, list) else [v, v]


def _gap(value: float, lo: float, hi: float) -> float:
    """0 if inside [lo, hi], else distance to the nearest bound."""
    if value < lo:
        return lo - value
    if value > hi:
        return value - hi
    return 0.0


def gap_analysis(plant: dict, measured: dict) -> dict:
    """Compare measured zone conditions to one crop's ranges.

    `measured` may include temp_day_c, temp_night_c, rh_pct, ec_ds_m, ph,
    dli_mol_m2_day, photoperiod_h; VPD is computed from temp_day_c + rh_pct
    when both are present. Returns {crop, in_range, out_of_range,
    recommendations:[{parameter, measured, target_range, action, change,
    expected_effect, priority}]} sorted high priority first.
    """
    recs, in_range, out = [], [], []
    m = dict(measured)
    if "vpd_kpa" not in m and m.get("temp_day_c") is not None and m.get("rh_pct") is not None:
        try:
            m["vpd_kpa"] = vapour_pressure_deficit_kpa(m["temp_day_c"], m["rh_pct"])
        except ValueError:
            pass
    for key in PARAMS:
        mkey = "vpd_kpa" if key == "vpd_kpa_target" else key
        if m.get(mkey) is None:
            continue
        lo, hi = _range_of(plant, key) if key != "vpd_kpa_target" else [plant["vpd_kpa_target"] * 0.8,
                                                                        plant["vpd_kpa_target"] * 1.2]
        val = float(m[mkey])
        label, unit = PARAM_LABEL[key]
        gap = _gap(val, lo, hi)
        if gap == 0:
            in_range.append(key)
            continue
        out.append(key)
        span = max(hi - lo, 0.2)
        rel = gap / span
        priority = "high" if rel > 0.5 else ("medium" if rel > 0.2 else "low")
        target = lo if val < lo else hi
        direction = "raise" if val < lo else "lower"
        recs.append({
            "parameter": key, "measured": round(val, 2),
            "target_range": [round(lo, 2), round(hi, 2)],
            "action": f"{direction} {label} to {target:g}{unit}",
            "change": round(target - val, 2),
            "expected_effect": (
                f"Brings {label} into the {plant['common_name']} target band "
                f"({lo:g}-{hi:g}{unit}); out-of-band {label} reduces growth rate "
                "and raises stress/disease risk."),
            "priority": priority,
        })
    order = {"high": 0, "medium": 1, "low": 2}
    recs.sort(key=lambda r: order[r["priority"]])
    return {"crop": plant["slug"], "common_name": plant["common_name"],
            "in_range": in_range, "out_of_range": out,
            "recommendations": recs,
            "summary": (f"{len(out)} of {len(in_range) + len(out)} checked parameters "
                        f"out of range for {plant['common_name']}.")}


def zone_compatibility(plants: list[dict]) -> dict:
    """Compromise shared setpoint for growing several crops in one zone.

    For each parameter, overlap = intersection of all crops' ranges.
    Score per parameter = overlap width / union width (1.0 if all ranges
    identical, 0 if disjoint). Overall score = 100 x mean over parameters.
    Where ranges do not overlap, the compromise is the union midpoint and
    the parameter is listed as a conflict with the per-crop ranges.
    """
    if not plants:
        return {"crops": [], "compatibility_score": 0, "setpoints": {},
                "conflicts": [], "note": "No crops supplied."}
    setpoints, conflicts, scores = {}, [], []
    for key in PARAMS:
        ranges = [_range_of(p, key) if key != "vpd_kpa_target"
                  else [p["vpd_kpa_target"] * 0.8, p["vpd_kpa_target"] * 1.2]
                  for p in plants]
        lo, hi = max(r[0] for r in ranges), min(r[1] for r in ranges)
        ulo, uhi = min(r[0] for r in ranges), max(r[1] for r in ranges)
        union = max(uhi - ulo, 1e-9)
        if lo <= hi:  # overlap exists
            overlap = hi - lo
            scores.append(overlap / union)
            setpoints[key] = round((lo + hi) / 2, 2)
        else:
            scores.append(0.0)
            setpoints[key] = round((ulo + uhi) / 2, 2)
            label, unit = PARAM_LABEL[key]
            conflicts.append({
                "parameter": key,
                "message": f"{label} ranges do not overlap: " +
                           ", ".join(f"{p['common_name']} {r[0]:g}-{r[1]:g}{unit}"
                                     for p, r in zip(plants, ranges)),
                "per_crop_ranges": {p["slug"]: [r[0], r[1]] for p, r in zip(plants, ranges)},
                "compromise": setpoints[key],
            })
    score = round(100 * sum(scores) / len(scores), 1) if scores else 0
    return {"crops": [p["slug"] for p in plants],
            "compatibility_score": score,
            "setpoints": setpoints, "conflicts": conflicts,
            "verdict": ("compatible" if score >= 70 else
                        "workable with compromises" if score >= 40 else
                        "poor match — consider separate zones")}


def rotation_suggestions(plants: list[dict], previous_family: str | None,
                         limit: int = 10) -> dict:
    """Suggest next crops after `previous_family` in a zone.

    Different-family crops rank first (sorted by confidence then name);
    same-family crops are listed separately and flagged — repeating a
    family risks soil-borne disease and nutrient depletion.
    """
    prev = (previous_family or "").strip().lower()
    good, flagged = [], []
    for p in plants:
        entry = {"slug": p["slug"], "common_name": p["common_name"],
                 "family": p["family"], "category": p["category"],
                 "confidence": p["confidence"]}
        if prev and p["family"].lower() == prev:
            entry["flag"] = (f"Same family as previous crop ({p['family']}) — "
                             "avoid repeating in this zone; rotate to a different family.")
            flagged.append(entry)
        else:
            good.append(entry)
    conf_rank = {"high": 0, "medium": 1, "low": 2}
    good.sort(key=lambda e: (conf_rank[e["confidence"]], e["common_name"]))
    flagged.sort(key=lambda e: e["common_name"])
    return {"previous_family": previous_family,
            "suggested": good[:limit], "flagged_same_family": flagged,
            "rule": "Rotate to a different family first; same-family repeats "
                    "are flagged, not recommended."}


def estimate_yield_water(plant: dict, dli: float, mean_temp_c: float,
                         plants_count: int = 1) -> dict:
    """Transparent yield/water ESTIMATE for a crop under given DLI/temp.

    Yield = midpoint of the crop's expected-yield range, scaled by DLI
    attainment (capped 1.1) and temperature suitability vs the crop's day
    range (growth.forecast_yield_g_per_plant). Water = water_use band
    L/plant/day x plant count. Labelled estimate throughout.
    """
    yld = plant.get("expected_yield_g_per_plant")
    target_dli = _mid(plant["dli_mol_m2_day"])
    t_opt = _mid(plant["temp_day_c"])
    t_min, t_max = plant["temp_day_c"][0] - 4, plant["temp_day_c"][1] + 6
    if yld:
        base = _mid(yld)
        per_plant = forecast_yield_g_per_plant(base, dli, target_dli,
                                               mean_temp_c, t_opt, t_min, t_max)
    else:
        per_plant = None
    water = WATER_L_PER_DAY[plant.get("water_use", "medium")] * plants_count
    return {"crop": plant["slug"], "common_name": plant["common_name"],
            "estimate_type": "MODEL ESTIMATE — not a measured yield",
            "dli_mol_m2_day": dli, "mean_temp_c": mean_temp_c,
            "target_dli_mol_m2_day": round(target_dli, 1),
            "temperature_suitability": round(
                temperature_suitability(mean_temp_c, t_opt, t_min, t_max), 2),
            "estimated_yield_g_per_plant": (round(per_plant, 1) if per_plant is not None
                                            else None),
            "estimated_total_yield_g": (round(per_plant * plants_count, 1)
                                        if per_plant is not None else None),
            "plants": plants_count,
            "estimated_water_l_per_day": round(water, 1),
            "water_use_band": plant.get("water_use"),
            "formula": ("yield = midpoint(expected_yield_range) x min(1.1, DLI/target_DLI) "
                        "x temperature_suitability; water = band L/plant/day x plants")}
