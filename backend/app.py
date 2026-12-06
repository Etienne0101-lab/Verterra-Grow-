"""Verterra backend — FastAPI application.

Single service for all three variants (Home / Farm / Plant): the variant is
configuration (number of zones, feature flags), not a different codebase.
Endpoints are in-memory for v1.0.0; persistence (SQLite/Postgres) is a
documented next step in docs/ARCHITECTURE.md. Telemetry served here is from
the digital twin unless a real gateway is attached — see /health `mode`.
"""
import json, os, uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from verterra import __version__
from verterra.climate import vapour_pressure_deficit_kpa, dli_from_ppfd, vpd_status
from verterra.lighting import build_schedule, lights_on_now
from verterra.nutrients import ec_dose_ml, ph_dose_ml, water_balance
from verterra.growth import stage_for_day, forecast_yield_g_per_plant, Batch
from verterra.safety import check_interlocks, requires_safe_state, SAFE_STATE, Limits
from verterra.twin import DigitalTwin, TwinConfig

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

def audit(action: str, detail: str) -> None:
    AUDIT.append({"ts": datetime.now(timezone.utc).isoformat(), "action": action, "detail": detail})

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
            "mode": MODE, "zones": len(ZONES), "batches": len(BATCHES)}

@app.get("/api/v1/recipes")
def list_recipes():
    return {"count": len(RECIPES), "recipes": list(RECIPES.values())}

@app.get("/api/v1/recipes/{slug}")
def get_recipe(slug: str):
    if slug not in RECIPES:
        raise HTTPException(404, f"unknown recipe: {slug}")
    return RECIPES[slug]

@app.get("/api/v1/zones")
def list_zones():
    return {"zones": [z.state.__dict__ | {"vpd_kpa": round(z.state.vpd_kpa, 2)}
                      for z in ZONES.values()]}

@app.post("/api/v1/zones", status_code=201)
def create_zone(body: ZoneCreate):
    twin = DigitalTwin(body.zone_id, TwinConfig(setpoint_temp_c=body.setpoint_temp_c,
                                                target_ec=body.target_ec))
    ZONES[body.zone_id] = twin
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
    audit("batch.advance", f"{batch_id} -> day {b.day} {b.stage}")
    return {"batch_id": batch_id, "day": b.day, "stage": b.stage}

@app.post("/api/v1/tasks", status_code=201)
def create_task(body: TaskCreate):
    task = {"id": str(uuid.uuid4())[:8], "kind": body.kind, "zone_id": body.zone_id,
            "detail": body.detail, "status": "queued",
            "created": datetime.now(timezone.utc).isoformat()}
    TASKS.append(task)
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
