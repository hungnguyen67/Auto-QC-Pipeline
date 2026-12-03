# ORCA Web IDE (Standalone FastAPI + HTML5 Workbench) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Streamlit with a standalone **ORCA IDE-style Web Application** (`FastAPI` backend in `app/orca_server.py` + zero-build modular `HTML5 / CSS / ES6` workbench in `app/web/`) featuring docked IDE panels, activity bar, interactive pan/zoom OpenCV overlay viewport, keyboard-navigable Problems drawer, right-hand Inspector, Analytics/Consistency views, and 100% feature parity across Profiles A, B, and C.

**Architecture:** `app/orca_server.py` exposes a lightweight FastAPI REST service directly over `src/qc_engine` (`load_config`, `CVATXMLParser`, `BDD100KParser`, `normalize_frames`, `run_qc`, `write_reports`, `draw_overlay`) with an in-memory LRU session cache and serves `app/web/` static assets. `app/web/` implements a full-viewport (`100vh × 100vw`) ORCA IDE workbench using `ui-ux-pro-max` Dark Mode OLED tokens (`#090D16`, `#0F172A`, `#151E2E`), `IBM Plex Sans` + `JetBrains Mono`, and inline SVG icons without requiring Node/npm build scripts.

**Tech Stack:** Python 3.10+, FastAPI >= 0.110, Uvicorn >= 0.30, `python-multipart`, OpenCV (`cv2`), NumPy, Pandas, Vanilla HTML5 / CSS Custom Properties / ES2022 Modules, Pytest + `httpx` (`TestClient`).

**Spec:** `ui-ux-pro-max` Design System (`ORCA AutoQC Workbench`, Density 9/10, Dark Mode OLED), `PROJECT_REQUIREMENTS.md` (`FR-08`, `FR-10`), `huong-di-t022-auto-qc.html`.

## Global Constraints

- **Read-only invariance:** Never modify raw images, uploaded/local XML or JSON annotation files, or `configs/qc_config.yaml`; only `reports/reviewed_warnings.json` may be written when acknowledging `WARNING` items.
- **100% feature parity & zero duplicated QC logic:** Support all 3 profiles (`cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k`), both formats (`cvat_xml`, `bdd100k` + optional `ins_seg_dir`), threshold sliders (`tolerance_px`, `min_width_px`, `iou_error_threshold`, `warn_ratio_hold`), Gate (`REWORK` / `HOLD` / `RELEASE`), `WARNING` review (`HOLD -> RELEASE`), OpenCV overlay (`All Labels`, `Zoom Crop`, `Repair Preview`), single/frame CVAT Issue copy, Error Distribution charts, Class Consistency table, and `errors.csv` / `errors.json` downloads — all powered by `src/qc_engine`.
- **UI/UX Pro Max & ORCA IDE fidelity:** Full-viewport IDE chrome (Top Command/Gate Bar, Left Activity Rail, Left Explorer/Config Sidebar, Center Viewport + Bottom Problems Split, Right Inspector Drawer, Bottom Status Bar); zero emoji icons (100% inline Lucide SVGs); `IBM Plex Sans` + `JetBrains Mono`; `>= 4.5:1` contrast; visible `:focus-visible` rings; `prefers-reduced-motion` respected.
- **No Node/npm build step:** PowerShell `ExecutionPolicy` blocks `.ps1` wrappers on Windows; frontend assets must run natively in modern browsers from FastAPI static routes (`http://localhost:8000`).

## Review Focus

- **Custom upload with untouched default `images_dir`:** When a user uploads a custom `.xml`/`.json` while `images_dir` still equals `tests/fixtures/demo_sample/images`, `/api/run` must detect this and return an `images_dir_warning` banner instead of silently confusing the user with false `Image file not found` errors.
- **XSS safety in custom DOM rendering:** Every dynamic string from XML/JSON (`frame_id`, `annotation_id`, `class_name`, `message`, `guideline_ref`) must be inserted via `textContent` or an explicit `escapeHtml()` helper — never raw `innerHTML`.
- **0-error `RELEASE` & empty filter states:** When a run produces `0` findings (or filters match `0` rows), the Problems table, Viewport (showing clean frames from `frame_list`), and Inspector must render clean empty states without JS `TypeError`s, while still allowing `errors.csv` / `errors.json` export.
- **Bounded memory in session cache:** Keep at most `MAX_SESSIONS = 16` cached runs in `app/orca_server.py` (`collections.OrderedDict`) so repeated slider runs never leak RAM.
- **Out-of-range `error_index` or unknown `session_id`:** `/api/overlay` and `/api/export` must return clean `404` JSON responses rather than unhandled `IndexError`/`KeyError` `500`s.

---

### Task 1: FastAPI Backend & `qc_engine` REST API (`app/orca_server.py`)

**Files:**
- Modify: `requirements.txt` (add `fastapi>=0.110`, `uvicorn>=0.30`, `python-multipart>=0.0.9`, `httpx>=0.27`)
- Create: `app/__init__.py`
- Create: `app/orca_server.py`
- Create: `tests/test_orca_server.py`

**Interfaces:**
- Consumes: `load_config`, `QCConfig`, `CVATXMLParser`, `BDD100KParser`, `normalize_frames`, `run_qc`, `write_reports`, `draw_overlay` (`src/qc_engine`).
- Produces: FastAPI `app` instance with endpoints:
  - `GET /api/config` -> `{profiles: list[str], formats: ["cvat_xml", "bdd100k"], defaults: {...}, demo_available: bool, default_demo_images_dir: str}`
  - `POST /api/run` (`Form` + optional `UploadFile`) -> `{session_id: str, profile: str, dataset_format: str, config_sha256: str, gate_decision: str, summary: dict, errors: list[dict], frame_list: list[dict], consistency_stats: list[dict], reviewed_warnings: dict, images_dir_warning: Optional[str]}`
  - `GET /api/overlay/{session_id}` (query: `error_index: Optional[int] = None`, `frame_id: Optional[str] = None`, `show_all: bool = True`, `zoom_crop: bool = False`, `show_repair: bool = True`) -> `Response(content=png_bytes, media_type="image/png")`
  - `POST /api/reviewed` (JSON `{session_id, frame_id, annotation_id, error_type, acknowledged: bool, reason: str}`) -> `{gate_decision: str, error_count: int, unreviewed_warning_count: int, unreviewed_warning_frames: int, warn_ratio: float, reviewed_warnings: dict}`
  - `GET /api/export/{session_id}/errors.csv` & `GET /api/export/{session_id}/errors.json` -> exact `write_reports` downloads.

- [ ] **Step 1: Write failing API tests in `tests/test_orca_server.py`**

Write `TestClient` tests covering:
1. `test_get_config_returns_three_profiles_and_defaults`
2. `test_post_run_demo_sample_profile_a_and_overlay_png`: runs built-in demo sample, verifies `gate_decision == "REWORK"`, fetches `/api/overlay/{session_id}?error_index=0&zoom_crop=true` and verifies PNG magic bytes `\x89PNG\r\n\x1a\n`.
3. `test_post_run_profile_b_semseg_and_profile_c_bdd100k`: uploads synthetic `cvat_semantic_seg` XML and `bdd100k` JSON, verifying findings, `consistency_stats` (non-null/safe numeric `median_area_px2`), and `images_dir_warning` when default `demo_sample/images` is left unchanged on custom upload.
4. `test_post_reviewed_transitions_hold_to_release_and_exports_csv_json`: runs a `WARNING`-only XML -> `HOLD`, posts `/api/reviewed` (`acknowledged=True`) -> `RELEASE`, and verifies `/api/export/{session_id}/errors.csv` (`UTF-8-SIG` BOM) and `errors.json` (`schema_version == "1.0.0"`).
5. `test_unknown_session_and_out_of_range_index_return_404`: asserts `404` status codes.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_orca_server.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.orca_server'`.

- [ ] **Step 3: Implement `app/orca_server.py` and update `requirements.txt`**

Implement the FastAPI app, bounded `OrderedDict` LRU cache (`MAX_SESSIONS = 16`), OpenCV RGB->BGR->PNG encoding (`cv2.imencode(".png", ...)`), clean-frame fallback preview when `error_index` is omitted, `reports/reviewed_warnings.json` persistence, and static file mounting for `app/web` (if directory exists) + `if __name__ == "__main__": uvicorn.run(...)`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_orca_server.py -v`
Expected: PASS (5/5 tests green).

- [ ] **Step 5: Commit**

```bash
git add requirements.txt app/__init__.py app/orca_server.py tests/test_orca_server.py
git commit -m "feat(server): add FastAPI ORCA backend over qc_engine with PNG overlay and session cache"
```

---

### Task 2: ORCA IDE Workbench HTML Shell & OLED Stylesheet (`app/web/index.html`, `app/web/styles.css`)

**Files:**
- Create: `app/web/index.html`
- Create: `app/web/styles.css`
- Create: `tests/test_orca_ui_assets.py`

**Interfaces:**
- Consumes: Static mount at `/` and `/static/*` from `app/orca_server.py`.
- Produces: Full-viewport ORCA IDE DOM structure with stable IDs/data-attributes consumed by `app/web/app.js`:
  - Top Command Bar (`#gate-badge`, `#telemetry-strip`, `#btn-run-qc`, `#btn-export-csv`, `#btn-export-json`)
  - Left Activity Bar (`[data-view="workbench" | "analytics" | "consistency"]`, `#btn-toggle-sidebar`)
  - Left Explorer/Config Sidebar (`#select-profile`, `#select-format`, `#input-file`, `#btn-use-demo`, `#input-images-dir`, `#field-ins-seg-dir`, `#input-ins-seg-dir`, threshold sliders `#slider-tol`, `#slider-min-w`, `#slider-dup-iou`, `#slider-warn-hold`)
  - Center Workbench (`#viewport-tabs`, `#toggle-show-all`, `#toggle-zoom-crop`, `#toggle-show-repair`, `#btn-zoom-reset`, `#viewport-canvas-wrap`, `#overlay-img`, `#problems-list`, `#filter-severity`, `#filter-category`, `#input-search`)
  - Analytics & Consistency Views (`#view-analytics`, `#chart-by-type`, `#chart-by-class`, `#view-consistency`, `#consistency-tbody`)
  - Right Inspector (`#inspector-content`, `#warning-review-box`, `#input-review-reason`, `#btn-ack-warning`, `#issue-copy-mode`, `#issue-code-box`, `#btn-copy-issue`)
  - Bottom Status Bar (`#status-profile`, `#status-sha`, `#status-coords`, `#status-problem-pos`).

- [ ] **Step 1: Write failing asset & accessibility structure tests in `tests/test_orca_ui_assets.py`**

Write tests verifying:
1. `GET /` via `TestClient(app)` returns `200 OK` with `text/html` containing all required ORCA IDE landmark IDs.
2. Zero emoji characters exist in `app/web/index.html` and `app/web/styles.css` (all icons are inline `<svg>`).
3. `app/web/styles.css` defines the OLED Dark tokens (`--orca-bg-void: #090D16`, `--orca-bg-editor: #0F172A`, `--orca-bg-panel: #151E2E`), `IBM Plex Sans` & `JetBrains Mono`, `:focus-visible`, and `@media (prefers-reduced-motion: reduce)`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_orca_ui_assets.py -v`
Expected: FAIL (`404` on `GET /` or missing files).

- [ ] **Step 3: Build `app/web/index.html` and `app/web/styles.css`**

Implement the desktop-class ORCA IDE shell (`100vh × 100vw`, CSS Grid workbench with collapsible left sidebar, split center viewport + bottom docked Problems table, right Inspector drawer, crisp `1px solid #283548` pane borders, semantic Gate pills, custom range sliders, and toast container).

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_orca_ui_assets.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/web/index.html app/web/styles.css tests/test_orca_ui_assets.py
git commit -m "feat(ui): build ORCA IDE HTML5 workbench shell and Dark Mode OLED stylesheet"
```

---

### Task 3: Interactive ORCA Workbench Client, Pan/Zoom Viewport & Documentation (`app/web/app.js`, `docs/DEMO_GUIDE.md`)

**Files:**
- Create: `app/web/app.js`
- Modify: `tests/test_orca_ui_assets.py`
- Modify: `docs/DEMO_GUIDE.md`

**Interfaces:**
- Consumes: REST endpoints from Task 1 (`/api/config`, `/api/run`, `/api/overlay/{session_id}`, `/api/reviewed`, `/api/export/{session_id}/*`) and DOM IDs from Task 2.
- Produces: Complete interactive ORCA IDE frontend + updated Vietnamese user guide `docs/DEMO_GUIDE.md`.

- [ ] **Step 1: Add client & E2E verification tests in `tests/test_orca_ui_assets.py`**

Add tests checking:
1. `GET /static/app.js` returns `200 OK`, contains `escapeHtml`, binds all 5 API routes (`/api/config`, `/api/run`, `/api/overlay/`, `/api/reviewed`, `/api/export/`), implements keyboard shortcuts (`ArrowDown`, `ArrowUp`), and contains zero emoji characters.
2. Full regression run across the entire repository (`pytest -q`) passes 100%.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_orca_ui_assets.py -v`
Expected: FAIL (`app.js` does not exist yet).

- [ ] **Step 3: Implement `app/web/app.js` and update `docs/DEMO_GUIDE.md`**

1. In `app/web/app.js`:
   - Boot sequence: fetch `/api/config`, populate profiles/formats/sliders, and auto-run the built-in demo sample on initial load.
   - Safe DOM rendering (`escapeHtml` / `textContent` everywhere).
   - Problems table filtering (`severity`, `qc_category`, search query), click selection, and keyboard navigation (`↑`/`↓` when not typing in an input, `Z` zoom crop, `R` repair preview, `A` all labels, `Ctrl+Enter` run QC).
   - Mouse-wheel zoom (`0.5x`–`5x`) + drag-to-pan on `#viewport-canvas-wrap` + `Reset View` button.
   - Inspector pane: live `WARNING` acknowledge/unacknowledge calling `POST /api/reviewed` (updating Gate badge `HOLD <-> RELEASE` immediately), `Selected Problem` vs `Whole Frame` CVAT Issue builder + `navigator.clipboard.writeText` with toast feedback.
   - Pure CSS/SVG horizontal bar charts in `Analytics` view (`by_error_type` & `by_class`) and formatted `Consistency` table (`class_name`, `count`, `median_area_px2`, `occluded_rate`, `truncated_rate`).
2. Update `docs/DEMO_GUIDE.md` (in Vietnamese) with the new launch command (`python -m uvicorn app.orca_server:app --port 8000` / `python app/orca_server.py`, URL `http://localhost:8000`), ORCA IDE layout walkthrough, and keyboard shortcuts.

- [ ] **Step 4: Run full test suite**

Run: `pytest -v`
Expected: All unit, parser, rule, E2E, and ORCA server/UI tests PASS with pristine output.

- [ ] **Step 5: Commit**

```bash
git add app/web/app.js tests/test_orca_ui_assets.py docs/DEMO_GUIDE.md
git commit -m "feat(ui): implement ORCA IDE interactive client, pan/zoom viewport, and Vietnamese guide"
```
