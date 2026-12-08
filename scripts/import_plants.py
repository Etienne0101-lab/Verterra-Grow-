#!/usr/bin/env python3
"""Import species into the Verterra plant database from JSON or CSV.

Usage:
  python scripts/import_plants.py plants.json [--db data/verterra.db] [--replace]
  python scripts/import_plants.py plants.csv  [--db data/verterra.db]

JSON: a list of plant objects (same schema as backend/verterra/plants_catalog.json),
      or {"plants": [...]}. CSV: one row per species; list fields use "|" separators
      and ranges use "lo-hi" (e.g. dli "12-17"). Every row is validated with the
      Pydantic Plant model; invalid rows are reported and skipped, never inserted.
By default an existing slug is skipped; --replace overwrites it.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from verterra.plants import Plant  # noqa: E402
from verterra.store import Store, default_db_path  # noqa: E402

RANGE_FIELDS = ("dli_mol_m2_day", "photoperiod_h", "temp_day_c", "temp_night_c",
                "rh_pct", "ec_ds_m", "ph", "days_to_germination",
                "days_to_harvest", "spacing_cm", "expected_yield_g_per_plant")
LIST_FIELDS = ("common_pests", "common_diseases", "companions")
SYSTEMS = ("nft", "dwc", "aeroponic", "substrate", "soil-field")


def _parse_range(raw):
    if raw is None or raw == "":
        return None
    if isinstance(raw, list):
        return [float(raw[0]), float(raw[1])]
    lo, hi = str(raw).split("-")
    return [float(lo), float(hi)]


def row_to_plant(row: dict) -> Plant:
    d = dict(row)
    for f in RANGE_FIELDS:
        if f in d:
            d[f] = _parse_range(d[f])
    for f in LIST_FIELDS:
        if isinstance(d.get(f), str):
            d[f] = [x.strip() for x in d[f].split("|") if x.strip()]
    systems = {s: (d.pop(f"system_{s}", None) or d.pop(s, None) or "fair")
               for s in SYSTEMS}
    d["systems"] = systems
    traits = {}
    for k in ("leaf_shape", "leaf_arrangement", "flower_colour"):
        if d.get(f"trait_{k}"):
            traits[k] = d.pop(f"trait_{k}")
    if d.get("trait_height_cm"):
        traits["height_cm"] = _parse_range(d.pop("trait_height_cm"))
    if d.get("trait_season"):
        traits["season"] = [x.strip() for x in str(d.pop("trait_season")).split("|")
                            if x.strip()]
    d["traits"] = traits
    if isinstance(d.get("has_recipe"), str):
        d["has_recipe"] = d["has_recipe"].lower() in ("1", "true", "yes")
    return Plant(**d)


def load_file(path: Path) -> list[dict]:
    if path.suffix == ".json":
        data = json.loads(path.read_text())
        return data["plants"] if isinstance(data, dict) else data
    if path.suffix == ".csv":
        with path.open(newline="") as fh:
            return list(csv.DictReader(fh))
    raise SystemExit(f"unsupported file type: {path.suffix} (use .json or .csv)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Import plants into the Verterra DB.")
    ap.add_argument("file", help="JSON or CSV file of species")
    ap.add_argument("--db", default=None)
    ap.add_argument("--replace", action="store_true",
                    help="overwrite existing slugs instead of skipping them")
    args = ap.parse_args()
    store = Store(Path(args.db) if args.db else default_db_path())
    rows = load_file(Path(args.file))
    inserted, skipped, errors = 0, 0, []
    for i, row in enumerate(rows):
        slug = row.get("slug", f"row-{i}")
        try:
            plant = row_to_plant(row)
        except Exception as exc:  # noqa: BLE001 — report and continue
            errors.append(f"{slug}: {exc}")
            continue
        if store.get_plant(plant.slug) and not args.replace:
            skipped += 1
            continue
        store.upsert_plant(plant.to_doc())
        inserted += 1
    print(f"inserted/updated: {inserted}, skipped (existing slug): {skipped}, "
          f"errors: {len(errors)}, total plants: {store.plant_count()}")
    for e in errors:
        print("  ERROR", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
