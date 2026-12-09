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

T022 Auto-QC replaces generic light-gray rounded SaaS dashboards with a monumental, dark-first **Observatory Coordinate Atlas** grounded in astronomical star charts (`notation-diagram-systems-star-atlas`). Every pre-submission verification run presents as an engraved midnight-navy optical plate: a permanent obsidian Left Command & Telemetry Rail locks the monumental italic Release Gate verdict (`REWORK` / `HOLD` / `RELEASE`) and live counts beside a full-bleed `1280×720` Spatial Defect Projection above the fold.

The system is built for desktop CVAT `cohort-5a` annotators, reviewers, and Demo Day evaluation, while adapting cleanly to tablets and phones (`≤ 1024px`, `≤ 720px`, `≤ 480px`) and providing an optional **Daylight Observatory Vellum** (`[data-theme="light"]`) mode for bright rooms.

**Key Characteristics:**
- Deep Night Sky ground (`#0A1021`) partitioned by razor-sharp 1px Glow-Amber hairlines (`rgba(255, 179, 107, 0.22)`) rather than floating rounded boxes.
- Classical italic serif display voice (`EB Garamond`) with full Vietnamese diacritic support paired with workhorse UI sans (`IBM Plex Sans`) and tabular coordinate monospace (`JetBrains Mono`).
- Ranked-magnitude luminous coordinate rings and targeting reticles plotted directly over scaled defect bounding boxes on the `1280×720` optical plane.
- Strict WCAG AA contrast (`≥ 4.5:1`), native dark/light `color-scheme` support, and Read-Only invariance preserved across every screen.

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
- **Above-the-Fold Priority (Overview)**: Flush Observatory Batch Header → Giant Luminous `1280×720` Spatial Coordinate Stage (`368px` height on desktop) → Hairline-partitioned 2-column Telemetry & Diagnostics Split (`1.32fr` Rule/Class Breakdown vs `0.92fr` Frame Plate Index + Health Ring + 2×2 Counters) → Datasets & UAT Presets Star-Catalog Grid below.
- **Inspect Workbench**: Split optical darkroom stage (`1fr` pan/zoom image canvas with `touch-action: none`) paired with a `390px` right Findings list + Inspector dock where 1-click `Copy Issue (C)` sits above the fold.
- **Responsive Collapse (`≤ 1024px`, `≤ 720px`, `≤ 480px`)**: At `≤ 1024px`, the Left Rail converts cleanly into a horizontal top command bar (hiding redundant rail telemetry while `#ov-gate-stamp` carries the verdict); at `≤ 720px`, splits stack to single column with `36px` mobile action targets and fluid auto-height wrapping footer (`0px` horizontal overflow).

## Elevation & Depth

Surfaces are **flat and hairline-partitioned by default**. Visual hierarchy comes from tonal depth (`atlas-rail` → `atlas-night` → `atlas-indigo` → `atlas-chart-blue`) and 1px Glow-Amber structural dividers rather than stacked drop shadows. Shadows appear strictly on floating overlay portals that escape the document plane:
- **Slide-Over Settings Drawer**: `box-shadow: -18px 0 42px rgba(0, 0, 0, 0.45)` over `rgba(3, 6, 14, 0.65)` scrim.
- **Help Dialog**: `box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55)` over `rgba(3, 6, 14, 0.72)` backdrop.
- **Floating Optical Film Loupe**: `box-shadow: 0 18px 42px rgba(0, 0, 0, 0.6)` with crisp `1px solid` Glow-Amber frame.
- **Toasts**: `box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45)`.

### Named Rules
**The Hairline Partition Rule.** Workspace regions divide edge-to-edge with `1px` Glow-Amber or Slate hairlines instead of floating rounded white cards on gray gaps.

## Shapes

Sharp, engineered metrology geometry: `2px` (`rounded.xs`) corners on buttons, inputs, tabs, pills, frame plates, and drawers; `4px–6px` reserved sparingly. Circular geometry is reserved exclusively for semantic data encodings — the Batch Health SVG donut, severity legend dots, and ranked-magnitude coordinate rings inside the `1280×720` Spatial Stage. Never place a one-sided accent bar on a rounded container.

## Components

### Buttons
- **Shape:** Engineered precision corners (`2px` radius), `36px` standard height (`30px` small, `25px` micro).
- **Primary (`button-primary`)**: Star-Amber fill (`#C83217`) with `#FFFFFF` text and `#FF4D2E` border; transitions in `150ms` ease-out to `#AD2811` on hover. Used strictly for the single primary action per view (`Fix N Blocking Errors`, `Copy Issue (C)`, `Apply & Run QC`).
- **Secondary / Outline (`button-outline`)**: Chart-Blue fill (`#1B2C47`) with Stardust text and Glow-Amber hairline border; brightens to `#24395C` with stronger amber border on hover.
- **Run QC (`btn-nav-primary`)**: Anchored at the bottom of the Left Rail in recessed navy outline; upgrades to Star-Amber solid fill only when `settingsDirty` is active.

### Severity & Gate Badges
- **Style:** `11px` bold uppercase `JetBrains Mono`, `2px` radius, tinted fill + matching hairline border (`.sev-error`, `.sev-warning`, `.sev-pass` / `.sev-ack` / `.sev-acked`).
- **State:** `REWORK` (Star-Amber crimson), `HOLD` (Glow-Amber), `RELEASE` / `ACK` (Observatory Emerald).

### Flush Analytical Plates & Catalog Rows
- **Corner Style:** Flush `0px` architectural partitions separated by `1px` hairlines (`rgba(255, 179, 107, 0.22)`).
- **Presets Ledger:** `1px` grid-gap hairline matrix; active dataset illuminates with a `10%` Glow-Amber wash and crisp amber border.

### Inputs, Selects & Drawer Accordions
- **Style:** Recessed Indigo fill (`#0D1629`), `1px` Glow-Amber hairline border, `2px` radius, Stardust ink (`#F2F2E9`), and `color-scheme`-aware native controls + styled `::file-selector-button`.
- **Focus:** Border shifts cleanly to `#FFB36B` with `2px solid #FFB36B` `:focus-visible` outline (`2px` offset).
- **Settings Drawer (`#sidebar`)**: 5 collapsible `<details>` accordions with only Dataset Source & Profile open by default and a single pinned primary CTA in the footer.

### Navigation
- **Desktop:** Full-height vertical Left Command Rail with brand compass mark, quick Dataset Switcher, 3 vertical pages (`Overview`, `Inspect`, `Sign-off & Cases`) with active Glow-Amber wash + border, monumental italic Gate readout, and bottom utility strip (`VI/EN`, `?`, Theme, Settings, `Run QC`).
- **Mobile (`≤ 1024px`):** Collapses into a compact horizontal top bar; Inspect maintains a tight 2-row header with `0px` horizontal overflow.

### Luminous 1280×720 Spatial Coordinate Atlas (Signature Component)
- Interactive `<canvas>` plotting the exact `1280×720` street frame with outer OOB bleed zone (`x > 1280 / y > 720`), Glow-Amber registration corner brackets, scaled bounding/mask footprints, **ranked-magnitude luminous coordinate rings + star cores**, and a live double-ring targeting reticle with crosshair ticks on hover or keyboard stepping (`←` / `→` / `Enter`).

## Do's and Don'ts

### Do:
- **Do** keep the `1280×720` Spatial Coordinate Atlas and primary gate action (`#btn-ov-primary`) 100% visible above the fold at `1440×900` and `390×844`.
- **Do** keep all functional text at `≥ 11px` with `tabular-nums` on every metric, coordinate, and count.
- **Do** declare `color-scheme` and style native inputs (`::file-selector-button`, checkboxes, `.decision-row-reason`) from tokens so dark mode never leaks white form controls.
- **Do** preserve all 11 legacy `--orca-*` tokens, `REQUIRED_IDS`, zero-emoji hygiene, and strict Read-Only visual cues verified by `tests/test_orca_ui_assets.py`.
- **Do** keep touch drag surfaces locked with `touch-action: none` and pointer-capture cleanup, and mobile tap targets `≥ 24px` (`36px+` preferred).

### Don't:
- **Don't** wrap dashboard sections in floating rounded white SaaS cards (`border-radius: 12px` boxes on `#F7F8FA` gray) — use flush hairline-partitioned plates.
- **Don't** place a kicker/eyebrow above headings or a one-sided accent border on a rounded container.
- **Don't** dim the entire viewport during QC scans; use the crisp top Glow-Amber scan beam instead.
- **Don't** introduce emoji glyphs anywhere in `app/web/` HTML, CSS, or JS; use consistent stroke-weight inline SVGs.
