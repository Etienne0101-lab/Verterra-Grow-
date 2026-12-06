# Verterra backend

FastAPI service — one control engine for Home, Farm and Plant variants.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Health check: `curl localhost:8000/health`

## Simulate a 7-day grow

```bash
python simulator.py --recipe butterhead-lettuce
```

## Test

```bash
pytest -q
```

## Layout

- `app.py` — FastAPI app, `/api/v1/*` endpoints
- `verterra/climate.py` — PID, VPD, DLI formulas
- `verterra/nutrients.py` — EC/pH dosing, water mass balance
- `verterra/lighting.py` — DLI scheduler
- `verterra/growth.py` — stage machine, yield forecast (model estimate)
- `verterra/safety.py` — interlocks and safe state
- `verterra/twin.py` — digital-twin simulator (SIMULATION only)
- `recipes/` — 12 crop recipes (JSON, same schema as docs/CROP_LIBRARY.md)
- `tests/` — pytest suite

Environment: `VERTERRA_VARIANT` (home|farm|plant), `VERTERRA_MODE`
(simulation|hardware). Default mode is simulation; hardware mode requires
a gateway — see `docs/DEPLOYMENT.md`.
