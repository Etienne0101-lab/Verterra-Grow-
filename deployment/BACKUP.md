# Backup & restore

## What to back up
- Backend audit log + batch records (export via `GET /api/v1/audit` and
  `/api/v1/batches`; persistent DB is a documented next step — see
  docs/ARCHITECTURE.md).
- `recipes/` — version-controlled in git.
- Mosquitto persistence volume (`mqtt-data`) — only needed for retained
  messages; telemetry history is not safety-critical.
- `.env` — keep a copy in a password manager, never in git.

## Restore
1. `docker compose up -d` on a fresh host.
2. Restore `.env`, re-seed recipes from the repo, re-import batch records.
3. Verify `/health` returns 200 and the dashboard loads before re-enabling
   actuators (see docs/SAFETY.md commissioning checklist).
