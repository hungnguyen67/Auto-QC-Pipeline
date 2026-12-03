# Demo-Ready ORCA Web IDE (Hardened + 1-Click Presets + 4-Min Script) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the ORCA Web IDE safe and effortless for both **Mentor evaluation** and **Demo Day**, by adding filesystem path sandboxing (`403` on out-of-root paths), 1-click Demo/Mentor presets (`GET /api/presets` + UI preset selector), a 1-command launcher (`scripts/run_demo.py`), and a 4-minute Vietnamese Demo Day script (`docs/DEMO_SCRIPT_4MIN.md`).

**Architecture:** `app/orca_server.py` enforces `ALLOWED_DATA_ROOTS` (`tests/fixtures` and `private` by default, or `ORCA_UPLOAD_ONLY=1` to disable server-side directory paths completely) and exposes `GET /api/presets` discovering available sample packs without exposing raw filesystem paths to the client. `app/web/index.html` and `app/web/app.js` add a compact **Preset** selector in the Explorer sidebar so switching between Profile A, B, and C takes one click. `scripts/run_demo.py` starts Uvicorn on `127.0.0.1:8000` and opens the browser.

**Tech Stack:** Python 3.10+, FastAPI, Uvicorn, Vanilla HTML5/CSS/ES6, Pytest + `httpx` (`TestClient`).

**Spec:** `PROJECT_REQUIREMENTS.md` (Section 9.4 4-Minute Demo Script), `huong-di-t022-auto-qc.html`.

## Global Constraints

- **Zero-risk security:** Reject any `images_dir` or `ins_seg_dir` outside `ALLOWED_DATA_ROOTS` (`tests/fixtures`, `private`) with HTTP `403`; when `ORCA_UPLOAD_ONLY=1` is set, disable `images_dir`/`ins_seg_dir` server-side path loading completely.
- **No raw path leakage in `/api/presets`:** Presets are referenced by opaque `id` (`demo_a_sample`, `mentor_profile_a`, `mentor_profile_b`, `mentor_profile_c`), never exposing absolute server paths in the preset response.
- **Read-only invariance:** Never modify raw images or annotation files.
- **Zero emojis in web UI:** Preset UI uses clean text + existing inline SVGs.

## Review Focus

- **Path traversal (`..` / symlink / `C:\Windows`):** Passing `images_dir="C:/Windows"` or `tests/fixtures/../../..` to `POST /api/run` must return HTTP `403` with a clear error message, never `200` or `500`.
- **Missing `private/mentor_test/` in clean CI/git clones:** `/api/presets` must gracefully list only presets whose files exist on disk (`demo_a_sample` always present; `mentor_profile_*` listed only when present).
- **`preset_id` overrides manual file upload cleanly:** Selecting a preset and clicking `Run QC` loads the preset's XML/JSON, `images_dir`, `ins_seg_dir`, `profile`, and `dataset_format` cleanly without needing to type any path.

---

### Task 1: Path Sandboxing & Opaque Demo Presets API (`app/orca_server.py`)

**Files:**
- Modify: `app/orca_server.py`
- Modify: `tests/test_orca_server.py`

**Interfaces:**
- Consumes: `REPO_ROOT / "tests" / "fixtures"`, `REPO_ROOT / "private" / "mentor_test"`.
- Produces:
  - `_validate_allowed_dir(path_str: str) -> Optional[Path]` (raises `HTTPException(403, ...)` if outside `ALLOWED_DATA_ROOTS` or if `ORCA_UPLOAD_ONLY=1`).
  - `GET /api/presets` -> `{"presets": [{"id": str, "label": str, "profile": str, "dataset_format": str, "has_ins_seg": bool}]}`
  - `POST /api/run` extended with optional `preset_id: str = Form("")` so running a preset loads its annotation bytes, `images_dir`, and `ins_seg_dir` server-side.

- [ ] **Step 1: Write failing security & preset tests in `tests/test_orca_server.py`**

Add tests:
1. `test_path_outside_allowed_roots_returns_403`: posting `images_dir="C:/Windows"` or `str(REPO_ROOT.parent)` returns `403`.
2. `test_get_presets_returns_demo_a_sample_without_leaking_paths`: asserts `"demo_a_sample"` is in preset IDs and no `"D:\\"` or `"C:\\"` absolute path appears in `/api/presets` JSON.
3. `test_post_run_with_preset_id_demo_a_sample`: posts `preset_id="demo_a_sample"` and verifies `200 OK`, `gate_decision == "REWORK"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_orca_server.py -v`
Expected: FAIL (`404` on `/api/presets`, `200` instead of `403` on out-of-root `images_dir`).

- [ ] **Step 3: Implement `_validate_allowed_dir`, `GET /api/presets`, and `preset_id` handling in `app/orca_server.py`**

Implement `ALLOWED_DATA_ROOTS = (REPO_ROOT / "tests" / "fixtures", REPO_ROOT / "private")` (using `.resolve().is_relative_to(root.resolve())`), `ORCA_UPLOAD_ONLY` env var support, `_discover_presets()`, `GET /api/presets`, and `preset_id` lookup in `POST /api/run`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_orca_server.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/orca_server.py tests/test_orca_server.py
git commit -m "feat(security): add data-root path sandboxing and 1-click demo presets API"
```

---

### Task 2: 1-Click Preset Selector in ORCA Web IDE (`app/web/index.html`, `app/web/app.js`, `tests/test_orca_ui_assets.py`)

**Files:**
- Modify: `app/web/index.html`
- Modify: `app/web/app.js`
- Modify: `tests/test_orca_ui_assets.py`

**Interfaces:**
- Consumes: `GET /api/presets` and `preset_id` in `POST /api/run`.
- Produces: `#select-preset` dropdown + `#btn-run-preset` in `#sidebar` (auto-syncing `#select-profile` & `#select-format` and running QC in 1 click).

- [ ] **Step 1: Add failing UI asset test in `tests/test_orca_ui_assets.py`**

Assert `#select-preset` is in `app/web/index.html` and `/api/presets` + `preset_id` are in `app/web/app.js` (with zero emoji characters).

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_orca_ui_assets.py -v`
Expected: FAIL.

- [ ] **Step 3: Add `#select-preset` to `app/web/index.html` and wire `/api/presets` in `app/web/app.js`**

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_orca_ui_assets.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add app/web/index.html app/web/app.js tests/test_orca_ui_assets.py
git commit -m "feat(ui): add 1-click demo preset selector to ORCA Web IDE"
```

---

### Task 3: 1-Command Demo Launcher & 4-Minute Demo Script (`scripts/run_demo.py`, `docs/DEMO_SCRIPT_4MIN.md`)

**Files:**
- Create: `scripts/run_demo.py`
- Create: `docs/DEMO_SCRIPT_4MIN.md`

**Requirements:**
1. `scripts/run_demo.py`:
   - Starts `uvicorn.run("app.orca_server:app", host="127.0.0.1", port=8000)` and opens `http://127.0.0.1:8000` in the default browser after a short health-check wait (using `threading.Timer` + `webbrowser.open`).
2. `docs/DEMO_SCRIPT_4MIN.md` (Vietnamese):
   - Exact 4-minute Demo Day script (`0:00–0:30`, `0:30–2:30`, `2:30–3:30`, `3:30–4:00`) using the 1-click presets in the ORCA Web IDE, plus safe sharing instructions for Mentor evaluation.
3. Run full `pytest -q` and commit.
