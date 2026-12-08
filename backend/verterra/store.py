"""SQLite persistence for Verterra (v1.1.0).

REAL: stdlib ``sqlite3`` only — no new dependency. Schema is created on
first open and migrations are additive (``PRAGMA user_version`` + ALTER
steps), so an older ``data/verterra.db`` keeps working after an upgrade.

Tables: plants (+ plant_traits, 1:1), zones, batches, readings, tasks,
audit_log. Plants are stored as one JSON document per row (the catalog
schema evolves faster than a fully normalised model) plus indexed columns
for the filters the API needs (slug, category, family, system suitability).

The DB file defaults to ``<repo>/data/verterra.db`` (gitignored, created and
seeded on first run, never committed). If the DB cannot be opened, the
caller keeps the v1.0.0 in-memory behaviour and logs the failure — the
store never raises at import time.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

log = logging.getLogger("verterra.store")

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS plants (
    slug TEXT PRIMARY KEY,
    common_name TEXT NOT NULL,
    scientific_name TEXT NOT NULL,
    family TEXT NOT NULL,
    category TEXT NOT NULL,
    nft TEXT NOT NULL, dwc TEXT NOT NULL, aeroponic TEXT NOT NULL,
    substrate TEXT NOT NULL, soil_field TEXT NOT NULL,
    confidence TEXT NOT NULL,
    has_recipe INTEGER NOT NULL DEFAULT 0,
    doc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_plants_category ON plants(category);
CREATE INDEX IF NOT EXISTS idx_plants_family ON plants(family);
CREATE TABLE IF NOT EXISTS plant_traits (
    slug TEXT PRIMARY KEY REFERENCES plants(slug) ON DELETE CASCADE,
    leaf_shape TEXT, leaf_arrangement TEXT, flower_colour TEXT,
    height_min_cm REAL, height_max_cm REAL, season TEXT
);
CREATE TABLE IF NOT EXISTS zones (
    zone_id TEXT PRIMARY KEY,
    setpoint_temp_c REAL NOT NULL DEFAULT 22.0,
    target_ec REAL NOT NULL DEFAULT 1.8,
    state_json TEXT NOT NULL DEFAULT '{}',
    updated_ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS batches (
    batch_id TEXT PRIMARY KEY,
    crop TEXT NOT NULL, zone_id TEXT NOT NULL,
    day INTEGER NOT NULL DEFAULT 0, stage TEXT NOT NULL DEFAULT 'seed',
    events_json TEXT NOT NULL DEFAULT '[]',
    created_ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id TEXT NOT NULL, ts TEXT NOT NULL,
    temp_c REAL, rh_pct REAL, co2_ppm REAL, ec REAL, ph REAL,
    water_level_pct REAL, vpd_kpa REAL
);
CREATE INDEX IF NOT EXISTS idx_readings_zone_ts ON readings(zone_id, ts);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, zone_id TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'queued',
    created_ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT ''
);
"""

CATALOG_PATH = Path(__file__).parent / "plants_catalog.json"


def default_db_path() -> Path:
    """Default DB location.

    Repo layout: ``<repo>/data/verterra.db`` (two levels above this file,
    next to ``web/``). Docker layout: the backend is copied to ``/app``,
    so the DB is ``/app/data/verterra.db`` (the ``data`` volume in
    deployment/docker-compose.yml). ``VERTERRA_DB`` overrides both.
    """
    backend_dir = Path(__file__).resolve().parent.parent
    repo_root = backend_dir.parent
    if (repo_root / "web").exists():
        return repo_root / "data" / "verterra.db"
    return backend_dir / "data" / "verterra.db"


class Store:
    """A SQLite-backed Verterra store. Open with :func:`open_store`."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        # check_same_thread=False: FastAPI serves requests on worker threads
        # sharing this one connection; all store calls are short and the
        # GIL serialises them. A single-host SQLite store needs no pool.
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    # -- migrations -----------------------------------------------------
    def _migrate(self) -> None:
        v = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if v < 1:
            self.conn.execute("PRAGMA user_version = 1")

    # -- plants ---------------------------------------------------------
    def seed_plants(self, catalog: list[dict]) -> int:
        """Insert catalog entries; existing slugs are left untouched.
        Returns the number of newly inserted rows."""
        inserted = 0
        for p in catalog:
            sys_ = p["systems"]
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO plants "
                "(slug, common_name, scientific_name, family, category, "
                " nft, dwc, aeroponic, substrate, soil_field, confidence, "
                " has_recipe, doc) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (p["slug"], p["common_name"], p["scientific_name"], p["family"],
                 p["category"], sys_["nft"], sys_["dwc"], sys_["aeroponic"],
                 sys_["substrate"], sys_["soil-field"], p["confidence"],
                 1 if p.get("has_recipe") else 0, json.dumps(p)))
            if cur.rowcount:
                inserted += 1
                t = p.get("traits", {})
                h = t.get("height_cm") or [None, None]
                self.conn.execute(
                    "INSERT OR REPLACE INTO plant_traits "
                    "(slug, leaf_shape, leaf_arrangement, flower_colour, "
                    " height_min_cm, height_max_cm, season) VALUES (?,?,?,?,?,?,?)",
                    (p["slug"], t.get("leaf_shape"), t.get("leaf_arrangement"),
                     t.get("flower_colour"), h[0], h[1],
                     ",".join(t.get("season", []))))
        self.conn.commit()
        return inserted

    def upsert_plant(self, plant: dict) -> None:
        """Insert or replace one plant (used by the import endpoint)."""
        sys_ = plant["systems"]
        self.conn.execute(
            "INSERT INTO plants (slug, common_name, scientific_name, family, "
            " category, nft, dwc, aeroponic, substrate, soil_field, confidence, "
            " has_recipe, doc) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(slug) DO UPDATE SET common_name=excluded.common_name,"
            " scientific_name=excluded.scientific_name, family=excluded.family,"
            " category=excluded.category, nft=excluded.nft, dwc=excluded.dwc,"
            " aeroponic=excluded.aeroponic, substrate=excluded.substrate,"
            " soil_field=excluded.soil_field, confidence=excluded.confidence,"
            " has_recipe=excluded.has_recipe, doc=excluded.doc",
            (plant["slug"], plant["common_name"], plant["scientific_name"],
             plant["family"], plant["category"], sys_["nft"], sys_["dwc"],
             sys_["aeroponic"], sys_["substrate"], sys_["soil-field"],
             plant["confidence"], 1 if plant.get("has_recipe") else 0,
             json.dumps(plant)))
        t = plant.get("traits", {})
        h = t.get("height_cm") or [None, None]
        self.conn.execute(
            "INSERT OR REPLACE INTO plant_traits (slug, leaf_shape, "
            " leaf_arrangement, flower_colour, height_min_cm, height_max_cm, "
            " season) VALUES (?,?,?,?,?,?,?)",
            (plant["slug"], t.get("leaf_shape"), t.get("leaf_arrangement"),
             t.get("flower_colour"), h[0], h[1], ",".join(t.get("season", []))))
        self.conn.commit()

    def get_plant(self, slug: str) -> dict | None:
        row = self.conn.execute("SELECT doc FROM plants WHERE slug=?", (slug,)).fetchone()
        return json.loads(row["doc"]) if row else None

    def plant_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM plants").fetchone()[0]

    def list_plants(self, category: str | None = None, family: str | None = None,
                    system: str | None = None, search: str | None = None,
                    limit: int = 100, offset: int = 0) -> list[dict]:
        """Filtered, paginated plant list. `system` matches suitability
        excellent/good/fair for that system; `search` is a substring match
        over common/scientific name and family."""
        where, args = [], []
        if category:
            where.append("category=?"); args.append(category)
        if family:
            where.append("family=?"); args.append(family)
        if system:
            col = {"nft": "nft", "dwc": "dwc", "aeroponic": "aeroponic",
                   "substrate": "substrate", "soil-field": "soil_field"}.get(system)
            if col is None:
                raise ValueError(f"unknown system: {system}")
            where.append(f"{col} IN ('excellent','good','fair')")
        if search:
            where.append("(common_name LIKE ? OR scientific_name LIKE ? OR family LIKE ?)")
            args += [f"%{search}%"] * 3
        sql = "SELECT doc FROM plants"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY common_name LIMIT ? OFFSET ?"
        args += [limit, offset]
        return [json.loads(r["doc"]) for r in self.conn.execute(sql, args)]

    # -- zones / batches / tasks / audit --------------------------------
    def save_zone(self, zone_id: str, setpoint_temp_c: float, target_ec: float,
                  state_json: str, ts: str) -> None:
        self.conn.execute(
            "INSERT INTO zones (zone_id, setpoint_temp_c, target_ec, state_json, updated_ts)"
            " VALUES (?,?,?,?,?) ON CONFLICT(zone_id) DO UPDATE SET"
            " setpoint_temp_c=excluded.setpoint_temp_c, target_ec=excluded.target_ec,"
            " state_json=excluded.state_json, updated_ts=excluded.updated_ts",
            (zone_id, setpoint_temp_c, target_ec, state_json, ts))
        self.conn.commit()

    def load_zones(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM zones")]

    def save_batch(self, batch_id: str, crop: str, zone_id: str, day: int,
                   stage: str, events_json: str, ts: str) -> None:
        self.conn.execute(
            "INSERT INTO batches (batch_id, crop, zone_id, day, stage, events_json, created_ts)"
            " VALUES (?,?,?,?,?,?,?) ON CONFLICT(batch_id) DO UPDATE SET"
            " day=excluded.day, stage=excluded.stage, events_json=excluded.events_json",
            (batch_id, crop, zone_id, day, stage, events_json, ts))
        self.conn.commit()

    def load_batches(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM batches")]

    def save_task(self, task: dict) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO tasks (id, kind, zone_id, detail, status, created_ts)"
            " VALUES (?,?,?,?,?,?)",
            (task["id"], task["kind"], task["zone_id"], task.get("detail", ""),
             task.get("status", "queued"), task["created"]))
        self.conn.commit()

    def load_tasks(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM tasks ORDER BY created_ts")]

    def log_audit(self, ts: str, action: str, detail: str) -> None:
        self.conn.execute("INSERT INTO audit_log (ts, action, detail) VALUES (?,?,?)",
                          (ts, action, detail))
        self.conn.commit()

    def load_audit(self, limit: int = 200) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT ts, action, detail FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))]

    def counts(self) -> dict:
        out = {}
        for t in ("plants", "zones", "batches", "tasks", "audit_log", "readings"):
            out[t] = self.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        return out


def load_catalog() -> list[dict]:
    data = json.loads(CATALOG_PATH.read_text())
    return data["plants"]


def open_store(path: Path | str | None = None) -> Store | None:
    """Open (creating + seeding if empty) the store. Returns None — with a
    clear log line — if the DB cannot be opened, so the caller can fall back
    to the v1.0.0 in-memory behaviour."""
    import os
    p = Path(path or os.environ.get("VERTERRA_DB") or default_db_path())
    try:
        store = Store(p)
        if store.plant_count() == 0:
            n = store.seed_plants(load_catalog())
            log.info("seeded %d plants into %s", n, p)
        return store
    except Exception:  # noqa: BLE001 — fallback is the documented behaviour
        log.exception("SQLite store unavailable at %s; using in-memory fallback", p)
        return None
