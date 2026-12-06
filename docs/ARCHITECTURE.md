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

## Persistence (v1.0.0 status)

State is in-memory in v1.0.0. The documented next step is a SQLite store
for single-host deployments (Home/Farm) and Postgres for Plant, behind the
same API. The API contract does not change when persistence lands.

## Module map

| Module | Role | Hardware-bound? |
|---|---|---|
| `climate.py` | PID, VPD, DLI | No — pure math |
| `nutrients.py` | EC/pH dosing, water balance | No — pure math |
| `lighting.py` | DLI scheduler | No |
| `growth.py` | Stage machine, yield forecast | No — model estimate |
| `safety.py` | Interlocks, safe state | No — decision only |
| `twin.py` | Digital-twin simulator | Simulation only |
| `firmware/` | Sensor reads, relay control | Yes |
| `web/` | Dashboard | Reads API / simulates |

## Honest-status legend (used across all docs)

- **DESIGN TARGET** — a number we aim for; unvalidated until hardware ABBA test.
- **SIMULATED** — produced by the digital twin; not a measurement.
- **MODEL ESTIMATE** — forecast from a transparent model; not a measured yield.
- **MEASURED** — only ever used for values read from real hardware.
