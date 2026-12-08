# Deployment

The canonical application is the FastAPI web app:

- Backend: `app/orca_server.py`
- Frontend: `app/web/`
- Local command: `python -m uvicorn app.orca_server:app --host 127.0.0.1 --port 8000`
- Render command: `uvicorn app.orca_server:app --host 0.0.0.0 --port $PORT`
- Render configuration: `render.yaml`

The former Streamlit entrypoint and Dockerfile are removed from the current deployment.
