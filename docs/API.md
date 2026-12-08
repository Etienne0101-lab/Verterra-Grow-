# API reference

Base URL: `http://<host>:8000`. All responses JSON. Version: v1.1.0.

## Health

- `GET /health` → `{status, version, variant, mode, zones, batches, db, db_path, plants}`
  `mode` is `simulation` unless a gateway is attached. `db` is `sqlite`
  or `in-memory-fallback`.

## Recipes

Recipes are served from the DB plant catalog (seeded from the 12 recipe
JSONs); range midpoints reproduce the v1.0.0 single values.

- `GET /api/v1/recipes` — list all 12 crop recipes.
- `GET /api/v1/recipes/{slug}` — one recipe (404 if unknown).

## Plant database (v1.1.0)

- `GET /api/v1/plants?category=&family=&system=&search=&limit=100&offset=0`
  — paginated catalog (limit 1–500). `system` matches suitability
  excellent/good/fair (e.g. `system=nft`).
- `GET /api/v1/plants/{slug}` — one plant (404 if unknown).
- `GET /api/v1/plants/search?q=` — fuzzy name search (difflib; empty
  result for nonsense queries, never a hallucinated match).
- `POST /api/v1/plants/import` — one plant JSON; Pydantic-validated.
  201 on insert, 409 on duplicate slug, 422 on invalid data, 503 if the
  DB is unavailable.
- `GET /api/v1/db/stats` — `{db, db_path, catalog_version, counts}`.

## Identification & optimisation (v1.1.0)

- `POST /api/v1/identify` `{leaf_shape?, leaf_arrangement?, growth_habit?,
  flower_colour?, edible_part?, plant_height_cm?, season?}` — ranked
  candidates with scores and matched/mismatched traits. No image ID.
- `POST /api/v1/optimize/crop` `{crop, temp_day_c?, temp_night_c?, rh_pct?,
  ec_ds_m?, ph?, dli_mol_m2_day?, photoperiod_h?}` — ranked gap
  recommendations (404 on unknown crop).
- `POST /api/v1/optimize/zone` `{crops: [slug, slug, ...], previous_family?}`
  — compromise setpoints, compatibility score 0–100, conflicts, rotation.
- `POST /api/v1/optimize/rotation` `{previous_family?, limit?}` — next-crop
  suggestions (different family first; same-family flagged).
- `POST /api/v1/optimize/estimate` `{crop, dli_mol_m2_day, mean_temp_c,
  plants?}` — transparent yield/water MODEL ESTIMATE.

Full method and math: `docs/PLANT_DATABASE.md`.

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
