# Changelog

## 1.1.0 — 2026-12-06

Plant database backend for identification and growing optimisation.

- **SQLite persistence** (`backend/verterra/store.py`, stdlib `sqlite3` only):
  tables `plants`, `plant_traits`, `zones`, `batches`, `readings`, `tasks`,
  `audit_log`. DB at `data/verterra.db` (gitignored, created/seeded on
  first run, never committed). Zones, batches, tasks and audit are
  persisted and restored at startup; in-memory behaviour remains as a
  logged fallback if the DB cannot open.
- **Plant catalog**: 151 species in `backend/verterra/plants_catalog.json`
  (leafy-greens 20, herbs 26, fruiting-vegetables 12, roots-tubers 18,
  brassicas 11, alliums 7, legumes 12, cucurbits 12, berries 13, other 20),
  each with system suitability, agronomic ranges, pests/diseases,
  companions, rotation note and a confidence label (high 12, medium 114,
  low 25). The catalog is alphabetical; the 12 v1.0.0 recipes are
  present in it, flagged `has_recipe: true`. Generator:
  `scripts/generate_catalog.py`.
- **Identification** (`backend/verterra/identify.py`): fuzzy name search
  (`difflib`, floor 0.4) and trait-based identification with weighted,
  explainable scoring (floor 30/100). Image identification is explicitly
  out of scope.
- **Optimiser** (`backend/verterra/optimize.py`): per-crop gap analysis,
  zone compatibility scoring (0–100) with conflict listing,
  rotation/succession suggestions, transparent yield/water estimator
  reusing `growth.py`.
- **API** (all v1.0.0 endpoints kept working): `GET /api/v1/plants`
  (filter + paginate), `GET /api/v1/plants/{slug}`,
  `GET /api/v1/plants/search?q=`, `POST /api/v1/identify`,
  `POST /api/v1/optimize/crop`, `POST /api/v1/optimize/zone`,
  `POST /api/v1/optimize/rotation`, `POST /api/v1/optimize/estimate`,
  `GET /api/v1/db/stats`, `POST /api/v1/plants/import`.
  Recipes are now served from the DB (seeded from the 12 recipe JSONs).
- **CLI/scripts**: `backend/seed_db.py` (idempotent), `scripts/import_plants.py`
  (JSON/CSV import with Pydantic validation), `scripts/export_catalog.py`
  (dumps `web/plants.json`, 153 KB).
- **Dashboard**: Plant Database section — searchable/filterable table,
  plant detail view, identification wizard, optimiser panel. Works
  offline from `web/plants.json`; uses the live API when configured.
- **Docs**: new `docs/PLANT_DATABASE.md`; `docs/API.md`,
  `docs/ARCHITECTURE.md`, `README.md`, `docs/DEPLOYMENT.md` updated.
- **Tests**: 71 passing (34 v1.0.0 + 37 new: store, identify, optimise,
  API smoke).

## 1.0.0 — 2026-12-06

Initial release: one control engine (FastAPI + digital twin), 12 crop
recipes, static dashboard, ESP32 firmware, deployment (Docker Compose,
systemd, GitHub Pages). See README.md.
