#!/usr/bin/env python3
"""Initialise + seed the Verterra SQLite database (idempotent).

Creates data/verterra.db (or $VERTERRA_DB) and seeds the 151-species
catalog on first run. Re-running is safe: existing slugs are left alone.
Run from backend/:  python seed_db.py [--db PATH]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from verterra.store import Store, default_db_path, load_catalog  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed the Verterra plant database.")
    ap.add_argument("--db", default=None, help="DB path (default: data/verterra.db)")
    args = ap.parse_args()
    path = Path(args.db) if args.db else default_db_path()
    store = Store(path)
    before = store.plant_count()
    n = store.seed_plants(load_catalog())
    print(f"{path}: {before} plants before, +{n} seeded, {store.plant_count()} total")
    print("counts:", store.counts())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
