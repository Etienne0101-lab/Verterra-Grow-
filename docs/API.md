# API reference

Base URL: `http://<host>:8000`. All responses JSON. Version: v1.0.0.

## Health

- `GET /health` → `{status, version, variant, mode, zones, batches}`
  `mode` is `simulation` unless a gateway is attached.

## Recipes

- `GET /api/v1/recipes` — list all 12 crop recipes.
- `GET /api/v1/recipes/{slug}` — one recipe (404 if unknown).

## Zones

- `POST /api/v1/zones` `{zone_id, setpoint_temp_c?, target_ec?}` — create zone.
- `GET /api/v1/zones` — all zone states (includes computed VPD).
- `GET /api/v1/zones/{zone_id}` — state + `vpd_kpa` + `vpd_status`.
- `POST /api/v1/zones/{zone_id}/actuators` `{lights_on?, fan_percent?, heater_on?}`.
- `GET /api/v1/zones/{zone_id}/safety` — active interlocks + whether safe
  state is required + the safe-state definition.
- `POST /api/v1/zones/{zone_id}/dose?target_ec=&target_ph=` — compute a
  nutrient/pH dose; blocked if it exceeds the 50 mL single-dose cap.
- `GET /api/v1/zones/{zone_id}/lighting?recipe=` — DLI schedule (required
  PPFD, on/off hours, dim level).

## Batches (traceability)

- `POST /api/v1/batches` `{crop, zone_id, batch_id?}` — creates a batch with
  a unique `VT-YYYYMMDD-XXXXXX` ID (QR-ready). 404 on unknown crop.
- `GET /api/v1/batches` — all batches.
- `GET /api/v1/batches/{batch_id}` — batch + recipe + forecast yield
  (model estimate, g/plant).
- `POST /api/v1/batches/{batch_id}/advance?days=1` — advance growth stage.

## Tasks (autonomous operations queue)

- `POST /api/v1/tasks` `{kind, zone_id, detail?}` — kinds: `seeding`,
  `transplant`, `scout`, `harvest`, `maintenance`. Status starts `queued`.
- `GET /api/v1/tasks` — queue.

## Alerts & audit

- `GET /api/v1/alerts` — interlock alerts raised during simulation steps.
- `GET /api/v1/audit` — append-only audit log (last 200 entries).

## Simulation

- `POST /api/v1/simulate/step` `{zone_id, ticks, dt_s?}` — advance the
  digital twin; returns state + any interlocks. Simulation only.

## Vision-health scoring (stub)

v1.0.0 has no trained vision model. The `scout` task kind reserves the
work-queue slot; scoring is rule-based from sensor data until a real model
is trained and validated. It is labelled a stub wherever it appears.
