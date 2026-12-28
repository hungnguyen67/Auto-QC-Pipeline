# Interfaces

[← Back to the README](../README.md)

One engine, three front doors: the Web IDE, a CLI for CI, and an MCP server for agents.

## CLI

```bash
export PYTHONPATH=src          # PowerShell: $env:PYTHONPATH = "src"
python -m qc_engine.cli \
  --input annotations.xml --images images/ \
  --format cvat_xml --profile cvat_bbox_polygon_polyline \
  --out reports/
echo $?                        # 0 RELEASE · 10 HOLD · 20 REWORK · 1 RUNTIME_ERROR
```

| Flag | Meaning |
| :--- | :--- |
| `--input` | annotation file (CVAT XML or BDD100K JSON) |
| `--images` | image directory, used for dimension and overlay work |
| `--format` | `cvat_xml` \| `bdd100k` — COCO is `P2` and has no parser yet |
| `--ins-seg-dir` | BDD100K bitmask directory, for `MASK_BBOX_MISALIGNED` |
| `--profile` | `cvat_bbox_polygon_polyline` \| `cvat_semantic_seg` \| `bdd100k` \| `bdd100k_ins_seg_pilot` |
| `--config` | alternative YAML instead of `configs/qc_config.yaml` |
| `--out` | report directory: `errors.csv`, `errors.json`, overlays |
| `--reviewed` | recompute the gate after sign-offs in `reviewed_warnings.json` |

Reports are deterministic: same input, same bytes. `errors.csv` is UTF-8-SIG so Excel opens it
without a BOM argument.

## HTTP API

The FastAPI app (`app/orca_server.py`) serves the UI and this JSON surface. It is unversioned and
meant for the bundled front end, not as a public contract.

**Scan**
`GET /api/config` · `GET /api/presets` · `POST /api/run` · `GET /api/run-jobs/{job_id}` ·
`GET /api/session/{session_id}` · `GET /api/overlay/{session_id}` · `POST /api/reviewed` ·
`GET /api/export/{session_id}/errors.csv` · `GET /api/export/{session_id}/errors.json`

**Guideline**
`GET /api/guideline/template` (Vietnamese DOCX form) · `POST /api/guideline/preview` (parse a
`.md` / `.docx` / `.pdf` guideline, show the YAML thresholds before you accept them)

**CVAT**
`POST /api/cvat/test` · `POST /api/cvat/jobs` · `POST /api/cvat/pull` — connection check, job list,
pull annotations for a dry run. Nothing is ever written back to CVAT.

**Cases and precedents**
`POST /api/cases` · `GET /api/cases` · `POST /api/cases/{case_id}/ruling` ·
`POST /api/cases/{case_id}/messages` · `GET /api/cases/{case_id}/messages` · `GET /api/precedents`

**Metrics and Copilot**
`GET /api/process-metrics` · `GET /api/hermes/status` · `POST /api/hermes/draft-ruling` ·
`POST /api/hermes/coach-fix`

`/api/run` accepts a job and returns a `job_id`; poll `/api/run-jobs/{job_id}` for progress, then
read `/api/session/{session_id}`. With `ORCA_UPLOAD_ONLY=1` the server stops accepting server-side
directory paths and disables the CVAT routes (override with `ORCA_ALLOW_CVAT=1`) — that is the mode
the Render deployment runs in.

## MCP server

`src/qc_engine/mcp_server.py` speaks the Model Context Protocol over stdio and exposes four tools:

- `t022_list_profiles` — profiles, presets and thresholds the sandbox can see
- `t022_run_qc` — run the engine on a path inside the allowed roots
- `t022_inspect_finding` — one finding, formatted as a CVAT-ready issue
- `t022_acknowledge_warning` — sign off a `WARNING`, atomically rewriting `reviewed_warnings.json`

Paths are sandboxed to the repository (plus any root passed explicitly), and nothing outside those
roots is readable. Agent setup and the `t022-autoqc` skill live in
[`HERMES_AGENT_GUIDE.md`](HERMES_AGENT_GUIDE.md) and `integrations/hermes/t022-autoqc/SKILL.md`.

## Copilot

The in-app Copilot calls `HERMES_LLM_*` when configured and degrades to deterministic,
template-based answers when it is not — no run ever depends on a model being reachable.
