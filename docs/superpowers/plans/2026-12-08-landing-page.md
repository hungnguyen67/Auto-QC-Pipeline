# T022 Auto-QC Landing Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a dedicated, non-generic **T022 Auto-QC Landing Page** served at `GET /landing` on branch `feat/landing-page`, styled with `DESIGN.md` (Cartographic Survey Map Plate + OLED Dark toggle), `ui-ux-pro-max` developer-tool typography (`IBM Plex Sans` + `JetBrains Mono`), and `ui-styling` component/accessibility discipline, with a direct CTA linking into the live Web App (`/`).

**Architecture:** `app/orca_server.py` adds `GET /landing` serving `app/web/landing.html` (leaving `GET /` untouched for the Web App so all 138 existing tests remain green). `app/web/landing.html`, `app/web/landing.css`, and `app/web/landing.js` implement an editorial technical landing page featuring a live interactive dark-stage defect-layer inspector in the hero (`BBOX_OUT_OF_BOUNDS`, `POLYGON_SELF_INTERSECTION`, `MASK_BBOX_MISMATCH`), the 3-step Read-Only workflow, the 3-Profile matrix (`Profile A / B / C`), and 3-state Gate reference (`REWORK / HOLD / RELEASE`).

**Tech Stack:** FastAPI (`app/orca_server.py`), Vanilla HTML5 + CSS3 + ES6 Modules (`app/web/landing.*`), `IBM Plex Sans` & `JetBrains Mono`, `pytest` + `TestClient`.

**Spec:** `DESIGN.md`, `PRODUCT.md`, `ui-ux-pro-max` design system output (zero emojis, inline SVG icons, `4.5:1` contrast, `:focus-visible`, `prefers-reduced-motion`, responsive `375px`–`1440px`).

## Global Constraints

- **Isolated branch:** All commits happen on `feat/landing-page`; `main` is never modified.
- **Zero broken routes:** `GET /` continues to serve `app/web/index.html` and pass `tests/test_orca_ui_assets.py` untouched.
- **Anti-template discipline:** Zero generic SaaS fluff (no fake customer logos, no fabricated metrics, no purple/indigo neon gradients, no emoji characters anywhere in HTML/CSS/JS).
- **Accessibility & responsiveness:** Semantic landmarks (`<header>`, `<main>`, `<section>`, `<footer>`), `:focus-visible` outlines, `prefers-reduced-motion: reduce` support, `cursor: pointer` on interactive controls, and clean layout across `375px`, `768px`, `1024px`, and `1440px`.

## Review Focus

- **Missing `landing.html` fallback:** If `app/web/landing.html` is absent, `GET /landing` must return `404` JSON cleanly instead of raising a `500` server error.
- **XSS / Dynamic text safety:** `landing.js` updates DOM using `textContent` and `setAttribute` only (no unsafe `innerHTML` with untrusted input).
- **Zero emoji leakage:** Automated regex check in `tests/test_landing_page.py` must verify zero emojis across `landing.html`, `landing.css`, and `landing.js`.
- **Keyboard & reduced-motion support:** Hero defect-layer tabs support click + `aria-selected`, and animations/transitions disable cleanly under `prefers-reduced-motion: reduce`.

---

### Task 1: Backend `/landing` Route & Landing Page Test Suite (`app/orca_server.py`, `tests/test_landing_page.py`)

**Files:**
- Modify: `app/orca_server.py` (around `serve_index`, lines 371–378)
- Create: `tests/test_landing_page.py`

**Interfaces:**
- Consumes: `WEB_DIR = ROOT / "app" / "web"` in `app/orca_server.py`.
- Produces:
  - `GET /landing` -> `FileResponse(WEB_DIR / "landing.html")` or `JSONResponse({"detail": "Landing page not found"}, status_code=404)`.
  - `tests/test_landing_page.py` verifying HTTP `200`, required semantic landmarks, `href="/"` CTA, CSS/JS static links, `DESIGN.md` tokens, `:focus-visible`, `prefers-reduced-motion`, and zero emojis.

- [ ] **Step 1: Write failing tests in `tests/test_landing_page.py`**

Tests:
1. `test_landing_route_serves_html_with_landmarks`: `GET /landing` returns `200`, `text/html`, contains `<header`, `<main`, `<footer`, `href="/"`, `/static/landing.css`, `/static/landing.js`, `IBM+Plex+Sans`, `JetBrains+Mono`, and inline `<svg`.
2. `test_landing_css_and_js_served_and_accessible`: `/static/landing.css` contains `#F4F3EE`, `#1E3A5F`, `:focus-visible`, `prefers-reduced-motion: reduce`, `cursor: pointer`; `/static/landing.js` returns `200`.
3. `test_landing_assets_have_zero_emojis`: regex check across `landing.html`, `landing.css`, `landing.js`.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_landing_page.py -v`
Expected: FAIL (`404` on `/landing` and missing `landing.html`).

- [ ] **Step 3: Add `GET /landing` endpoint in `app/orca_server.py`**

Add `serve_landing() -> Response` right below `serve_index()`.

- [ ] **Step 4: Verify `app/orca_server.py` syntax**

Run: `python -m py_compile app/orca_server.py`
Expected: exit code `0`.

- [ ] **Step 5: Commit Task 1**

```bash
git add app/orca_server.py tests/test_landing_page.py
git commit -m "feat(landing): add /landing route and landing page test suite"
```

---

### Task 2: Cartographic Survey Landing Page Markup & Styling (`app/web/landing.html`, `app/web/landing.css`)

**Files:**
- Create: `app/web/landing.html`
- Create: `app/web/landing.css`

**Interfaces:**
- Consumes: `DESIGN.md` tokens (`--survey-ground: #F4F3EE`, `--survey-plate: #FFFFFF`, `--survey-accent: #1E3A5F`, `--stage-dark: #10151F`, `--sig-error: #B42318`, `--sig-warn: #B45309`, `--sig-pass: #15803D`) + Dark Mode tokens (`#090D16`, `#0F172A`, `#151E2E`, `#3B82F6`).
- Produces:
  - `app/web/landing.html` with 5 sections: sticky header, split hero with interactive dark-stage SVG road-scene defect preview (`#stage-layer-tabs`, `#hero-stage-svg`), 3-step Read-Only workflow, 3-Profile + 8-Rule matrix (`FR-00`..`FR-07`), and 3-State Gate footer (`REWORK` / `HOLD` / `RELEASE`) with CTA `href="/"`.
  - `app/web/landing.css` with crisp hairline borders, responsive breakpoints (`1024px`, `768px`, `375px`), `:focus-visible`, and `prefers-reduced-motion: reduce`.

- [ ] **Step 1: Create `app/web/landing.html` with semantic structure and zero emojis**
- [ ] **Step 2: Create `app/web/landing.css` with `DESIGN.md` tokens, Light/Dark theme support, and responsive grid**
- [ ] **Step 3: Commit Task 2**

```bash
git add app/web/landing.html app/web/landing.css
git commit -m "feat(landing): design editorial survey landing page HTML and CSS"
```

---

### Task 3: Interactive Hero Defect Inspector & Theme Persistence (`app/web/landing.js`)

**Files:**
- Create: `app/web/landing.js`

**Interfaces:**
- Consumes: DOM IDs in `app/web/landing.html` (`#btn-theme-toggle`, `#stage-layer-tabs`, `#stage-rule-code`, `#stage-gate-pill`, `#stage-metrics-line`, `#hero-stage-svg` layers).
- Produces:
  - Interactive defect-layer switching (`oob` -> `BBOX_OUT_OF_BOUNDS` `REWORK`, `bowtie` -> `POLYGON_SELF_INTERSECTION` `REWORK`, `trunc` -> `TRUNCATED_BOUNDARY_MISMATCH` `HOLD`) updating the SVG overlay highlight, rule code, and gate pill cleanly via `textContent`.
  - Light/Dark theme toggle (`data-theme`) persisted in `localStorage` under `t022_landing_theme`.

- [ ] **Step 1: Create `app/web/landing.js` (zero emojis, `textContent`-safe)**
- [ ] **Step 2: Run `pytest tests/test_landing_page.py -v` and full `pytest -q`**

Expected: All tests PASS (138 existing + 3 new landing tests = 141 passed).

- [ ] **Step 3: Commit Task 3**

```bash
git add app/web/landing.js
git commit -m "feat(landing): add interactive defect-layer preview and theme toggle"
```
