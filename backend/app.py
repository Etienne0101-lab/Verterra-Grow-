"""Verterra backend — FastAPI application.

Single service for all three variants (Home / Farm / Plant): the variant is
configuration (number of zones, feature flags), not a different codebase.
v1.1.0 adds SQLite persistence (backend/verterra/store.py) and the plant
database (plants / identify / optimise endpoints). Telemetry served here is
from the digital twin unless a real gateway is attached — see /health `mode`.
If the SQLite store cannot be opened, the app logs the failure and falls
back to the v1.0.0 in-memory behaviour (catalog served from the seed file).
"""
import json, logging, os, uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from verterra import __version__
from verterra.climate import vapour_pressure_deficit_kpa, dli_from_ppfd, vpd_status
from verterra.lighting import build_schedule, lights_on_now
from verterra.nutrients import ec_dose_ml, ph_dose_ml, water_balance
from verterra.growth import stage_for_day, forecast_yield_g_per_plant, Batch
from verterra.safety import check_interlocks, requires_safe_state, SAFE_STATE, Limits
from verterra.twin import DigitalTwin, TwinConfig
from verterra.store import open_store, load_catalog, default_db_path
from verterra.identify import search_plants, identify_by_traits
from verterra.optimize import gap_analysis, zone_compatibility, rotation_suggestions, estimate_yield_water
from verterra.plants import Plant as PlantModel

log = logging.getLogger("verterra.app")

RECIPES_DIR = Path(__file__).parent / "recipes"
VARIANT = os.environ.get("VERTERRA_VARIANT", "home").lower()
MODE = os.environ.get("VERTERRA_MODE", "simulation")  # simulation | hardware

app = FastAPI(title="Verterra Automated Gardening Platform",
              version=__version__,
              description="One control engine for Home, Farm and Plant variants.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def load_recipes():
    out = {}
    for p in sorted(RECIPES_DIR.glob("*.json")):
        out[p.stem] = json.loads(p.read_text())
    return out

RECIPES = load_recipes()
ZONES: dict[str, DigitalTwin] = {}
BATCHES: dict[str, Batch] = {}
TASKS: list[dict] = []
ALERTS: list[dict] = []
AUDIT: list[dict] = []

# ---------- v1.1.0 SQLite store + plant catalog ----------
STORE = open_store()  # None on failure -> in-memory fallback (logged in store.py)
_FALLBACK_CATALOG = load_catalog() if STORE is None else None
DB_PATH = str(STORE.path) if STORE else str(default_db_path())


def all_plants() -> list[dict]:
    """Full catalog: from the DB when available, else the seed file."""
    if STORE is not None:
        return STORE.list_plants(limit=10000)
    return list(_FALLBACK_CATALOG or [])


def get_plant(slug: str) -> dict | None:
    if STORE is not None:
        return STORE.get_plant(slug)
    for p in (_FALLBACK_CATALOG or []):
        if p["slug"] == slug:
            return p
    return None


def _mid(rng) -> float:
    return round((rng[0] + rng[1]) / 2, 2)


def recipe_from_plant(p: dict) -> dict:
    """v1.0.0 recipe shape reconstructed from a DB plant row: range
    midpoints reproduce the original recipe single values exactly, and
    stage_days still come from the recipe JSON (the stage machine's source)."""
    r = RECIPES.get(p["slug"], {})
    return {
        "crop": p["common_name"], "latin": p["scientific_name"],
        "type": p["category"], "dli_mol_m2_day": _mid(p["dli_mol_m2_day"]),
        "photoperiod_h": _mid(p["photoperiod_h"]),
        "temp_day_c": _mid(p["temp_day_c"]), "temp_night_c": _mid(p["temp_night_c"]),
        "rh_pct": _mid(p["rh_pct"]), "vpd_kpa_target": p["vpd_kpa_target"],
        "ec_ds_m": _mid(p["ec_ds_m"]), "ph": _mid(p["ph"]),
        "days_to_harvest": int(_mid(p["days_to_harvest"])),
        "fresh_weight_g_per_plant": _mid(p["expected_yield_g_per_plant"])
        if p.get("expected_yield_g_per_plant") else None,
        "stage_days": r.get("stage_days", {}),
        "notes": p.get("notes", ""), "slug": p["slug"],
    }


def _restore_from_store() -> None:
    """Reload zones / batches / tasks / audit saved by a previous run."""
    if STORE is None:
        return
    try:
        for row in STORE.load_zones():
            twin = DigitalTwin(row["zone_id"], TwinConfig(
                setpoint_temp_c=row["setpoint_temp_c"], target_ec=row["target_ec"]))
            try:
                saved = json.loads(row["state_json"])
                for k, v in saved.items():
                    if hasattr(twin.state, k):
                        setattr(twin.state, k, v)
            except (json.JSONDecodeError, TypeError):
                pass
            ZONES[row["zone_id"]] = twin
        for row in STORE.load_batches():
            BATCHES[row["batch_id"]] = Batch(
                batch_id=row["batch_id"], crop=row["crop"], zone_id=row["zone_id"],
                day=row["day"], stage=row["stage"],
                events=json.loads(row["events_json"] or "[]"))
        for row in STORE.load_tasks():
            TASKS.append({"id": row["id"], "kind": row["kind"], "zone_id": row["zone_id"],
                          "detail": row["detail"], "status": row["status"],
                          "created": row["created_ts"]})
        for row in reversed(STORE.load_audit()):
            AUDIT.append({"ts": row["ts"], "action": row["action"], "detail": row["detail"]})
    except Exception:  # noqa: BLE001 — restore failure must not stop boot
        log.exception("failed to restore state from SQLite store; starting empty")


_restore_from_store()


def audit(action: str, detail: str) -> None:
    entry = {"ts": datetime.now(timezone.utc).isoformat(), "action": action, "detail": detail}
    AUDIT.append(entry)
    if STORE is not None:
        try:
            STORE.log_audit(entry["ts"], action, detail)
        except Exception:  # noqa: BLE001 — audit must never break the request
            log.exception("audit write to SQLite failed")


def _persist_zone(twin: DigitalTwin) -> None:
    if STORE is None:
        return
    try:
        STORE.save_zone(twin.state.zone_id, twin.config.setpoint_temp_c,
                        twin.config.target_ec, json.dumps(twin.state.__dict__),
                        datetime.now(timezone.utc).isoformat())
    except Exception:  # noqa: BLE001
        log.exception("zone persist failed")


def _persist_batch(b: Batch) -> None:
    if STORE is None:
        return
    try:
        STORE.save_batch(b.batch_id, b.crop, b.zone_id, b.day, b.stage,
                         json.dumps(b.events),
                         datetime.now(timezone.utc).isoformat())
    except Exception:  # noqa: BLE001
        log.exception("batch persist failed")

def get_zone(zone_id: str) -> DigitalTwin:
    if zone_id not in ZONES:
        ZONES[zone_id] = DigitalTwin(zone_id)
    return ZONES[zone_id]

# ---------- models ----------
class ZoneCreate(BaseModel):
    zone_id: str
    setpoint_temp_c: float = 22.0
    target_ec: float = 1.8

class ActuatorCmd(BaseModel):
    lights_on: bool | None = None
    fan_percent: float | None = Field(default=None, ge=0, le=100)
    heater_on: bool | None = None

class BatchCreate(BaseModel):
    crop: str
    zone_id: str
    batch_id: str | None = None

class TaskCreate(BaseModel):
    kind: str  # seeding | transplant | scout | harvest | maintenance
    zone_id: str
    detail: str = ""

class SimStep(BaseModel):
    zone_id: str = "zone-1"
    ticks: int = Field(default=60, ge=1, le=10000)
    dt_s: float = 60.0

# ---------- endpoints ----------
@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "variant": VARIANT,
            "mode": MODE, "zones": len(ZONES), "batches": len(BATCHES),
            "db": "sqlite" if STORE is not None else "in-memory-fallback",
            "db_path": DB_PATH, "plants": len(all_plants())}

@app.get("/api/v1/recipes")
def list_recipes():
    """Recipes served from the DB plant catalog (seeded from the 12 recipe
    JSONs); falls back to the JSON files if the DB is unavailable."""
    recipes = [recipe_from_plant(p) for p in all_plants() if p.get("has_recipe")]
    if not recipes:
        recipes = list(RECIPES.values())
    return {"count": len(recipes), "recipes": recipes}

@app.get("/api/v1/recipes/{slug}")
def get_recipe(slug: str):
    p = get_plant(slug)
    if p is not None and p.get("has_recipe"):
        return recipe_from_plant(p)
    if slug in RECIPES:
        return RECIPES[slug]
    raise HTTPException(404, f"unknown recipe: {slug}")

# ---------- v1.1.0 plant database ----------
@app.get("/api/v1/plants")
def list_plants(category: str | None = None, family: str | None = None,
                system: str | None = None, search: str | None = None,
                limit: int = Query(100, ge=1, le=500),
                offset: int = Query(0, ge=0)):
    if STORE is not None:
        try:
            plants = STORE.list_plants(category=category, family=family,
                                       system=system, search=search,
                                       limit=limit, offset=offset)
            total = STORE.plant_count()
        except ValueError as e:
            raise HTTPException(400, str(e))
    else:
        plants = [p for p in all_plants()
                  if (not category or p["category"] == category)
                  and (not family or p["family"] == family)
                  and (not search or search.lower() in
                       (p["common_name"] + p["scientific_name"] + p["family"]).lower())]
        if system:
            plants = [p for p in plants if p["systems"].get(system) in
                      ("excellent", "good", "fair")]
        total = len(plants)
        plants = plants[offset:offset + limit]
    return {"count": len(plants), "total": total, "limit": limit, "offset": offset,
            "plants": plants}

@app.get("/api/v1/plants/search")
def search_plants_endpoint(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=50)):
    results = search_plants(all_plants(), q, limit=limit)
    return {"query": q, "count": len(results),
            "results": [{"plant": r["plant"], "score": r["score"]} for r in results]}

@app.get("/api/v1/plants/{slug}")
def get_plant_endpoint(slug: str):
    p = get_plant(slug)
    if p is None:
        raise HTTPException(404, f"unknown plant: {slug}")
    return p

@app.post("/api/v1/plants/import", status_code=201)
def import_plant(body: dict):
    """Accept one plant JSON, validate with Pydantic, insert. Duplicates
    (existing slug) are rejected with 409. Requires the SQLite store."""
    if STORE is None:
        raise HTTPException(503, "plant database unavailable (in-memory fallback)")
    try:
        plant = PlantModel(**body)
    except Exception as e:  # noqa: BLE001 — Pydantic ValidationError
        raise HTTPException(422, f"invalid plant: {e}")
    if STORE.get_plant(plant.slug) is not None:
        raise HTTPException(409, f"plant already exists: {plant.slug} "
                                 "(use scripts/import_plants.py --replace to update)")
    STORE.upsert_plant(plant.to_doc())
    audit("plant.import", plant.slug)
    return {"inserted": plant.slug, "total": STORE.plant_count()}

@app.get("/api/v1/db/stats")
def db_stats():
    counts = STORE.counts() if STORE is not None else {
        "plants": len(all_plants()), "zones": len(ZONES), "batches": len(BATCHES),
        "tasks": len(TASKS), "audit_log": len(AUDIT), "readings": 0}
    return {"db": "sqlite" if STORE is not None else "in-memory-fallback",
            "db_path": DB_PATH, "catalog_version": __version__,
            "counts": counts}

# ---------- v1.1.0 identification & optimisation ----------
class IdentifyRequest(BaseModel):
    leaf_shape: str | None = None
    leaf_arrangement: str | None = None
    growth_habit: str | None = None
    flower_colour: str | None = None
    edible_part: str | None = None
    plant_height_cm: float | None = None
    season: str | None = None

@app.post("/api/v1/identify")
def identify(body: IdentifyRequest):
    """Trait-based identification. Returns ranked candidates with scores
    and matched/mismatched traits. No image identification is offered."""
    traits = {k: v for k, v in body.model_dump().items() if v is not None}
    results = identify_by_traits(all_plants(), traits)
    return {"traits_supplied": traits, "count": len(results),
            "candidates": [{"plant": r["plant"], "score": r["score"],
                            "matched_traits": r["matched_traits"],
                            "mismatched_traits": r["mismatched_traits"]}
                           for r in results],
            "note": "Trait-based suggestion only — confirm with a reference "
                    "before acting on an ID. Image identification is out of scope."}

class CropOptimizeRequest(BaseModel):
    crop: str
    temp_day_c: float | None = None
    temp_night_c: float | None = None
    rh_pct: float | None = None
    ec_ds_m: float | None = None
    ph: float | None = None
    dli_mol_m2_day: float | None = None
    photoperiod_h: float | None = None

@app.post("/api/v1/optimize/crop")
def optimize_crop(body: CropOptimizeRequest):
    p = get_plant(body.crop)
    if p is None:
        raise HTTPException(404, f"unknown crop: {body.crop}")
    return gap_analysis(p, body.model_dump(exclude={"crop"}))

class ZoneOptimizeRequest(BaseModel):
    crops: list[str] = Field(min_length=2)
    previous_family: str | None = None

@app.post("/api/v1/optimize/zone")
def optimize_zone(body: ZoneOptimizeRequest):
    plants, missing = [], []
    for slug in body.crops:
        p = get_plant(slug)
        if p is None:
            missing.append(slug)
        else:
            plants.append(p)
    if missing:
        raise HTTPException(404, f"unknown crops: {missing}")
    compat = zone_compatibility(plants)
    compat["rotation"] = rotation_suggestions(all_plants(), body.previous_family, limit=5)
    return compat

class RotationRequest(BaseModel):
    previous_family: str | None = None
    limit: int = 10

@app.post("/api/v1/optimize/rotation")
def optimize_rotation(body: RotationRequest):
    return rotation_suggestions(all_plants(), body.previous_family, limit=body.limit)

class EstimateRequest(BaseModel):
    crop: str
    dli_mol_m2_day: float
    mean_temp_c: float
    plants: int = Field(default=1, ge=1)

@app.post("/api/v1/optimize/estimate")
def optimize_estimate(body: EstimateRequest):
    p = get_plant(body.crop)
    if p is None:
        raise HTTPException(404, f"unknown crop: {body.crop}")
    return estimate_yield_water(p, body.dli_mol_m2_day, body.mean_temp_c, body.plants)

@app.get("/api/v1/zones")
def list_zones():
    return {"zones": [z.state.__dict__ | {"vpd_kpa": round(z.state.vpd_kpa, 2)}
                      for z in ZONES.values()]}

@app.post("/api/v1/zones", status_code=201)
def create_zone(body: ZoneCreate):
    twin = DigitalTwin(body.zone_id, TwinConfig(setpoint_temp_c=body.setpoint_temp_c,
                                                target_ec=body.target_ec))
    ZONES[body.zone_id] = twin
    _persist_zone(twin)
    audit("zone.create", body.zone_id)
    return {"zone_id": body.zone_id, "state": twin.state.__dict__}

@app.get("/api/v1/zones/{zone_id}")
def get_zone_state(zone_id: str):
    twin = get_zone(zone_id)
    s = twin.state
    return s.__dict__ | {"vpd_kpa": round(s.vpd_kpa, 2), "vpd_status": vpd_status(s.vpd_kpa)}

@app.post("/api/v1/zones/{zone_id}/actuators")
def set_actuators(zone_id: str, cmd: ActuatorCmd):
    twin = get_zone(zone_id)
    s = twin.state
    if cmd.lights_on is not None:
        s.lights_on = cmd.lights_on
    if cmd.fan_percent is not None:
        s.fan_percent = cmd.fan_percent
    if cmd.heater_on is not None:
        s.heater_on = cmd.heater_on
    audit("actuators.set", f"{zone_id}: {cmd.model_dump(exclude_none=True)}")
    return {"zone_id": zone_id, "state": s.__dict__}

@app.get("/api/v1/zones/{zone_id}/safety")
def zone_safety(zone_id: str):
    s = get_zone(zone_id).state
    interlocks = check_interlocks(s.temp_c, s.rh_pct, s.ec, s.ph, s.water_level_pct)
    return {"zone_id": zone_id,
            "interlocks": [i.__dict__ for i in interlocks],
            "safe_state_required": requires_safe_state(interlocks),
            "safe_state": SAFE_STATE.__dict__ if requires_safe_state(interlocks) else None}

@app.post("/api/v1/zones/{zone_id}/dose")
def dose(zone_id: str, target_ec: float, target_ph: float = 6.0):
    """Compute a nutrient/pH dose; capped by the safety single-dose limit."""
    s = get_zone(zone_id).state
    tank_l = 50.0  # v1.0.0 default Home tank; Farm/Plant override via env/config (see docs)
    ec_ml = ec_dose_ml(s.ec, target_ec, tank_l)
    ph_ml = ph_dose_ml(s.ph, target_ph, tank_l)
    blocked = []
    if ec_ml > 50.0:
        blocked.append("EC dose exceeds 50 mL single-dose cap")
    if ph_ml > 50.0:
        blocked.append("pH dose exceeds 50 mL single-dose cap")
    audit("dose.compute", f"{zone_id}: ec {ec_ml:.1f} mL, ph {ph_ml:.1f} mL")
    return {"zone_id": zone_id, "ec_dose_ml": round(ec_ml, 1), "ph_dose_ml": round(ph_ml, 1),
            "blocked": blocked, "applied": not blocked}

@app.get("/api/v1/zones/{zone_id}/lighting")
def lighting(zone_id: str, recipe: str):
    if recipe not in RECIPES:
        raise HTTPException(404, f"unknown recipe: {recipe}")
    r = RECIPES[recipe]
    sched = build_schedule(r["dli_mol_m2_day"], r["photoperiod_h"])
    return {"zone_id": zone_id, "recipe": recipe, "schedule": sched.__dict__,
            "required_ppfd": round(sched.required_ppfd, 1)}

@app.post("/api/v1/batches", status_code=201)
def create_batch(body: BatchCreate):
    if body.crop not in RECIPES:
        raise HTTPException(404, f"unknown crop: {body.crop}")
    bid = body.batch_id or f"VT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    r = RECIPES[body.crop]
    batch = Batch(batch_id=bid, crop=body.crop, zone_id=body.zone_id,
                  stage=stage_for_day(0, r["stage_days"]))
    BATCHES[bid] = batch
    _persist_batch(batch)
    audit("batch.create", f"{bid} {body.crop} in {body.zone_id}")
    return {"batch_id": bid, "crop": body.crop, "zone_id": body.zone_id, "stage": batch.stage}

@app.get("/api/v1/batches")
def list_batches():
    return {"batches": [b.__dict__ for b in BATCHES.values()]}

@app.get("/api/v1/batches/{batch_id}")
def get_batch(batch_id: str):
    if batch_id not in BATCHES:
        raise HTTPException(404, f"unknown batch: {batch_id}")
    b = BATCHES[batch_id]
    r = RECIPES[b.crop]
    forecast = forecast_yield_g_per_plant(r["fresh_weight_g_per_plant"], r["dli_mol_m2_day"],
                                          r["dli_mol_m2_day"], r["temp_day_c"], r["temp_day_c"],
                                          r["temp_day_c"] - 8, r["temp_day_c"] + 8)
    return b.__dict__ | {"recipe": r, "forecast_yield_g_per_plant": round(forecast, 1),
                         "days_to_harvest": r["days_to_harvest"]}

@app.post("/api/v1/batches/{batch_id}/advance")
def advance_batch(batch_id: str, days: int = 1):
    if batch_id not in BATCHES:
        raise HTTPException(404, f"unknown batch: {batch_id}")
    b = BATCHES[batch_id]
    b.advance(days, RECIPES[b.crop]["stage_days"])
    _persist_batch(b)
    audit("batch.advance", f"{batch_id} -> day {b.day} {b.stage}")
    return {"batch_id": batch_id, "day": b.day, "stage": b.stage}

@app.post("/api/v1/tasks", status_code=201)
def create_task(body: TaskCreate):
    task = {"id": str(uuid.uuid4())[:8], "kind": body.kind, "zone_id": body.zone_id,
            "detail": body.detail, "status": "queued",
            "created": datetime.now(timezone.utc).isoformat()}
    TASKS.append(task)
    if STORE is not None:
        try:
            STORE.save_task(task)
        except Exception:  # noqa: BLE001
            log.exception("task persist failed")
    audit("task.create", f"{task['id']} {body.kind} {body.zone_id}")
    return task

@app.get("/api/v1/tasks")
def list_tasks():
    return {"tasks": TASKS}

@app.get("/api/v1/alerts")
def list_alerts():
    return {"alerts": ALERTS}

@app.get("/api/v1/audit")
def list_audit():
    return {"entries": AUDIT[-200:]}

@app.post("/api/v1/simulate/step")
def sim_step(body: SimStep):
    twin = get_zone(body.zone_id)
    for _ in range(body.ticks):
        twin.step(body.dt_s)
    s = twin.state
    interlocks = check_interlocks(s.temp_c, s.rh_pct, s.ec, s.ph, s.water_level_pct)
    for i in interlocks:
        ALERTS.append({"ts": datetime.now(timezone.utc).isoformat(), "zone": body.zone_id,
                       "code": i.code, "severity": i.severity, "message": i.message})
    return {"zone_id": body.zone_id, "ticks": body.ticks,
            "state": s.__dict__ | {"vpd_kpa": round(s.vpd_kpa, 2)},
            "interlocks": [i.code for i in interlocks]}
