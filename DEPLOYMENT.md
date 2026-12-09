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
- `CVAT_ALLOWED_HOSTS`: Comma-separated SSRF allowlist of CVAT hostnames (defaults to `app.cvat.ai,cvat.edufun.ai` in `render.yaml`; add your team's self-hosted CVAT HTTPS domain or a scoped wildcard like `*.trycloudflare.com` if tunneling a local CVAT instance).

The former Streamlit entrypoint and Dockerfile are removed from the current deployment.
