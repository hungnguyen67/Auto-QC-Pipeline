# Profile B (`cvat_semantic_seg`) QC Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Profile B (`cvat_semantic_seg` — 19 semantic segmentation classes, color map validation, `z_order`-aware class overlap, instance overlap, unlabeled pixel gaps, and mask visualization) on top of the `qc_engine` pipeline on branch `feat/profile-b-semantic-seg`.

**Architecture:** Extend `CVATXMLParser` to extract `<meta><task><labels>` color hex metadata, implement `SemSegRule(BaseRule)` in `src/qc_engine/rules/semseg_rules.py` (`FR-07` + `COLOR_MAP_MISMATCH`), register it in `engine.py`, and add mask/color-map overlay rendering in `visualizer.py` and `app/streamlit_app.py`.

**Tech Stack:** Python 3.10+, NumPy >= 1.26, OpenCV (`cv2`), Shapely >= 2.1, PyYAML >= 6.0, Streamlit >= 1.35, Pytest >= 8.0.

**Spec:** `PROJECT_REQUIREMENTS.md` (Sections 2.1, 2.2, 4.2, 5 `FR-00` & `FR-07`), `configs/qc_config.yaml`, `docs/plans/2026-11-30-sync-mentor-spec.md`.

## Global Constraints

- **Read-only invariance:** QC Engine never modifies raw images/annotations and never uploads annotations to CVAT.
- **Config-driven rules:** All 19 class names, `color_map_hex`, `respect_z_order`, `overlap_area_error_px2` (`25.0`), `unlabeled_ratio_warning` (`0.05`), and `check_color_map` (`true`) are read from `configs/qc_config.yaml` — zero hardcoded class names or thresholds.
- **Profile isolation:** `SemSegRule` activates only for semantic segmentation profiles (`profile.get("color_map_hex")` is non-empty), leaving Profile A (`cvat_bbox_polygon_polyline`) unaffected.
- **z_order rasterization:** When `respect_z_order: true`, annotations at different `z_order` layers do not trigger `SEMSEG_CLASS_OVERLAP`; only unresolved same-`z_order` overlaps between different classes exceeding `overlap_area_error_px2` emit `ERROR`.
- **Fault tolerance & determinism:** Non-finite coordinates, empty/out-of-bounds masks, and missing images never crash the batch; findings are sorted deterministically by `(frame_id, annotation_id, error_type, message)`.

## Review Focus

- **CVAT `<mask>` cropped offset (`+left, +top`):** Mask rasterization in `semseg_rules.py` and `visualizer.py` must place `ann.mask.mask` at `origin_xy=(left, top)` clipped safely to `[0, W) x [0, H)` even if a mask partially overflows frame bounds.
- **Same-`z_order` vs layered `z_order` polygons:** Two polygons of different classes with `z_order=0` and `z_order=1` overlapping by `500 px²` must NOT emit `SEMSEG_CLASS_OVERLAP` when `respect_z_order=true`, whereas two polygons both at `z_order=0` overlapping by `> 25 px²` MUST emit `SEMSEG_CLASS_OVERLAP`.
- **Empty frame / 0 annotations:** A `1280x720` frame with 0 annotations in `cvat_semantic_seg` must emit `SEMSEG_UNLABELED_GAPS` (`unlabeled_ratio=1.0 > 0.05`) without division-by-zero or empty-array errors.
- **Case-insensitive HEX color comparison:** CVAT exports lowercase/uppercase HEX (`#804080` vs `#804080` or `#f423e8`); `COLOR_MAP_MISMATCH` must compare normalized uppercase HEX strings.
- **Non-finite polygon vertices in rasterization:** A polygon with `NaN` or `< 3` vertices must be skipped safely during OpenCV `cv2.fillPoly` rasterization without raising `cv2.error`.

---

### Task 1: CVAT XML Label Color Metadata Parsing

**Files:**
- Modify: `src/qc_engine/parsers/cvat_xml_parser.py`
- Test: `tests/test_cvat_xml_parser.py`

**Interfaces:**
- Consumes: `AnnotationRecord.color_hex` (`src/qc_engine/models.py`)
- Produces: `CVATXMLParser.parse(...)` populating `AnnotationRecord.color_hex` from `<meta><task><labels><label><name>...</name><color>#...</color></label></labels></task></meta>` (or shape-level `color` attribute if present).

- [ ] **Step 1: Write the failing test**

Add `test_parse_meta_label_colors_for_semantic_seg` to `tests/test_cvat_xml_parser.py` asserting that a CVAT XML with `<meta><task><labels><label><name>road</name><color>#804080</color></label></labels></task></meta>` populates `ann.color_hex == "#804080"` on `<polygon label="road" ...>` and `<mask label="road" ...>`, and leaves `ann.color_hex is None` when `<meta>` has no color.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cvat_xml_parser.py::test_parse_meta_label_colors_for_semantic_seg -v`
Expected: FAIL (`ann.color_hex` is `None`).

- [ ] **Step 3: Implement `_parse_label_colors(root: ET.Element) -> dict[str, str]` in `src/qc_engine/parsers/cvat_xml_parser.py`**

Parse `<meta>//<labels>/<label>` for `<name>` and `<color>`, and pass the map into `_parse_shape(...)` so `AnnotationRecord.color_hex` is set from `elem.attrib.get("color")` or `label_colors.get(class_name)`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_cvat_xml_parser.py -v`
Expected: PASS (all parser tests green).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/parsers/cvat_xml_parser.py tests/test_cvat_xml_parser.py
git commit -m "feat(parsers): extract CVAT XML meta label colors into AnnotationRecord.color_hex"
```

---

### Task 2: Semantic Segmentation QC Rules (`FR-07` & `COLOR_MAP_MISMATCH`)

**Files:**
- Create: `src/qc_engine/rules/semseg_rules.py`
- Modify: `src/qc_engine/rules/__init__.py`
- Test: `tests/test_semseg_rules.py`

**Interfaces:**
- Consumes: `BaseRule`, `empty_location`, `annotation_location` (`src/qc_engine/rules/base.py`), `FrameRecord`, `AnnotationRecord`, `ErrorRecord` (`src/qc_engine/models.py`), `QCConfig` (`src/qc_engine/config.py`).
- Produces: `SemSegRule(BaseRule)` with `rule_id = "semseg"` and `evaluate(frame, config, profile_name) -> list[ErrorRecord]`.

- [ ] **Step 1: Write the failing tests in `tests/test_semseg_rules.py`**

Write tests covering:
1. `test_semseg_rule_skips_profile_a`: returns `[]` when `profile_name="cvat_bbox_polygon_polyline"`.
2. `test_color_map_mismatch_warning_and_case_insensitive_pass`: `#000000` for `road` emits `COLOR_MAP_MISMATCH` (`WARNING`); `#804080` and `#f423e8` (lowercase for `sidewalk`) pass.
3. `test_semseg_class_overlap_same_z_order_error`: two polygons (`road` and `sidewalk`) at `z_order=0` overlapping by `100 px²` (`> 25.0`) emit `SEMSEG_CLASS_OVERLAP` (`ERROR`, `related_annotation_id` set).
4. `test_semseg_class_overlap_different_z_order_ignored_when_respect_z_order_true`: `road` (`z_order=0`) and `car` (`z_order=1`) overlapping by `500 px²` emit `0` `SEMSEG_CLASS_OVERLAP` errors when `respect_z_order=True`, and emit `SEMSEG_CLASS_OVERLAP` when `respect_z_order=False`.
5. `test_semseg_mask_with_offset_overlap`: two cropped `<mask>` annotations with `origin_xy=(left, top)` overlapping by `> 25 px²` emit `SEMSEG_CLASS_OVERLAP`.
6. `test_instance_overlap_or_duplicate_same_class`: two `car` polygons at same `z_order` overlapping heavily emit `INSTANCE_OVERLAP_OR_DUPLICATE` (`WARNING`).
7. `test_semseg_unlabeled_gaps_warning_and_empty_frame`: frame with `10%` labeled (`90%` unlabeled `> 5%`) and empty frame (`0` annotations) emit `SEMSEG_UNLABELED_GAPS` (`WARNING`), while `97%` labeled (`3%` unlabeled `<= 5%`) passes.
8. `test_semseg_non_finite_polygon_skipped_safely`: polygon with `NaN` vertex does not crash `cv2.fillPoly`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_semseg_rules.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'qc_engine.rules.semseg_rules'`.

- [ ] **Step 3: Implement `SemSegRule` in `src/qc_engine/rules/semseg_rules.py` and export in `src/qc_engine/rules/__init__.py`**

Implement helper rasterizers (`_rasterize_polygon`, `_rasterize_mask`, `_rasterize_annotation`), `COLOR_MAP_MISMATCH`, `z_order`-grouped `SEMSEG_CLASS_OVERLAP` & `INSTANCE_OVERLAP_OR_DUPLICATE`, and union-based `SEMSEG_UNLABELED_GAPS`, reading all thresholds and `color_map_hex` from `QCConfig`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_semseg_rules.py -v`
Expected: PASS (8/8 tests passing).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/rules/semseg_rules.py src/qc_engine/rules/__init__.py tests/test_semseg_rules.py
git commit -m "feat(rules): implement SemSegRule (FR-07) with z_order rasterization and color map check"
```

---

### Task 3: Engine Integration, Mask Overlay Visualizer & E2E Tests

**Files:**
- Modify: `src/qc_engine/engine.py`
- Modify: `src/qc_engine/visualizer.py`
- Modify: `app/streamlit_app.py`
- Test: `tests/test_e2e_pipeline.py`
- Test: `tests/test_visualizer.py`

**Interfaces:**
- Consumes: `SemSegRule` (`src/qc_engine/rules/semseg_rules.py`), `QCConfig.get_profile(...)`.
- Produces: Default `run_qc` pipeline supporting `cvat_semantic_seg`; `draw_overlay` rendering `MaskGeometry` with `color_map_hex` 40% opacity; Streamlit UI supporting `cvat_semantic_seg` profile.

- [ ] **Step 1: Write failing E2E and visualizer tests**

1. In `tests/test_e2e_pipeline.py`: add `test_e2e_profile_b_semantic_seg_pipeline` running CLI (`--profile cvat_semantic_seg`) on a CVAT XML containing `<meta>` colors, `road` + `sidewalk` same-`z_order` overlap, layered `car` (`z_order=1`), and unlabeled gap -> asserts exit code `20` (`REWORK`) and expected `errors.json` findings.
2. In `tests/test_visualizer.py`: add `test_draw_overlay_semantic_seg_mask_with_color_map` rendering an `AnnotationRecord(shape_type="mask", mask=MaskGeometry(...), color_hex="#804080")` and verifying the RGB overlay modifies pixels inside `(left, top, left+w, top+h)`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_e2e_pipeline.py::test_e2e_profile_b_semantic_seg_pipeline tests/test_visualizer.py::test_draw_overlay_semantic_seg_mask_with_color_map -v`
Expected: FAIL (`SemSegRule` not registered in `engine.py`, mask not rendered in `visualizer.py`).

- [ ] **Step 3: Wire `SemSegRule` into `engine.py`, add mask rendering to `visualizer.py`, and pass `color_map_hex` in `app/streamlit_app.py`**

1. In `src/qc_engine/engine.py`: add `SemSegRule()` to default rules in `run_qc`.
2. In `src/qc_engine/visualizer.py`: in `_draw_annotation` / `draw_overlay`, render `ann.shape_type == "mask"` (`ann.mask`) at `origin_xy=(left, top)` with 40% alpha blend using `ann.color_hex` (converted HEX->BGR) or `primary_color` / `BGR_MUTED`.
3. In `app/streamlit_app.py`: ensure `cvat_semantic_seg` profile passes cleanly through `run_qc_pipeline_cached` and `draw_overlay`.

- [ ] **Step 4: Run full test suite & Streamlit AppTest**

Run: `pytest -q` and `python -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app/streamlit_app.py', default_timeout=15).run(); assert not at.exception"`
Expected: All tests PASS with pristine output.

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/engine.py src/qc_engine/visualizer.py app/streamlit_app.py tests/test_e2e_pipeline.py tests/test_visualizer.py
git commit -m "feat(semseg): integrate Profile B into QC engine, mask visualizer, and Streamlit UI"
```
