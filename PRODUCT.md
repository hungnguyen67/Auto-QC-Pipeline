# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary user:** Data Annotators working on CVAT (`cohort-5a`) right before clicking *Finish the job*, who need a fast local pre-submission check to catch structural, geometric, taxonomy, and attribute defects and fix them in CVAT before review.
- **Secondary users:** Independent Reviewers and Mentors verifying batch quality, reviewing flagged `WARNING` cases, and running UAT presets (`private/mentor_test/`).

## Product Purpose

**T022 Auto-QC** is a local, rule-based pre-submission quality control web application (`app/web/` served by `app/orca_server.py`) for 2D Bounding Box and Segmentation annotations (CVAT XML 1.1 and BDD100K + `10K ins_seg`). It eliminates avoidable `rejected` review loops caused by technical defects that are easy to miss by eye (out-of-bounds boxes, tiny click noise, duplicate boxes, missing attributes, self-intersecting polygons, mask–box misalignment, semantic segmentation overlaps/gaps), freeing human reviewers to focus on semantic accuracy.

Success means annotators can scan a batch in seconds, jump straight to each defect with visual overlays and copyable CVAT Issue payloads, sign off valid warnings without altering source files, and reach a clear `RELEASE` gate before submission.

## Positioning

"Machines check rules, humans check meaning": deterministic, 100% reproducible, read-only rule-based pre-flight verification built specifically around the CVAT `cohort-5a` job lifecycle and BDD100K guidelines — with zero AI model training in MVP and zero mutation of raw annotation files.

## Operating Context

- **Environment:** Desktop-first web application (`http://127.0.0.1:8000`, launched via `python scripts/run_demo.py`) used alongside CVAT on desktop monitors to inspect `1280 × 720` street-scene images with dense bounding boxes, polygons, polylines, and masks.
- **Workflow:** Export CVAT XML / load BDD100K or select a 1-click Demo/Mentor Preset → run QC against `configs/qc_config.yaml` → inspect `REWORK` / `HOLD` / `RELEASE` Gate decision and findings list → view frame overlay, zoom/fit, and repair preview → copy Issue payload or acknowledge valid warnings (`reports/reviewed_warnings.json`) → fix manually in CVAT and re-scan until `RELEASE`.
- **Language:** Vietnamese + technical English QC/CVAT terminology (rule codes, severity levels, Gate states).

## Capabilities and Constraints

- **Official web surface:** `app/web/` (`index.html`, `app.js`, `styles.css`) backed by FastAPI (`app/orca_server.py`) and `src/qc_engine/`.
- **Strict Read-Only invariance:** Never modifies input images or annotation files and never uploads annotations back to CVAT (`cohort-5a` Rule #6). Warning acknowledgements are stored separately in `reports/reviewed_warnings.json`.
- **3-State Release Gate:** `REWORK` (`>= 1 ERROR`), `HOLD` (`0 ERROR` and unreviewed warning frame ratio `>= 10%`), `RELEASE` (ready to submit).
- **Config-driven rules:** All thresholds, profiles (`cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k`), color maps, and required attributes come from `configs/qc_config.yaml`.
- **Path sandboxing:** Server-side directory access is restricted to `tests/fixtures/` and `private/`, with optional `ORCA_UPLOAD_ONLY=1` deployment mode.

## Evidence on Hand

- **Independent Mentor UAT datasets:** `private/mentor_test/` (9 real `1280 × 720` images across 3 profiles with ground-truth `MANIFEST_BAO_CAO.csv` files and `HUONG_DAN_MENTOR_TEST.md`).
- **Built-in demo fixture:** `tests/fixtures/demo_sample/`.
- **Demo Day walkthrough:** `docs/DEMO_SCRIPT_4MIN.md`.
- **Automated test suite:** `tests/` (unit, API, UI asset, and real-scenario E2E tests).

## Product Principles

1. **Read-Only by default:** Inspection, repair preview, and warning sign-off never mutate raw annotation data.
2. **Evidence over ambiguity:** Every finding links directly to its exact `frame_id`, `annotation_id`, rule code, severity, measured metrics, and visual overlay.
3. **Zero false-alarm fatigue:** Respect per-class thresholds, `occluded` / `z_order` context, and dual small/large-object criteria so annotators trust every `ERROR`.
4. **Fast desktop triage:** Keep the Gate status, findings list, and high-resolution `1280 × 720` image overlay immediately scannable so a batch can be triaged in minutes.
