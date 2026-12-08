# Verterra architecture

## One core stack, three scales

```
                 +------------------+
                 |  Web dashboard   |  static, GitHub Pages
                 |  (web/)          |
                 +--------+---------+
                          | HTTP (optional)
                 +--------v---------+
                 |  Backend API     |  FastAPI (backend/app.py)
                 |  verterra pkg    |  climate / nutrients / lighting
                 |                  |  growth / safety / twin
                 +--------+---------+
                          | MQTT
                 +--------v---------+
                 |  Gateway         |  Mosquitto (deployment/)
                 +--------+---------+
                          | MQTT / Wi-Fi
                 +--------v---------+
                 |  ESP32 nodes     |  firmware/ — one node per zone/cell
                 |  sensors/relays  |
                 +------------------+
```

The variant (Home / Farm / Plant) is **configuration, not a fork**:
`VERTERRA_VARIANT` selects zone counts, feature flags and tank sizes; the
control engine, API and recipe format are identical. Scale by adding
identical grow cells, not by redesigning.

## Data flow

1. ESP32 nodes publish telemetry (`verterra/<zone>/telemetry`) every 5 s.
2. The backend evaluates interlocks (safety.py) on every reading; a
   critical interlock forces safe state and is published back as a command.
3. The DLI scheduler (lighting.py) and PID climate loop (climate.py) emit
   actuator commands (`verterra/<zone>/commands`).
4. Batches, tasks and audit entries are recorded via the API; the dashboard
   reads them over HTTP.

## Offline-first

The gateway + backend run on the local network with no cloud dependency.
Cloud sync (remote dashboard, fleet analytics) is optional and additive —
losing the internet never stops a grow. See DEPLOYMENT.md.

## Persistence (v1.1.0 status)

SQLite (`backend/verterra/store.py`, stdlib only) is the persistence
layer for single-host deployments (Home/Farm); Postgres for Plant
remains a future step behind the same API. The DB file is
`data/verterra.db` (created and seeded on first run, gitignored, never
committed); override with `VERTERRA_DB`. Zones, batches, tasks and audit
entries are written on every create/advance and restored at startup; if
the DB cannot be opened the app logs the failure and falls back to the
v1.0.0 in-memory behaviour. The plant catalog (151 species) lives in
the DB, seeded from `backend/verterra/plants_catalog.json`. See
`docs/PLANT_DATABASE.md` for the schema.

## Module map

| Module | Role | Hardware-bound? |
|---|---|---|
| `climate.py` | PID, VPD, DLI | No — pure math |
| `nutrients.py` | EC/pH dosing, water balance | No — pure math |
| `lighting.py` | DLI scheduler | No |
| `growth.py` | Stage machine, yield forecast | No — model estimate |
| `safety.py` | Interlocks, safe state | No — decision only |
| `store.py` | SQLite persistence (plants, zones, batches, tasks, audit) | No — stdlib sqlite3 |
| `identify.py` | Name search + trait-based identification | No — text/trait only, no image model |
| `optimize.py` | Gap analysis, zone compatibility, rotation, yield/water estimate | No — transparent math |
| `plants.py` | Pydantic Plant model (import validation) | No |
| `twin.py` | Digital-twin simulator | Simulation only |
| `firmware/` | Sensor reads, relay control | Yes |
| `web/` | Dashboard | Reads API / simulates |

## Honest-status legend (used across all docs)

- **DESIGN TARGET** — a number we aim for; unvalidated until hardware ABBA test.
- **SIMULATED** — produced by the digital twin; not a measurement.
- **MODEL ESTIMATE** — forecast from a transparent model; not a measured yield.
- **MEASURED** — only ever used for values read from real hardware.
