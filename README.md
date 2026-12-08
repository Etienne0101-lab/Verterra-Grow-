# Verterra — Automated Gardening Platform

**A foundationally transformative iteration of the Cropster concept.**
Version 1.1.0 · Deployment-ready minus final hardware testing.

Cropster described autonomous AI-powered vertical farming — environmental
control, precision agriculture, big yield and resource claims — but shipped
no architecture, recipes, hardware or software. Verterra supplies all of
that, and changes the game in six ways:

1. **One core stack, three scales.** The same control engine, API and
   crop-recipe format run Verterra Home (apartment towers), Verterra Farm
   (container/warehouse) and Verterra Plant (industrial hall). Scale by
   adding identical grow cells — never by redesigning.
2. **Closed-loop resources.** Water recapture + condensate recovery,
   nutrient-solution recycling with EC/pH dosing, CO2 enrichment, organic
   waste composting and heat recovery — modelled as real mass-balance code
   (`backend/verterra/nutrients.py`), not marketing copy.
3. **Per-plant digital twin + predictive control.** Simulated sensor
   stream, PID climate control, DLI lighting scheduler, VPD targeting,
   crop growth-stage state machine and a transparent yield forecast.
4. **Autonomous operations.** Task scheduler (seeding / transplant / scout
   / harvest), robotic work queue, vision-health scoring stub (rule-based
   until a real model is trained — labelled as such).
5. **Offline-first edge.** ESP32 firmware talks MQTT to a local gateway;
   the backend works with no cloud. Safety interlocks and failsafes are
   first-class: over-temp, flood, nutrient overdose and power loss all
   drive a defined safe state.
6. **Food-safety traceability.** Batch IDs (QR-ready), HACCP-style
   checkpoints and a full audit log.
7. **Plant database (v1.1.0).** SQLite-backed catalog of 151 species with
   system suitability and agronomic ranges, fuzzy + trait-based
   identification (no image model — explicitly out of scope), and a
   transparent optimiser: per-crop gap analysis, zone compatibility
   scoring, rotation suggestions, yield/water estimates. Any further
   species can be added by JSON/CSV import with no code change — the
   database, import path and schema are the "all known plants" answer.
   See `docs/PLANT_DATABASE.md`.

## Honest status

- **Deployment-ready minus final hardware testing.** Backend, API,
  simulator, dashboard and firmware are complete and tested in software.
- Every performance figure in this repo is a **design target** until a
  hardware ABBA test validates it. A claim counts only if it beats a
  control same day / same recipe / same operator — and repeats. No
  Cropster performance claim (e.g. "90% yield increase") is carried over
  as a fact.

## Variants

| Variant | Grow area | Plants | Power | Cost target* |
|---|---|---|---|---|
| **Home** | 0.5–2 m² | 24–96 | ~150–400 W | ~$726 |
| **Farm** | 40–120 m² | 2,000–8,000 | ~8–25 kW | ~$22,852 |
| **Plant** | 1,000+ m² | 50,000+ | ~150–500 kW | ~$477,600 |

\*Design targets, not quotes. Full specs: `docs/VARIANTS.md`, BOMs in `hardware/`.

## Quickstart

```bash
# Backend (simulation mode)
cd backend && pip install -r requirements.txt
uvicorn app:app --port 8000        # GET /health
python simulator.py --recipe butterhead-lettuce

# Tests
python -m pytest -q                 # 71 tests

# Plant database (v1.1.0) — SQLite at data/verterra.db, seeded on first run
python seed_db.py                    # init + seed 151 species (idempotent)
python ../scripts/import_plants.py new-plants.json   # add species (JSON/CSV)
python ../scripts/export_catalog.py  # regenerate web/plants.json

# Dashboard (static, no build step)
python -m http.server -d web        # or open web/index.html

# Full stack
cd deployment && cp .env.example .env && docker compose up -d
```

## Architecture

```text
Web dashboard (static) ──HTTP──► FastAPI backend (verterra pkg)
                                      │ MQTT
                              Mosquitto gateway
                                      │ MQTT / Wi-Fi
                              ESP32 nodes ──► sensors / relays
```

See `docs/ARCHITECTURE.md`.

## Repo layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI app, `verterra` package, 12 crop recipes, pytest suite, simulator CLI |
| `web/` | Static dependency-free dashboard (GitHub Pages) |
| `firmware/` | PlatformIO ESP32 project (Home/Farm/Plant build envs) |
| `hardware/` | BOMs per variant + grow-cell mechanical spec |
| `deployment/` | docker-compose, Mosquitto config, systemd unit, backup notes |
| `docs/` | Architecture, variants, crop library, deployment, safety, API, hardware, simulation |
| `scripts/` | Demo seeder, `check_all.sh` |

## Docs

- [Architecture](docs/ARCHITECTURE.md) · [Variants](docs/VARIANTS.md) ·
  [Crop Library](docs/CROP_LIBRARY.md) · [Deployment](docs/DEPLOYMENT.md) ·
  [Safety](docs/SAFETY.md) · [API](docs/API.md) · [Hardware](docs/HARDWARE.md) ·
  [Simulation & validation](docs/SIMULATION.md)

## License

MIT — see `LICENSE`.
