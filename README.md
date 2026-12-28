<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg?v=2">
  <source media="(prefers-color-scheme: light)" srcset="docs/banner-light.svg?v=2">
  <img src="docs/banner-dark.svg?v=2" alt="T022 Auto-QC — pre-submission quality control for 2D labels" width="100%">
</picture>

<h3>Catch label errors before submission — no model training, no writes to source data.</h3>

<p>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-0B0E14?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-web%20app-0B0E14?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="pytest" src="https://img.shields.io/badge/pytest-34%20modules-0B0E14?style=flat-square">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-optional-0B0E14?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="Read-only" src="https://img.shields.io/badge/read--only-100%25-1A7F37?style=flat-square">
</p>

<p><code>N2-04A</code> · team <code>T022</code> · <b>Rule-Based · Read-Only · Deterministic</b></p>

</div>

---

Scans **CVAT XML 1.1** and **BDD100K** (`det_20`, `poly2d`, `10K ins_seg`) with a deterministic rule
set, then returns **one** gate decision with per-issue evidence.

- **Catches what eyes miss** — boxes a few pixels out of bounds, 1–2 px click noise, duplicate boxes in
  the same class, missing `occluded` / `truncated`, self-intersecting polygons, masks misaligned with
  boxes, cross-class overlap, unlabelled segmentation pixels.
- **Ships evidence, not opinions** — `errors.csv` / `errors.json` carry `frame_id`, `annotation_id`,
  `metrics` and `guideline_ref`; a 1280×720 overlay circles the exact region at fault.
- **Three front doors, one engine** — a Web IDE with three roles, a CLI for CI, an MCP server for the
  Hermes Agent.
- **Strictly read-only** — never edits images or labels, never pushes annotations back to CVAT;
  warning sign-offs stay in `reports/reviewed_warnings.json`.

## The gate

- `0` **RELEASE** — no `ERROR`, unapproved `WARNING` below 10% of frames
- `10` **HOLD** — no `ERROR`, but unapproved `WARNING` at or above 10%
- `20` **REWORK** — at least one `ERROR` survives
- `1` **RUNTIME_ERROR** — bad arguments or unreadable input

Thresholds (minimum box 8×8 px, duplicate IoU 0.90, mask–box drift above 12 px), the 25 finding codes
and the triage lanes are in [docs/gate.md](docs/gate.md).

## Quickstart

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1   # Linux/macOS: python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_demo.py                          # http://127.0.0.1:8000
```

In the app: pick role **QC** → **Datasets & Presets** → **Upload my data** → drop a ZIP/XML (a sample
set ships in `tests/fixtures/demo_sample/`) → **RUN QC**. PostgreSQL is optional — without
`DATABASE_URL` everything is stored as local JSON. Install, presets, tests and the database steps:
[docs/setup.md](docs/setup.md).

## Interface

Overview after a scan: gate, error density, and the distribution across rules.

![QC overview](./docs/images/qc-overview.png)

Issue inspection: an overlay around the faulty region, the metrics behind it, and an Issue payload you
can paste straight into CVAT.

![Issue inspector](./docs/images/qc-inspector.png)

- `/?role=QC` — scan batches/frames, read the gate, inspect overlays, approve `WARNING`, escalate hard cases.
- `/?role=Annotation` — receive `SELF_FIX`, copy coordinates and the CVAT Issue payload, dry-run a CVAT job.
- `/?role=Lead` — adjudication inbox, precedent lookup, `VALID` / `INVALID` / `NEEDS_CHANGE` verdicts.

Bilingual EN/VI, Light/OLED Dark. The in-app Copilot uses `HERMES_LLM_*` and falls back to
deterministic answers when no model is configured. CLI, HTTP routes and MCP tools:
[docs/cli-api.md](docs/cli-api.md).

## Accuracy

On 31 real frames, machine output against a manual checklist
([report](docs/BASELINE_VS_T022_REPORT.md)): precision **95.65%**, recall **88.00%**, F1 **91.67%**,
engine latency **2.87 ms/frame**. End-to-end QC time with review drops from **3120 s to 930 s**
(**3.35×**), and the baseline's own recall is 76.00% — the engine finds what the checklist missed.

```bash
pytest      # 34 modules: rules, parsers, API, UI assets, E2E, DB, MCP
```

## Structure

```text
app/            FastAPI (orca_server.py), db/, web/ (index, app.js, role-workspaces, landing)
src/qc_engine/  engine, parsers/, rules/, reporter, cli, mcp_server, hermes_copilot
configs/        qc_config.yaml, triage.yaml, baseline_protocol.yaml
migrations/     PostgreSQL schema (alembic)
scripts/        run_demo, prepare_render_benchmark, compare_baselines, select_bdd100k_subset
deploy/zcloud/  t022.service, nginx-t022.conf
tests/          34 test modules + perf (Locust)
docs/           setup, gate, interfaces, demo, pilot runbook, baseline report
```

## Docs

- [`docs/setup.md`](docs/setup.md) — install, first scan, PostgreSQL, tests
- [`docs/gate.md`](docs/gate.md) — exit codes, thresholds, finding codes, triage
- [`docs/cli-api.md`](docs/cli-api.md) — CLI flags, HTTP surface, MCP tools
- [`PROJECT_REQUIREMENTS.md`](PROJECT_REQUIREMENTS.md) · [`PRODUCT.md`](PRODUCT.md) · [`DESIGN.md`](DESIGN.md)
- [`DEPLOYMENT_ZCLOUD.md`](DEPLOYMENT_ZCLOUD.md) · [`DEPLOYMENT.md`](DEPLOYMENT.md)
- everything else → [`docs/README.md`](docs/README.md)

## Limits

- No AI model training; "repair preview" is view-only — the real fix happens in CVAT.
- `COCO` input and `FR-11` are `P2`; the `Consistency` tab is not wired to the backend yet.
- The BDD100K pilot derives BBox from polygons (proxy), so it cannot conclude BBox recall or
  box–mask drift.
