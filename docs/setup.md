# Setup

[← Back to the README](../README.md)

## Requirements

Python 3.10+ and pip. PostgreSQL is optional — without `DATABASE_URL` every session, review and
case is stored as local JSON. No GPU, no model download, nothing to train.

## Install and run

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/run_demo.py
```

```bash
# Linux / macOS
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_demo.py
```

`run_demo.py` starts uvicorn on `http://127.0.0.1:8000`, polls `/api/config` until the app answers,
then opens the default browser. Ctrl-C stops it.

## First scan

1. Open the app and pick a role — `/?role=QC`, `/?role=Annotation` or `/?role=Lead`. `/landing`
   is the marketing page, `/` is the workspace.
2. **Datasets & Presets** → **Upload my data** → drop a ZIP or a bare CVAT XML plus images.
3. **RUN QC**. A sample set ships in `tests/fixtures/demo_sample/` (`annotations.xml` + four
   1280×720 frames) if you have nothing at hand.

The preset cards come from unpacked UAT bundles under `data/work/benchmark v2/`. On a fresh clone
the cards are empty until you unpack them:

```bash
python scripts/prepare_render_benchmark.py   # 3 × 200 images from deploy_assets/
```

## Layout of a run

| Where | What |
| :--- | :--- |
| `reports/` (CLI `--out`) | `errors.csv`, `errors.json`, overlays, `reviewed_warnings.json` |
| `data/work/` | uploads, unpacked presets, per-session artifacts |
| browser | gate, rule distribution, overlay, issue payload |

## PostgreSQL (optional)

```bash
export DATABASE_URL=postgresql://user:pass@localhost:5432/t022
python -m alembic upgrade head
```

`migrations/versions/0001_project_storage.py` creates the schema used by sessions, cases,
precedents and process metrics. Without it the same API works against JSON files in `data/`.
Sizing and pooling notes: [`POSTGRESQL_PERFORMANCE.md`](POSTGRESQL_PERFORMANCE.md).

## Tests

```bash
pytest                       # 34 modules: rules, parsers, API, UI assets, E2E, DB, MCP
pytest tests/test_bbox_rules.py -q
```

Load testing lives in `tests/perf/` (Locust: `locustfile.py`, `seed.py`).

## Configuration

| File | Role |
| :--- | :--- |
| `configs/qc_config.yaml` | dataset profile, thresholds, class aliases, gate ratio |
| `configs/triage.yaml` | rule → hard-case routing (`ASK_LEAD`, `ASK_MODELING`) |
| `configs/baseline_protocol.yaml` | sampling protocol for baseline comparison |

Thresholds and the rule inventory are documented in [Gate & rules](gate.md).
HTTP, CLI and MCP entry points are in [Interfaces](cli-api.md).
