---
name: "T022 Auto-QC"
description: "Cartographic Survey Map Plate design system for deterministic, read-only CVAT and BDD100K pre-submission quality control."
colors:
  survey-accent: "#1E3A5F"
  survey-accent-hover: "#162C49"
  survey-link: "#1A4B84"
  survey-accent-soft: "#E5EDF6"
  sig-error: "#B42318"
  sig-error-ink: "#991B1B"
  sig-error-soft: "#FEE2E2"
  sig-error-border: "#FCA5A5"
  sig-warn: "#B45309"
  sig-warn-ink: "#92400E"
  sig-warn-soft: "#FEF3C7"
  sig-warn-border: "#FCD34D"
  sig-pass: "#15803D"
  sig-pass-ink: "#166534"
  sig-pass-soft: "#DCFCE7"
  sig-pass-border: "#86EFAC"
  survey-ground: "#F4F3EE"
  survey-plate: "#FFFFFF"
  survey-recessed: "#EAE8E1"
  survey-ink: "#151C26"
  survey-ink-2: "#3F4A59"
  survey-ink-dim: "#525B68"
  survey-border: "#D6D3CA"
  survey-border-strong: "#9E9A8F"
  stage-dark: "#10151F"
  dark-void: "#090D16"
  dark-plate: "#0F172A"
  dark-recessed: "#151E2E"
  dark-border: "#283548"
  dark-ink: "#F8FAFC"
  dark-accent: "#3B82F6"
typography:
  headline:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  metric:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.15
    fontFeature: "tnum"
  title:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "17px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  subtitle:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.35
  body:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "IBM Plex Sans, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"
    fontSize: "12.5px"
    fontWeight: 500
    lineHeight: 1.4
  mono-stamp:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "13px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.05em"
    fontFeature: "tnum"
  mono-meta:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.4
    fontFeature: "tnum"
rounded:
  xs: "3px"
  sm: "4px"
  md: "6px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.survey-accent}"
    textColor: "{colors.survey-plate}"
    rounded: "{rounded.sm}"
    height: "36px"
    padding: "0 16px"
  button-primary-hover:
    backgroundColor: "{colors.survey-accent-hover}"
  button-outline:
    backgroundColor: "{colors.survey-plate}"
    textColor: "{colors.survey-ink}"
    rounded: "{rounded.sm}"
    height: "36px"
    padding: "0 14px"
  button-outline-hover:
    backgroundColor: "{colors.survey-recessed}"
  button-nav-primary:
    backgroundColor: "{colors.survey-plate}"
    textColor: "{colors.survey-ink}"
    rounded: "{rounded.sm}"
    height: "30px"
    padding: "0 13px"
  gate-stamp-rework:
    backgroundColor: "{colors.sig-error-soft}"
    textColor: "{colors.sig-error-ink}"
    typography: "{typography.mono-stamp}"
    rounded: "{rounded.sm}"
    padding: "3px 10px"
  gate-stamp-hold:
    backgroundColor: "{colors.sig-warn-soft}"
    textColor: "{colors.sig-warn-ink}"
    typography: "{typography.mono-stamp}"
    rounded: "{rounded.sm}"
    padding: "3px 10px"
  gate-stamp-release:
    backgroundColor: "{colors.sig-pass-soft}"
    textColor: "{colors.sig-pass-ink}"
    typography: "{typography.mono-stamp}"
    rounded: "{rounded.sm}"
    padding: "3px 10px"
  input-field:
    backgroundColor: "{colors.survey-plate}"
    textColor: "{colors.survey-ink}"
    rounded: "{rounded.sm}"
    height: "34px"
    padding: "0 10px"
  survey-plate:
    backgroundColor: "{colors.survey-plate}"
    textColor: "{colors.survey-ink}"
    rounded: "{rounded.md}"
    padding: "18px 20px"
---

# Design System: T022 Auto-QC

## Overview

**Creative North Star: "The Cartographic Survey Plate"**

T022 Auto-QC is a daytime-first, high-precision operational instrument modeled on topographic survey plates and map marginalia. Annotators run it side-by-side with CVAT on desktop monitors right before *Finish the job*, so every surface prioritizes immediate scan clarity, deterministic hierarchy, and zero visual fluff. Warm mineral-stone paper holds crisp white drafting plates divided by 1px graphite hairlines, anchored by a committed deep slate-blue top command bar that never competes with the 3-state Release Gate (`REWORK`, `HOLD`, `RELEASE`).

Color carries strict semantic authority rather than decoration. Neutral stone and graphite tones handle 90% of the chrome so vermilion, amber, and forest-green signals fire unmistakably when a batch blocks submission or clears for release. A full OLED dark theme (`[data-theme="dark"]`) mirrors every role for low-light review sessions while keeping the `1280×720` inspection viewport permanently dark (`#10151F`) so bounding boxes, polygons, and segmentation overlays always read cleanly.

**Key Characteristics:**
- **Gate-First Authority:** The 3-state Release Gate (`REWORK` / `HOLD` / `RELEASE`) and Read-Only guarantee lead Overview and persist across Analysis & Decision.
- **Hairline-Ruled Plates:** Flat drafting surfaces separated by 1px graphite rules instead of floating drop-shadow cards.
- **Coordinate Marginalia:** Monospace tabular telemetry (`profile`, `sha`, `x, y`, `pos / total`) sits in a compact 32px footer bar and plate footers.
- **Clickable Queue Drilldown:** Rule and class breakdown bars act as direct interactive queues into filtered Inspect views rather than passive charts.
- **Daytime Default + OLED Dark Parity:** Mineral-stone light theme by default, persisted dark-mode toggle backed by `--orca-*` tokens.

## Colors

The palette pairs warm mineral-stone neutrals and deep survey slate-blue chrome with high-contrast semantic signal triples (`ink` / `soft` / `border`) calibrated for WCAG AA legibility in both light and dark themes.

### Primary
- **Deep Survey Slate-Blue** (`survey-accent`): Committed top command bar background, primary action buttons, active viewport tabs, active preset border/badge, and focus outlines.
- **Deepened Slate-Blue** (`survey-accent-hover`): Hover state for primary buttons and bottom hairline of the top command bar.
- **Chart Ink Blue** (`survey-link`): Inline text actions (`Load & Inspect`) and drilldown links.
- **Drafting Wash Blue** (`survey-accent-soft`): Soft wash for the active dataset preset cell, selected finding row, and hovered bar-queue buttons.

### Semantic Signals
- **Survey Vermilion Triple** (`sig-error`, `sig-error-ink`, `sig-error-soft`, `sig-error-border`): Reserved strictly for `ERROR` findings, `REWORK` gate stamps, blocking error counts, and error rule bars.
- **Amber Signal Triple** (`sig-warn`, `sig-warn-ink`, `sig-warn-soft`, `sig-warn-border`): Reserved strictly for `WARNING` findings, `HOLD` gate stamps, open warning counts, dirty-threshold notices, and global warning banners.
- **Cartographic Forest Triple** (`sig-pass`, `sig-pass-ink`, `sig-pass-soft`, `sig-pass-border`): Reserved strictly for `RELEASE` gate stamps and `ACK` (acknowledged warning) pills.

### Neutral
- **Mineral-Stone Paper** (`survey-ground`): Primary workspace ground, recessed input fills inside rows, and subtle hover surface for table/finding rows.
- **Drafting Sheet White** (`survey-plate`): Primary surface for the Gate Verdict Plate, preset grid, analysis plates, findings list, inputs, and slide-over drawer.
- **Recessed Stone** (`survey-recessed`): Structural chrome headers (drawer header/footer, media toolbar, triage header, table headers, segmented-control wells, bar tracks, and the 32px marginalia footer).
- **Graphite Ink Ramp** (`survey-ink`, `survey-ink-2`, `survey-ink-dim`): Three-step ink hierarchy for headings/primary data, secondary prose/labels, and muted captions/marginalia.
- **Graphite Hairlines** (`survey-border`, `survey-border-strong`): Soft 1px internal dividers for table rows, ledger cells, and preset dividers; stronger 1px structural rules for outer plate frames, inputs, and major pane boundaries.
- **Inspection Stage Obsidian** (`stage-dark`): Permanent dark canvas behind the `1280×720` visual overlay viewport regardless of active theme.
- **OLED Dark Theme** (`dark-void`, `dark-plate`, `dark-recessed`, `dark-border`, `dark-ink`, `dark-accent`): Activated via `[data-theme="dark"]`, mapping all `--survey-*` roles onto the `--orca-*` OLED palette with translucent signal washes (`18%` fill, `45%` border).

### Named Rules
**The Signal Restraint Rule.** Vermilion, amber, and forest-green tokens appear only on Release Gate states, finding severity pills, warning banners, and rule-severity bars. Never use semantic signal colors for decorative accents or neutral navigation.

**The Dark Stage Invariant.** The `1280×720` overlay viewport stage remains obsidian (`#10151F`) in both Light and Dark themes so bright annotation strokes and segmentation masks never wash out against light paper.

## Typography

**Display & UI Font:** `IBM Plex Sans` (fallback: `-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`)
**Data & Marginalia Font:** `JetBrains Mono` (fallback: `ui-monospace, SFMono-Regular, Menlo, monospace`)

**Character:** Technical, disciplined, and unornamented — `IBM Plex Sans` handles Vietnamese and English operational copy cleanly at compact desktop sizes (`12.5px–24px`), while `JetBrains Mono` with `font-variant-numeric: tabular-nums` locks every count, coordinate, rule code, SHA, and gate stamp onto a rigid vertical grid.

### Hierarchy
- **Headline** (`700`, `24px`, `1.2` line-height, `-0.02em` tracking, `text-wrap: balance`): Page titles (`Dataset Overview`, `Analysis & Decision`) inside the Gate Verdict Plate and view headers.
- **Metric** (`700`, `26px`, `1.15` line-height, `JetBrains Mono`, `tnum`): Large ledger counts (`Frames`, `Annotations`, `Blocking Errors`, `Open Warnings`) inside the 4-column telemetry strip (scales to `22px` at `≤768px`).
- **Title** (`700`, `17px`, `-0.01em` tracking): Major section headings (`Datasets & UAT Presets`, `Decision & Release Gate`).
- **Subtitle** (`600`–`700`, `15px`, `1.35` line-height): Plate headers (`By Rule`, `By Class`), preset titles, drawer title, and dialog headers.
- **Body** (`400`, `14px`, `1.5` line-height): Default document text and gate rationale copy (constrained to `68ch` max-width with `text-wrap: pretty`).
- **Label** (`500`–`600`, `12.5px`–`13px`): Form labels, ledger labels, navigation links, buttons, table cells, and finding descriptions.
- **Mono Stamp** (`700`, `13px`, `0.05em` tracking, `JetBrains Mono`): Release Gate stamps (`REWORK`, `HOLD`, `RELEASE`, `IDLE`) and 22px Decision verdicts.
- **Mono Meta** (`500`–`600`, `12px`, `JetBrains Mono`, `tnum`): Severity pills, rule codes, count pills, zoom readout, footer marginalia, and keyboard shortcut badges.

### Named Rules
**The Tabular Data Rule.** Every numeric count, percentage, latency, coordinate (`x, y`), frame index, and rule code uses `.mono` (`JetBrains Mono` with `font-variant-numeric: tabular-nums`) so rows and ledger cells never jitter during live triage or warning sign-off.

## Layout

T022 Auto-QC runs inside a full-viewport desktop application shell (`100vw × 100vh`, `overflow: hidden`) composed of three stacked bands: a `52px` top command bar (`--nav-h`), a flex-growing main workspace, and a `32px` marginalia footer (`--footer-h`).

- **Centered Survey Views (Overview & Analysis):** Scrollable vertical workspace constrained to `max-width: 1120px` with `24px` horizontal/top padding (`40px` bottom) and `24px` vertical section gaps (`16px 14px 32px` and `18px` gap at `≤768px`).
- **4-Column Telemetry Ledger:** Hairline-divided `repeat(4, minmax(0, 1fr))` grid inside the Gate Verdict Plate; collapses to `2×2` at `≤1024px`.
- **2×2 Preset Survey Ledger:** Gapless `repeat(2, minmax(0, 1fr))` hairline grid inside a single framed plate; collapses to `1` column at `≤768px`.
- **Inspect Split-Pane Workbench:** Locked to viewport height (`overflow: hidden`) with a two-column grid (`minmax(0, 1.45fr) minmax(340px, 460px)`) pairing the `1280×720` media stage on the left with a vertically split triage column (`54%` findings list / `46%` inspector dock) on the right. At `≤1024px`, stacks vertically (`minmax(280px, 48vh)` stage above triage).
- **Analysis Grid:** Two equal columns (`repeat(2, minmax(0, 1fr))`, `16px` gap) for `By Rule` and `By Class` plates; collapses to `1` column at `≤1024px`.
- **Responsive Navigation (`≤768px`):** Wraps into two rows—brand + right actions on row 1, horizontally scrollable page tabs on row 2—and hides non-essential `sha` marginalia in the footer.

## Elevation & Depth

T022 Auto-QC is **flat by default**. Depth between ground, plates, and recessed chrome is communicated strictly through surface value shifts (`#F4F3EE` ground → `#FFFFFF` plate → `#EAE8E1` recessed bar) and 1px graphite hairlines (`#D6D3CA` / `#9E9A8F`). Box shadows are banned from resting cards, plates, and buttons and appear only on transient overlays that float above the workspace plane.

### Shadow Vocabulary
- **Drawer Shadow** (`box-shadow: -12px 0 32px rgba(21, 28, 38, 0.16)`, dark: `-16px 0 40px rgba(0, 0, 0, 0.55)`): Applied exclusively to the `360px` slide-over QC Configuration drawer (`.survey-drawer`).
- **Toast & Dialog Shadow** (`box-shadow: 0 8px 24px rgba(21, 28, 38, 0.18)`, dark: `0 10px 28px rgba(0, 0, 0, 0.55)`): Applied exclusively to floating notifications (`.toast`) and the modal Help dialog (`.survey-dialog`).

### Named Rules
**The Flat-Plate Rule.** Resting plates, ledger cells, tables, and preset grids never carry drop shadows. Separation comes from 1px hairline borders and tonal surface contrast; shadows are reserved solely for the slide-over drawer, modal dialog, and toast notifications.

## Shapes

The form language is crisp and architectural, using restrained mechanical corners rather than soft pill-heavy consumer cards:

- **Controls, Badges & Stamps (`4px`, `--radius-sm`):** All buttons, inputs, selects, gate stamps, severity pills, viewport tabs, bar-queue buttons, meta chips, and toasts.
- **Structural Plates & Dialogs (`6px`, `--radius-md`):** Gate Verdict Plate, preset grid container, analysis plates, segmented control track, review cards, payload disclosure, and Help dialog.
- **Micro Indicators (`2px`–`3px`):** Chart legend dots (`2px`), progress bar tracks/fills (`3px`), filter pills (`3px`), and `<kbd>` caps (`3px`).
- **Count Pills & Status Dots (`999px` / `50%`):** Numeric count badges (`.nav-pill`, `.count-pill`) and 7px dirty-state dot.
- **Active Selection Ring:** The active preset cell uses an inset `1.5px` slate-blue ring (`box-shadow: inset 0 0 0 1.5px var(--survey-accent)`) rather than an outer halo, keeping hairline grid alignment exact.

## Components

Controls feel crisp, immediate, and utilitarian—short `150ms ease` transitions (`180ms cubic-bezier(0.16, 1, 0.3, 1)` on preset cells), zero bounce, and `prefers-reduced-motion: reduce` support that collapses durations to `0.01ms`.

### Buttons
- **Shape:** Crisp rectangular corners (`4px` radius).
- **Primary:** Deep Survey Slate-Blue fill (`#1E3A5F`), white text (`#FFFFFF`), `36px` height (`0 16px` padding), `13px` semibold. Hover shifts to `#162C49`. Disabled drops to `0.5` opacity.
- **Outline / Secondary:** White plate fill (`#FFFFFF`), `1px solid` strong graphite border (`#9E9A8F`), primary ink (`#151C26`), `36px` height (`0 14px` padding). Hover shifts fill to recessed stone (`#EAE8E1`).
- **Nav Primary (`Run QC`):** Inverted high-contrast white fill (`#FFFFFF`) with graphite ink (`#151C26`) on the slate-blue top bar, `30px` height (`0 13px` padding); displays an inline 12px CSS spinner while running and a 7px amber dirty dot when thresholds change.
- **Compact & Micro:** `.btn-sm` (`30px` height, `0 11px`) for drawer/toolbar actions; `.btn-micro` (`26px` height, `0 9px`, `12px` type) for `Fit`, `Dismiss`, and `Reset filters`.
- **Focus:** `2px solid var(--survey-accent)` with `2px` offset (`#93C5FD` inside the dark slate-blue command bar).

### Navigation
- **Committed Command Bar:** Full-width `52px` slate-blue rail (`#1E3A5F`, dark: `#0B1324`) with brand lockup (`Auto-QC` + `T022` mono tag), 3 centered page tabs (`Overview`, `Inspect` with finding pill, `Analysis & Decision` with warning pill), and right-aligned live Gate badge, Help `?`, Light/Dark theme toggle, `Settings` drawer button, and `Run QC`.
- **Active Tab State:** `rgba(255, 255, 255, 0.16)` fill, `rgba(255, 255, 255, 0.22)` 1px border, `#FFFFFF` semibold label.
- **Marginalia Footer:** Fixed `32px` recessed stone bar displaying `profile` and `sha` on the left, and `Read-only · Local` (on Overview/Analysis) or live `x, y` cursor coordinates + `pos / total` (on Inspect) on the right.

### Cards / Survey Plates
- **Corner Style:** `6px` radius (`--radius-md`), `overflow: hidden` when containing hairline sub-grids.
- **Background & Border:** White plate (`#FFFFFF`) framed by `1px solid #9E9A8F`, with internal sections divided by `1px solid #D6D3CA`.
- **Internal Padding:** `20px 24px` on the Gate Verdict Plate top, `16px 24px` per telemetry cell, `18px 20px` on standard analysis plates, and `0` (`plate-flush`) when hosting full-bleed tables or warning lists.

### Inputs & Controls
- **Text & Select Fields:** `34px` height (`30px` for compact triage filters), `0 10px` padding, `4px` radius, `1px solid #9E9A8F` border on white plate fill.
- **File Upload:** Full-width dashed `1px` graphite border on mineral-stone ground (`6px` padding).
- **Range Sliders & Checkboxes:** Native controls accented with `accent-color: var(--survey-accent)`.
- **Segmented Control & Filter Pills:** Recessed stone well (`#EAE8E1`) holding transparent inactive buttons and a crisp white plate (`#FFFFFF`) active button.

### Gate Verdict Plate & Telemetry Ledger (Signature Component)
- Leads Overview with the batch title, 3-state monospace Gate Stamp (`REWORK` / `HOLD` / `RELEASE` / `IDLE`), concise rationale (`≤68ch`), metadata chips (`Profile`, `Read-Only · Không sửa file gốc`, pass rule), and gate-aware primary/secondary CTAs.
- Immediately below, a 4-column hairline-ruled ledger displays `Frames`, `Annotations`, `Blocking Errors` (vermilion ink), and `Open Warnings` (amber ink), capped by a recessed stone footer strip carrying inline latency and engine provenance.

### Interactive Rule/Class Bar Queues (Signature Component)
- Two-line stacked clickable buttons inside `By Rule` and `By Class` plates: full untruncated rule/class label + severity pill + tabular count on line 1, and a `7px` rounded (`3px`) recessed progress track with semantic fill (`sig-error`, `sig-warn`, or `survey-accent`) on line 2. Clicking any bar switches straight to `Inspect` with that filter applied.

## Do's and Don'ts

### Do:
- **Do** lead Overview and Decision screens with the 3-state Release Gate stamp (`REWORK`, `HOLD`, `RELEASE`) and visible Read-Only provenance before secondary charts or tables.
- **Do** use `1px` graphite hairlines (`#D6D3CA` / `#9E9A8F`) and tonal surface steps (`#F4F3EE` / `#FFFFFF` / `#EAE8E1`) to organize dense telemetry instead of drop-shadow cards.
- **Do** format every count, coordinate, rule code, SHA, and gate stamp in `JetBrains Mono` with `tabular-nums`.
- **Do** keep the `1280×720` inspection viewport stage dark (`#10151F`) across both Light and Dark themes.
- **Do** preserve all semantic signal contrast triples (`ink` on `soft` with `border`) and verify both Light and `[data-theme="dark"]` tokens when adding new states.

### Don't:
- **Don't** apply drop shadows to resting plates, preset tiles, table containers, or buttons — shadows belong only on the slide-over drawer, modal dialog, and toast notifications.
- **Don't** use vermilion, amber, or forest-green outside Release Gate states, severity pills, warning banners, or severity chart bars.
- **Don't** introduce decorative emojis, frosted glassmorphism blur cards, or non-interactive charts that dead-end instead of filtering into Inspect.
- **Don't** truncate rule codes mid-word inside narrow columns; use the two-line stacked bar-queue layout so full rule identifiers stay readable.
- **Don't** alter raw annotation files or imply write-back actions in UI copy — every control must reflect the strict Read-Only workflow.
