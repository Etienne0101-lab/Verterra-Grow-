#!/usr/bin/env python3
"""Dump the DB plant catalog to web/plants.json (compact, offline search).

Usage:  python scripts/export_catalog.py [--db data/verterra.db] [--out web/plants.json]
Reads from the SQLite DB if it exists, otherwise from the seed catalog file.
Output is compact JSON (no indentation) to keep the Pages site small.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from verterra.store import Store, default_db_path, load_catalog  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Export the plant catalog to web/plants.json.")
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    db_path = Path(args.db) if args.db else default_db_path()
    out = Path(args.out) if args.out else ROOT / "web" / "plants.json"
    if db_path.exists():
        store = Store(db_path)
        plants = store.list_plants(limit=10000)
        source = f"DB {db_path}"
    else:
        plants = load_catalog()
        source = "seed catalog"
    plants = sorted(plants, key=lambda p: p["common_name"])
    out.write_text(json.dumps({"version": "1.1.0", "count": len(plants),
                               "plants": plants}, separators=(",", ":")) + "\n")
    print(f"exported {len(plants)} plants from {source} -> {out} "
          f"({out.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
