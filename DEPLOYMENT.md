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

The former Streamlit entrypoint and Dockerfile are removed from the current deployment.
