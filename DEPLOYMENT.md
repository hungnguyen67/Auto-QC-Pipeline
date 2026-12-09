# Deployment

The canonical application is the FastAPI web app:

- Backend: `app/orca_server.py`
- Frontend: `app/web/`
- Local command: `python -m uvicorn app.orca_server:app --host 127.0.0.1 --port 8000`
- Render command: `uvicorn app.orca_server:app --host 0.0.0.0 --port $PORT`
- Render configuration: `render.yaml`

## Render Environment Variables

- `ORCA_UPLOAD_ONLY=1`: Locks server-side directory path inputs on `/api/run`.
- `ORCA_ALLOW_CVAT=1`: Enables `/api/cvat/test` and `/api/cvat/pull` even when `ORCA_UPLOAD_ONLY=1`.
- `CVAT_ALLOW_PUBLIC_HTTPS=1`: Automatically allows any public `https://` CVAT server (such as `app.cvat.ai` or `cvat.edufun.ai`) without manually listing every domain, while still blocking private/loopback/link-local IPs.
- `CVAT_ALLOWED_HOSTS`: Optional extra SSRF allowlist of CVAT hostnames (or `*.domain` patterns).
- `DATABASE_URL`: PostgreSQL connection string for persistent project-scoped storage (when unset, the app falls back to local JSON / in-memory storage).

## PostgreSQL Cutover Runbook

1. **Freeze writes & drain RAM sessions**: Put the service into maintenance / read-only mode (or scale down write traffic) and wait for active in-memory QC sessions to finish.
2. **Backup PostgreSQL & legacy JSON files**:
   - Archive `reports/rulings.json` and `reports/reviewed_warnings.json`.
   - Take a PostgreSQL snapshot:
     ```bash
     pg_dump "$DATABASE_URL" --format=custom --file="backup_pre_cutover.dump"
     ```
3. **Apply schema migrations**:
   ```bash
   python -m alembic upgrade head
   ```
4. **Dry-run legacy state import**:
   ```bash
   python scripts/import_legacy_state.py \
     --rulings reports/rulings.json \
     --reviews reports/reviewed_warnings.json \
     --project default \
     --dataset legacy-import \
     --dry-run
   ```
   Review the inventory counts (`cases`, `events`, `messages`, `reviews`, `precedent_links`), `missing_sources`, and `ambiguous_records`.
5. **Execute idempotent import**:
   ```bash
   python scripts/import_legacy_state.py \
     --rulings reports/rulings.json \
     --reviews reports/reviewed_warnings.json \
     --project default \
     --dataset legacy-import
   ```
6. **Verify imported counts**:
   Confirm `cases_upserted`, `events_inserted`, `precedent_links_inserted`, and `reviews_upserted` match the dry-run inventory, and verify row counts in `cases`, `case_events`, `case_precedents`, and `warning_reviews`.
7. **Restart & health check**:
   Deploy/restart the web service with `DATABASE_URL` configured (`preDeployCommand: python -m alembic upgrade head`, `healthCheckPath: /api/config`).
8. **Run UAT**:
   Verify `/api/config`, create/reload a QC session, open/rule on a test case, and confirm persistence across a server restart.
9. **Unfreeze writes**:
   Re-enable normal user traffic.

## Rollback & Restore Verification

If cutover UAT fails:
1. Freeze writes and stop the web service.
2. To revert to legacy JSON mode: unset `DATABASE_URL` and restart the service with the archived `reports/rulings.json` and `reports/reviewed_warnings.json`.
3. To restore PostgreSQL to the pre-cutover snapshot:
   ```bash
   pg_restore --clean --if-exists --dbname="$DATABASE_URL" backup_pre_cutover.dump
   ```
   Verify restore integrity by checking `alembic current` and querying row counts on `projects`, `cases`, `case_events`, and `warning_reviews` before unfreezing traffic.

The former Streamlit entrypoint and Dockerfile are removed from the current deployment.
