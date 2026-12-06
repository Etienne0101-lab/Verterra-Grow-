# Deployment

## Quickstart (simulation, local)

```bash
git clone https://github.com/Etienne0101-lab/Verterra-Grow-.git
cd Verterra-Grow-
cd backend && pip install -r requirements.txt
uvicorn app:app --port 8000
# Dashboard: open web/index.html, or serve it: python -m http.server -d web
```

## Docker Compose (gateway host)

```bash
cp deployment/.env.example deployment/.env   # edit variant/mode
cd deployment && docker compose up -d
# backend: :8000, MQTT: :1883, web: :8080
```

Services: `backend` (FastAPI), `mqtt` (Mosquitto), `web` (nginx serving
`web/`). See `deployment/docker-compose.yml`.

## Hardware mode

1. Flash firmware per variant: `pio run -e home -t upload` (see
   firmware/README.md).
2. Set `VERTERRA_MODE=hardware` and point the backend at your MQTT broker.
3. Calibrate EC/pH probes before trusting any reading.
4. Run the commissioning checklist in SAFETY.md with actuators unloaded
   (relays switching, no mains loads) before first live run.

## GitHub Pages (dashboard)

`.github/workflows/pages.yml` deploys `web/` on every push to `main`.
The dashboard is static and dependency-free; with no backend configured it
runs its in-browser simulated twin and labels it as such.

## systemd

`deployment/verterra.service` is an example unit for a gateway host.
Adjust paths and user before installing.

## Backup

See `deployment/BACKUP.md`.
