<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/banner-light.svg">
  <img src="docs/banner-dark.svg" alt="T022 Auto-QC — pre-submission quality control for 2D labels" width="100%">
</picture>

<h3>Catch label errors before submission — no model training, no writes to source data.</h3>

<p>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-0B0E14?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-web%20app-0B0E14?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="pytest" src="https://img.shields.io/badge/pytest-34%20files-0B0E14?style=flat-square">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-optional-0B0E14?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="Read-only" src="https://img.shields.io/badge/read--only-100%25-1A7F37?style=flat-square">
</p>

<p><code>N2-04A</code> · team <code>T022</code> · <b>Rule-Based · Read-Only · Deterministic</b></p>

</div>

---

## What it does

Scans **CVAT XML 1.1** and **BDD100K** (`det_20`, `poly2d`, `10K ins_seg`) with a deterministic rule set, then returns **one** gate decision with per-issue evidence.

- **Catches what eyes miss:** boxes a few pixels out of bounds, 1–2 px click noise, duplicate boxes in the same class, missing `occluded`/`truncated`, self-intersecting polygons, masks misaligned with boxes, cross-class overlap.
- **Ships evidence, not opinions:** `errors.csv` / `errors.json` carry `frame_id`, `annotation_id`, `metrics`, `guideline_ref`; a 1280×720 overlay circles the exact region at fault.
- **Three front doors, one engine:** Web App with 3 roles (QC · Annotation · Lead), CLI for CI, MCP server for Hermes Agent.
- **Strictly read-only:** never edits images or labels, never pushes annotations back to CVAT; warning sign-offs live in `reports/reviewed_warnings.json`.

## Gate

| Exit code | Gate | Condition |
| :---: | :--- | :--- |
| `0` | `RELEASE` | No `ERROR`, unapproved `WARNING` `< 10%` of frames |
| `10` | `HOLD` | No `ERROR`, but unapproved `WARNING` `>= 10%` |
| `20` | `REWORK` | At least one `ERROR` remains |
| `1` | `RUNTIME_ERROR` | Bad arguments or unreadable input |

Thresholds live in [`configs/qc_config.yaml`](./configs/qc_config.yaml) — minimum BBox `8×8` px, duplicate IoU `0.90`, mask–box edge drift `> 12` px; hard-case routing in [`configs/triage.yaml`](./configs/triage.yaml).

## Data profiles

| Profile | Coverage |
| :--- | :--- |
| `cvat_bbox_polygon_polyline` | 10 BBox classes + 2 polygons + 8 `lane/*` polylines. **Primary flow.** |
| `cvat_semantic_seg` | 19 classes with `color_map_hex`; `z_order` overlap, unlabelled pixels, duplicate instances. |
| `bdd100k` | `det_20`, `poly2d` (Bezier `C`), RGBA bitmasks; reports `MASK_BBOX_MISALIGNED`. |
| `bdd100k_ins_seg_pilot` | Pilot variant: skips attribute checks because `ins_seg` does not provide them. |

## Quickstart

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1   # Linux/macOS: python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_demo.py                          # http://127.0.0.1:8000
```

In the app: pick role **QC** → **Datasets & Presets** → **Upload my data** → drop a ZIP/XML (a sample set ships in `tests/fixtures/demo_sample/`) → **RUN QC**. PostgreSQL is optional: without `DATABASE_URL` everything is stored as local JSON.

## Interface

Overview after a scan: gate, error density, and the distribution across rules.

![QC overview](./docs/images/qc-overview.png)

Issue inspection: an overlay around the faulty region, the metrics behind it, and an Issue payload you can paste straight into CVAT.

![Issue inspector](./docs/images/qc-inspector.png)

- `/?role=QC` — scan batches/frames, read the gate, inspect overlays, approve `WARNING`, escalate hard cases.
- `/?role=Annotation` — receive `SELF_FIX`, copy coordinates + CVAT Issue payload, dry-run a CVAT job.
- `/?role=Lead` — adjudication inbox, precedent lookup, `VALID` / `INVALID` / `NEEDS_CHANGE` verdicts.

Bilingual EN/VI, Light/OLED Dark. The in-app Copilot uses `HERMES_LLM_*` and falls back to deterministic answers when no LLM is configured.

## CLI for CI

```bash
export PYTHONPATH=src        # PowerShell: $env:PYTHONPATH = "src"
python -m qc_engine.cli --input annotations.xml --images images/ \
  --format cvat_xml --profile cvat_bbox_polygon_polyline --out reports/
```

Other flags: `--ins-seg-dir` (BDD100K masks), `--config`, `--reviewed` (recompute the gate after sign-offs).

## Accuracy

Measured against manual review on 31 real frames ([report](./docs/BASELINE_VS_T022_REPORT.md)):

| Precision | Recall | F1 | Throughput | vs. manual review |
| :---: | :---: | :---: | :---: | :---: |
| `95.65%` | `88.00%` | `91.67%` | `2.87 ms/frame` | `3.35×` faster |

```bash
pytest      # 34 files: rules, parser, API, UI assets, E2E, DB, MCP
```

## Structure

```text
app/            FastAPI (orca_server.py), db/, web/ (index, app.js, role-workspaces, landing)
src/qc_engine/  engine, parsers/, rules/, reporter, cli, mcp_server, hermes_copilot
configs/        qc_config.yaml, triage.yaml, baseline_protocol.yaml
migrations/     PostgreSQL schema (alembic)
scripts/        run_demo, create_demo_sample, compare_baselines, select_bdd100k_subset
deploy/zcloud/  t022.service, nginx-t022.conf
tests/          34 test files + perf (Locust)
docs/           demo, pilot runbook, baseline report, UI changelog
```

## Documentation

- [`PROJECT_REQUIREMENTS.md`](./PROJECT_REQUIREMENTS.md) — `FR-00`…`FR-11` spec, NFRs, pilot plan.
- [`PRODUCT.md`](./PRODUCT.md) · [`DESIGN.md`](./DESIGN.md) — product brief and UI design system.
- [`docs/DEMO_SCRIPT_4MIN.md`](./docs/DEMO_SCRIPT_4MIN.md) — four-minute demo script.
- [`docs/BDD100K_PILOT_RUNBOOK.md`](./docs/BDD100K_PILOT_RUNBOOK.md) — 300-image pilot and report generation.
- [`docs/HERMES_AGENT_GUIDE.md`](./docs/HERMES_AGENT_GUIDE.md) — MCP server + `t022-autoqc` skill setup.

## Deployment

- **PostgreSQL:** set `DATABASE_URL`, then `python -m alembic upgrade head` (10 tables).
- **Render:** [`render.yaml`](./render.yaml) — health check `/api/config`, `ORCA_UPLOAD_ONLY=1`.
- **ZCloud VPS:** [`DEPLOYMENT_ZCLOUD.md`](./DEPLOYMENT_ZCLOUD.md) — systemd, nginx, secrets in `/etc/t022/t022.env`; cutover/rollback in [`DEPLOYMENT.md`](./DEPLOYMENT.md).

## Limits

- No AI model training; "repair preview" is view-only — the real fix happens in CVAT.
- `COCO` and `FR-11` are `P2`; the `Consistency` tab is not wired to the backend yet.
- The BDD100K pilot derives BBox from polygons (proxy), so it cannot conclude BBox recall or box–mask drift.
