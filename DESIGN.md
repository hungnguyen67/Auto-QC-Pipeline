---
name: "T022 Auto-QC — Observatory Coordinate Atlas"
description: "Celestial Star Atlas optical metrology design system for deterministic, read-only CVAT and BDD100K pre-submission quality control."
colors:
  atlas-night: "#0A1021"
  atlas-rail: "#070C1A"
  atlas-indigo: "#111B31"
  atlas-indigo-soft: "#0D1629"
  atlas-chart-blue: "#1B2C47"
  atlas-chart-blue-hover: "#24395C"
  atlas-star-amber: "#FF4D2E"
  atlas-star-btn: "#C83217"
  atlas-star-btn-hover: "#AD2811"
  atlas-glow-amber: "#FFB36B"
  atlas-stardust: "#F2F2E9"
  atlas-fog: "#AFC0D9"
  atlas-fog-dim: "#9CB0CE"
  sig-error: "#FF4D2E"
  sig-error-ink: "#FFABA0"
  sig-warn: "#FFB36B"
  sig-warn-ink: "#FFD6AA"
  sig-pass: "#34D399"
  sig-pass-ink: "#A7F3D0"
  sig-mask: "#38BDF8"
  vellum-ground: "#F4F1E8"
  vellum-plate: "#FAF8F2"
  vellum-recessed: "#EDE9DF"
  vellum-ink: "#0E1A33"
typography:
  display:
    fontFamily: "EB Garamond, Georgia, Times New Roman, serif"
    fontSize: "46px"
    fontWeight: 600
    lineHeight: 0.96
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "EB Garamond, Georgia, Times New Roman, serif"
    fontSize: "32px"
    fontWeight: 600
    lineHeight: 1.08
    letterSpacing: "-0.01em"
  title:
    fontFamily: "EB Garamond, Georgia, Times New Roman, serif"
    fontSize: "23px"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "0em"
  metric:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1.1
    fontFeature: "tnum"
  body:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "13.5px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "0.08em"
    fontFeature: "tnum"
rounded:
  xs: "2px"
  sm: "4px"
  md: "6px"
spacing:
  xs: "6px"
  sm: "12px"
  md: "18px"
  lg: "28px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.atlas-star-btn}"
    textColor: "#FFFFFF"
    rounded: "{rounded.xs}"
    padding: "0 16px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.atlas-star-btn-hover}"
  button-outline:
    backgroundColor: "{colors.atlas-chart-blue}"
    textColor: "{colors.atlas-stardust}"
    rounded: "{rounded.xs}"
    padding: "0 13px"
    height: "36px"
  button-outline-hover:
    backgroundColor: "{colors.atlas-chart-blue-hover}"
  input-field:
    backgroundColor: "{colors.atlas-indigo-soft}"
    textColor: "{colors.atlas-stardust}"
    rounded: "{rounded.xs}"
    padding: "7px 10px"
  nav-item-active:
    backgroundColor: "rgba(255, 179, 107, 0.12)"
    textColor: "{colors.atlas-stardust}"
    rounded: "{rounded.xs}"
    padding: "9px 11px"
  severity-pill-error:
    backgroundColor: "rgba(255, 77, 46, 0.14)"
    textColor: "{colors.sig-error-ink}"
    rounded: "{rounded.xs}"
    padding: "2px 6px"
  severity-pill-warning:
    backgroundColor: "rgba(255, 179, 107, 0.14)"
    textColor: "{colors.sig-warn-ink}"
    rounded: "{rounded.xs}"
    padding: "2px 6px"
  severity-pill-pass:
    backgroundColor: "rgba(52, 211, 153, 0.14)"
    textColor: "{colors.sig-pass-ink}"
    rounded: "{rounded.xs}"
    padding: "2px 6px"
---

# Design System: T022 Auto-QC — Observatory Coordinate Atlas

## Overview

**Creative North Star: "The Optical Metrology Observatory"**

T022 Auto-QC replaces generic light-gray rounded SaaS dashboards with a monumental, dark-first **Observatory Coordinate Atlas** grounded in astronomical star charts (`notation-diagram-systems-star-atlas`). Every pre-submission verification run presents as an engraved midnight-navy optical plate: a permanent obsidian Left Command & Telemetry Rail locks the monumental italic Release Gate verdict (`REWORK` / `HOLD` / `RELEASE`) and live counts beside a full-width **Observatory Chronometer Health Band** above the fold, followed by a hairline-partitioned **Analysis & Diagnostics** + **Recessed Frame QC Screen** lower split.

The system is built for desktop CVAT `cohort-5a` annotators, reviewers, and Demo Day evaluation, while adapting cleanly to tablets and phones (`≤ 1180px`, `≤ 1024px`, `≤ 860px`, `≤ 640px`, `≤ 520px`) and providing an optional **Daylight Observatory Vellum** (`[data-theme="light"]`) mode for bright rooms.

**Key Characteristics:**
- Deep Night Sky ground (`#0A1021`) partitioned by razor-sharp 1px Glow-Amber hairlines (`rgba(255, 179, 107, 0.22)`) rather than floating rounded boxes.
- Classical serif display voice (`EB Garamond` — upright Roman for headings, italic reserved strictly for the Left Rail Gate verdict) paired with workhorse UI sans (`IBM Plex Sans`) and tabular coordinate monospace (`JetBrains Mono`).
- Engraved 360° brass-tick **Chronometer Dial** (`104×104`) paired with 4 machined KPI chambers (`30px–38px` tabular figures + 20%-notched spark meters).
- Dual-pane **Floating Observatory Frame Quick-Peek Modal** (`<dialog>`) for rapid frame preview, filtering, 5-mode triage sorting, finding-level overlay highlighting, and 1-click jump to Inspect.
- Strict WCAG AA contrast (`≥ 4.5:1`), `0` hard-coded hex drift outside `:root` / `[data-theme="light"]`, native dark/light `color-scheme` support, and Read-Only invariance preserved across every screen.

## Colors

### Primary & Structural Roles
- **Night Sky (`atlas-night`)**: Main viewport canvas ground, absorbing glare so `1280×720` street scenes and defect overlays lead visually.
- **Obsidian Rail (`atlas-rail`)**: Committed full-height left command rail and coordinate marginalia footer; stays dark navy even in Daylight Vellum mode to anchor navigation.
- **Deep Indigo (`atlas-indigo`) & Recessed Indigo (`atlas-indigo-soft`)**: Flush analytical plates, rule breakdown tables, inspector docks, and dark form inputs.
- **Chart Blue (`atlas-chart-blue` / `atlas-chart-blue-hover`)**: Secondary buttons, segmented tab active states, and interactive hover surfaces.
- **Star Amber (`atlas-star-amber` / `atlas-star-btn`)**: Primary blocking action buttons (`Fix N Blocking Errors`, `Copy Issue (C)`, `Apply & Run QC`) using darkened `#C83217` fill with `#FFFFFF` text (`> 5.3:1` contrast) and vivid `#FF4D2E` borders, reticles, and dots.
- **Glow Amber (`atlas-glow-amber`)**: Structural 1px hairlines, active navigation border accents, coordinate axis ticks, section micro-labels, and focus rings (`:focus-visible`).

### Neutral Text Roles
- **Stardust (`atlas-stardust`)**: Warm chalk-white primary display, heading, and value ink (`> 14:1` on Night Sky).
- **Observatory Fog (`atlas-fog` / `atlas-fog-dim`)**: Readable secondary prose and coordinate metadata (`≥ 6.5:1` and `≥ 5.4:1` on Deep Indigo).

### Semantic Release Gate & Defect Signals
- **Error / Rework (`sig-error` / `sig-error-ink`)**: Blocking geometry, OOB, duplicate IoU, and taxonomy errors.
- **Warning / Hold (`sig-warn` / `sig-warn-ink`)**: Unreviewed warnings awaiting annotator sign-off.
- **Pass / Release / Acknowledged (`sig-pass` / `sig-pass-ink`)**: Cleared batches (`RELEASE`) and acknowledged warnings (`.sev-ack` / `.sev-acked`).
- **Mask (`sig-mask`)**: Instance segmentation and semantic mask footprints on the spatial canvas.

### Optional Daylight Observatory Vellum (`[data-theme="light"]`)
Flips workspace surfaces to warm archival parchment (`vellum-ground`, `vellum-plate`, `vellum-recessed`) with deep indigo ink (`vellum-ink`) and `color-scheme: light`, while keeping the Obsidian Left Command Rail anchored for unmistakable identity continuity.

### Named Rules
**The Committed Ground Rule.** Surfaces never default to plain flat gray with one generic blue accent; Night Sky midnight-navy owns the canvas, Glow-Amber hairlines draw the architecture, and Star-Amber is reserved exclusively for primary actions and blocking defect signals.

**The Dual-Scheme Control Rule.** Every native form surface (`<input>`, `<select>`, `<textarea>`, `::file-selector-button`, checkboxes, scrollbars) inherits explicit `color-scheme: dark` (or `light` under `[data-theme="light"]`) and token fills so no stark white browser islands ever appear on dark plates.

## Typography

- **Display (`display` — EB Garamond Italic, `600`, `46px`, `line-height: 0.96`)**: Monumental Release Gate verdict (`REWORK` / `HOLD` / `RELEASE`) in the Left Command Rail — the sole italic serif focal point on the surface.
- **Headline (`headline` — EB Garamond Roman upright, `600`, `32px`, `line-height: 1.08`, `letter-spacing: 0.005em`)**: Active batch / preset title in the Observatory masthead (strictly upright Roman, zero cursive slant).
- **Title (`title` — EB Garamond Roman upright, `600`, `19px–23px`, `line-height: 1.15`, `letter-spacing: 0.005em`)**: Section headers (`Phân tích & Chẩn đoán`), spatial stage title, drawer title, and dialog headings (strictly upright Roman).
- **Metric (`metric` — JetBrains Mono, `700`, `24px`, `tabular-nums`)**: Telemetry counters, clean percentage, and process metric figures.
- **Body (`body` — IBM Plex Sans, `400/500/600`, `13.5px`, `line-height: 1.5`, max measure `72ch`)**: Bilingual Vietnamese/English prose, rationales, findings messages, and form controls.
- **Label (`label` — JetBrains Mono, `600`, `11px`, `letter-spacing: 0.08em`, uppercase, `tabular-nums`)**: Coordinate axis ticks, rule codes, severity pills, status tags, and table column headers. Functional text never drops below `11px`.

### Named Rules
**The 11px Floor Rule.** Every interactive or data-bearing label, badge, tick, and footer readout stays at `≥ 11px` with `tabular-nums` so numbers never jitter during scans or language switches.

**The Diacritic Fidelity Rule.** Editorial serif display faces must ship full Vietnamese glyph coverage (`EB Garamond`) so Vietnamese headings (`Mẫu Demo`, `Phân tích & Chẩn đoán`, `Duyệt cảnh báo`) never fall back to mismatched system serifs.

## Layout

- **Desktop Observatory Grid (`> 1024px`)**: Full-viewport `100vw × 100vh` shell (`overflow: hidden`) partitioned into a permanent Left Command & Telemetry Rail (`272px` on Overview & Triage; `248px` on Inspect to maximize the `1280×720` photo overlay stage), a fluid scrolling Main Observatory Workspace, and a bottom coordinate marginalia footer (`min-height: 30px`).
- **Above-the-Fold Priority (Overview)**:
  1. **Flush Observatory Masthead (`.atlas-masthead`)**: Active dataset/batch title + Gate stamp + rationale + Masthead actions (`Bộ dữ liệu & Presets`, Gate-adaptive Primary CTA, `Export CSV`, `Export JSON`). In empty `IDLE` state, `Bộ dữ liệu & Presets` promotes to primary emphasis while `Soi lỗi` is disabled until data loads.
  2. **Live Inline Scanning Progress Strip (`#scan-progress-bar`)**: Appears directly beneath the Masthead during active QC runs with spinner, target dataset label, live elapsed timer, `aria-busy="true"` on `#main-workspace`, and a directly reachable **`Hủy` (Cancel)** button.
  3. **Full-Width Observatory Chronometer Health Band (`.atlas-health-band`)**: Spans 100% width directly above the lower split — left chamber holds the `104×104` engraved 360° brass-tick Chronometer Donut + machined breakdown legend pills (`Error` / `Warn` / `Clean`); right chamber holds 4 machined KPI readouts (`Frames`, `Annotations`, `Blocking Errors`, `Open Warnings`) with live secondary sub-readouts (`% OK`, `ann/FR`, `% FR`) and recessed 20%-notched spark meters.
  4. **Hairline-Partitioned Lower Split (`.atlas-lower-split`)**: Left (`1.35fr`) **Analysis & Diagnostics** (`Breakdown` by Rule & by Class with click-to-filter queues, plus `Consistency` table); Right (`0.95fr`) **Recessed Observatory Frame QC Screen** (`.frame-strip-screen`, content-adaptive scrollable viewport with single-layer uniform-border optical chips + roving `tabindex`) and docked **Warning Hold Threshold** gauge remaining cleanly above the footer.
- **Inspect Workbench (`#view-workbench`)**: Split optical darkroom stage (`1fr` pan/zoom image canvas with `touch-action: none`, `show_all` / `zoom_crop` / `show_repair` toggles, zoom controls, and frame tabs) paired with a `390px` right Findings list + Inspector dock where 1-click `Copy Issue (C)` sits above the fold.
- **Sign-off & Cases (`#view-triage`)**: Dedicated Warning Sign-off ledger (with `All` / `Open` / `Acknowledged` filters, individual & bulk Acknowledge, and Rework gate context notice) plus Escalation Cases inbox.
- **Responsive Collapse (`≤ 1180px`, `≤ 1024px`, `≤ 860px`, `≤ 640px`, `≤ 520px`)**: At `≤ 1180px`, the 4-column telemetry band steps smoothly to `2×2`; at `≤ 1024px`, the Left Rail converts into a horizontal top bar; at `≤ 860px`, the Chronometer Band stacks above KPIs; at `≤ 640px`, toasts anchor top-full-width so they never overlap the sticky drawer footer; at `≤ 520px`, KPI headers stack cleanly to prevent label clipping; `@media (pointer: coarse)` enforces `44px` minimum touch targets.

## Elevation & Depth

Surfaces are **flat and hairline-partitioned by default**. Visual hierarchy comes from tonal depth (`atlas-rail` → `atlas-night` → `atlas-indigo` → `atlas-chart-blue`) and 1px Glow-Amber structural dividers rather than stacked drop shadows. Shadows appear strictly on floating overlay portals that escape the document plane:
- **Floating Frame Quick-Peek Modal (`#frame-peek-dialog`)**: Top-layer native `<dialog>` with `box-shadow: 0 28px 80px rgba(0, 0, 0, 0.65)` over `rgba(3, 6, 14, 0.72)` + `backdrop-filter: blur(4px)`.
- **Slide-Over Settings & Datasets Drawer (`#sidebar`)**: `box-shadow: -18px 0 42px rgba(0, 0, 0, 0.45)` over `rgba(3, 6, 14, 0.65)` scrim; collapses with `visibility: hidden` + `inert` and dismisses on outside backdrop click or `Esc`.
- **Help Dialog (`#help-dialog`)**: `box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55)` over `rgba(3, 6, 14, 0.72)` backdrop.
- **Floating Optical Film Loupe**: `box-shadow: 0 18px 42px rgba(0, 0, 0, 0.6)` with crisp `1px solid` Glow-Amber frame.
- **Toasts**: `box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45)`.

### Named Rules
**The Hairline Partition Rule.** Workspace regions divide edge-to-edge with `1px` Glow-Amber or Slate hairlines instead of floating rounded white cards on gray gaps.

## Shapes

Sharp, engineered metrology geometry: `2px` (`rounded.xs`) corners on buttons, inputs, tabs, pills, frame plates, and drawers; `4px–6px` reserved sparingly. Circular geometry is reserved exclusively for semantic data encodings — the Batch Health Chronometer Dial and severity legend dots. Never place a one-sided accent bar on a rounded container (all frame chips and selected rows use uniform full borders or full-frame outlines).

## Components

### Buttons
- **Shape:** Engineered precision corners (`2px` radius), `36px` standard height (`30px` small, `25px` micro; `44px` minimum under `@media (pointer: coarse)`).
- **Primary (`button-primary`)**: Star-Amber fill (`#C83217`) with `#FFFFFF` text and `#FF4D2E` border; transitions in `150ms` ease-out to `#AD2811` on hover. Used strictly for the single primary action per view (`Bộ dữ liệu & Presets` in empty IDLE state, `Fix N Blocking Errors`, `Tải Preset`, `Mở trong Soi lỗi`, `Copy Issue (C)`).
- **Secondary / Outline (`button-outline`)**: Chart-Blue fill (`#1B2C47`) with Stardust text and Glow-Amber hairline border; brightens to `#24395C` with stronger amber border on hover.
- **Run QC (`btn-nav-primary`)**: Anchored at the bottom of the Left Rail in recessed navy outline; upgrades to Star-Amber solid fill only when `settingsDirty` is active.

### Observatory Chronometer Health Band (Signature Component)
- **Chronometer Dial (`104×104` SVG, `viewBox="0 0 120 120"`):** 360° engraved brass tick ring, N/E/S/W cardinal ticks, recessed Obsidian optical well (`r=40`, `C=251.33`), machined `1.8px` segment gaps between non-zero Pass/Warn/Error arcs, and centered `% ĐẠT` readout.
- **Breakdown Legend Pills:** Recessed tactile pills (`Frame lỗi`, `Frame cảnh báo`, `Frame đạt`) with luminous semantic dots; clicking Error or Warn jumps directly to Inspect pre-filtered to that severity.
- **4-Column Machined KPI Chambers:** Single-line calibrated headers (`TỔNG FRAME`, `TỔNG NHÃN`, `LỖI CHẶN (ERROR)`, `CẢNH BÁO MỞ`) paired with live secondary ratios (`44% ĐẠT`, `28.6 / FR`, `36% FR`, `19% FR`), `30px–38px` tabular figures, and recessed 20%-notched spark meters animated via GPU-composited `scaleX(...)`.

### Floating Observatory Frame Quick-Peek Modal (`#frame-peek-dialog`)
- Opens whenever a frame chip in `#frame-qc-strip` is clicked (keeping the user in Overview until they choose to jump).
- **Left Frame Index Rail (`288px`):** Live search (`#peek-frame-search`), 4-way semantic status filter pills (`Tất cả`, `Error`, `Warn`, `Clean` with live counts), 5-mode triage sorter (`#peek-frame-sort`: Original order, Most blocking errors, Most total findings, Most open warnings, Frame name A→Z), and virtualized (`content-visibility: auto`) scrollable list.
- **Right Optical Preview & Telemetry Panel:** Live `/api/overlay/{session_id}` frame preview with `Tất cả nhãn` (`show_all`) and `Phóng vùng lỗi` (`zoom_crop`) toggles, 4-column per-frame KPI strip, Rules & Affected Classes breakdown, and clickable per-frame Findings list (click highlights that exact finding on the preview image; double-click or click **`Mở trong Soi lỗi`** jumps directly to Inspect).
- Supports `↑` / `↓` / `←` / `→` frame stepping, `Enter` to jump to Inspect, `Esc` or backdrop click to close with focus restoration.

### Inputs, Selects & Datasets/Config Drawer (`#sidebar`)
- **Style:** Theme-aware `--survey-*` tokens across all inputs, selects, `.dataset-mode-switch`, and `.dataset-current` (`0` `--orca-*` Light Mode contrast leaks); explicit `::placeholder` color (`var(--survey-ink-dim)`) guaranteeing `≥ 4.5:1` contrast in both themes.
- **Focus:** Border shifts cleanly to `#FFB36B` (`#8A4A0B` in Daylight Vellum Light Mode) with `2px solid` `:focus-visible` outline (`2px` offset).
- **Drawer Accordions:** Group 1 (`Bộ dữ liệu & Presets`, open by default) provides Sample/Upload toggle, WCAG 3.2.2 compliant `#select-preset` with inline `#preset-preview-meta` preview and explicit `#btn-run-preset` trigger; footer CTA stays `.btn-outline` (`Đóng`) until threshold sliders are modified (promoting to `.btn-primary` `Áp dụng & Chạy lại`).

### Navigation
- **Desktop:** Full-height vertical Left Command Rail with brand compass mark, role switcher, 3 vertical pages (`Overview`, `Inspect`, `Sign-off & Cases`) with active Glow-Amber wash + border, monumental italic Gate readout, and bottom utility strip (`VI/EN`, `?`, Theme, Settings, `Run QC`).
- **Mobile (`≤ 1024px`):** Collapses into a compact horizontal top bar; Inspect maintains a tight 2-row header with `0px` horizontal overflow.

## Flows of Operation

```mermaid
flowchart LR
  A["Landing / Role Picker (?role=QC)"] --> B["Overview IDLE (Primary CTA: Datasets & Presets)"]
  B --> C["Open Drawer (#sidebar) -> Pick Preset or Upload"]
  C --> D["Click Tải Preset -> Live Scan Bar (#scan-progress-bar) + Cancel"]
  D --> E["Overview Populated: Chronometer Dial + Analysis + Frame QC Strip"]
  E --> F["Click Frame Chip -> Floating Quick-Peek Modal (Filter / Sort / Highlight)"]
  F -->|"Mở trong Soi lỗi"| G["Inspect Workbench (Overlay + Filters + Copy CVAT Issue)"]
  E -->|"Click Rule / Class / Legend / Fix CTA"| G
  E -->|"Sign-off & Cases"| H["Warning Sign-off & Escalation Cases"]
  G --> I["Fix Manually in CVAT -> Re-scan -> RELEASE -> Export CSV/JSON"]
  H --> I
```

1. **Entry & Mode Gating (`/` vs `/?role=QC`):** Opening `/` loads the Observatory Split-Stage Landing Page and optional 7-step Flow Guide (`onboarding.js`). Direct role links (`/?role=QC`, `Annotation`, `Lead`) skip fetching `landing.js` / `landing-overdrive.js` (~100 KB saved) and enter the workspace immediately.
2. **Dataset / Preset Load Flow (`IDLE → Drawer → Live Scan → Populated`):**
   - On empty `IDLE`, `#btn-open-datasets` (`Bộ dữ liệu & Presets`) is promoted as primary CTA and `Soi lỗi` is disabled.
   - Clicking `#btn-open-datasets` opens `#sidebar` with focus on `#select-preset`. Changing `#select-preset` previews `profile · format · task_type` inline (`#preset-preview-meta`) and enables `#btn-run-preset` without closing the drawer (WCAG 3.2.2).
   - Clicking `#btn-run-preset` (or pressing `Enter`) closes the drawer, restores focus to `#btn-open-datasets`, sets `aria-busy="true"` on `#main-workspace`, reveals `#scan-progress-bar` with live elapsed timer + reachable **`Hủy`** (`#btn-cancel-qc-inline`), and polls `/api/run-jobs/{job_id}` with progressive backoff (`350ms → 600ms → 900ms → 1200ms`).
3. **Overview Triage & Frame Quick-Peek Flow:**
   - Upon completion, the Chronometer Dial, 4 KPI chambers, By Rule / By Class queues, Consistency table, Frame QC Strip, and Warning Hold Threshold hydrate simultaneously.
   - Clicking any frame chip in `#frame-qc-strip` opens `#frame-peek-dialog` for instant visual preview, status filtering, 5-mode sorting, and finding-level overlay highlighting without losing Overview context.
   - Clicking a By Rule bar, By Class bar, Chronometer Legend pill, Masthead Primary CTA, or Quick-Peek **`Mở trong Soi lỗi`** transitions directly into **Inspect Workbench** pre-filtered to that exact frame, rule, class, or finding.
4. **Inspect, Sign-off & Read-Only Closure:**
   - In **Inspect**, reviewers inspect `1280×720` overlays (`show_all`, `zoom_crop`, `show_repair`), pan/zoom, and copy structured CVAT issue payloads (`C`).
   - In **Sign-off & Cases**, reviewers filter and acknowledge valid `WARNING` items (persisted separately in `reports/reviewed_warnings.json`) or escalate edge cases.
   - Annotators fix blocking `ERROR` defects manually in CVAT and re-scan until Gate reaches **`RELEASE`**, then export `errors.csv` / `errors.json`.

## Do's and Don'ts

### Do:
- **Do** keep the Masthead, **Chronometer Health Band**, Analysis & Diagnostics, and Recessed **Frame QC Screen + Warning Hold Threshold** balanced above the footer at `1440×900` with `0px` horizontal overflow across `1440`, `1024`, and `390`.
- **Do** keep all functional text at `≥ 11px` (body copy/hints `≥ 12px`) with `tabular-nums` on every metric, coordinate, and count.
- **Do** declare `color-scheme` and route 100% of component colors and `::placeholder` states through `:root` / `[data-theme="light"]` tokens (`0` raw hex drift, `0` dark-only `--orca-*` leaks in Light Mode).
- **Do** preserve all 11 legacy `--orca-*` definitions in `:root`, `REQUIRED_IDS`, zero-emoji hygiene, and strict Read-Only visual cues verified by `tests/test_orca_ui_assets.py`.
- **Do** keep touch drag surfaces locked with `touch-action: none`, pointer-capture cleanup, `44px` coarse-pointer touch targets, and roving `tabindex` on multi-hundred-item strips.

### Don't:
- **Don't** wrap dashboard sections in floating rounded white SaaS cards (`border-radius: 12px` boxes on `#F7F8FA` gray) — use flush hairline-partitioned plates.
- **Don't** place a kicker/eyebrow above headings or a one-sided accent border (`border-left` / `inset box-shadow`) on a rounded container.
- **Don't** auto-submit or close a modal drawer on `<select>` `change` (WCAG 3.2.2), and never hide an active Cancel button inside a collapsed drawer.
- **Don't** introduce emoji glyphs anywhere in `app/web/` HTML, CSS, or JS; use consistent stroke-weight inline SVGs.
