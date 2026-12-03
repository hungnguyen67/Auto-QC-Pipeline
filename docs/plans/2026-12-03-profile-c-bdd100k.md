# Profile C (`bdd100k`) QC Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Profile C (`bdd100k` — `det_20` BBox, `poly2d` with cubic Bezier `'C'` tessellation, `10K ins_seg` RGBA bitmask decoding, and `FR-06` `MASK_BBOX_MISALIGNED` / `MASK_EMPTY` dual-criterion alignment QC) across `BDD100KParser`, `MaskBBoxRule`, `engine.py`, `cli.py`, and `app/streamlit_app.py` on branch `feat/profile-c-bdd100k`.

**Architecture:** `BDD100KParser(BaseParser)` parses BDD100K/Scalabel JSON (`box2d`, `poly2d` with Bezier `'C'` discretization, frame attributes) and optional `10K ins_seg` RGBA PNG bitmasks into `FrameRecord`s. `MaskBBoxRule(BaseRule)` pairs BBox + Mask/Polygon by `annotation_id`/`group_id`, merges multi-fragment masks/polygons, and evaluates `IoU` + `max_edge_delta_px` (`FR-06`). `engine.py`, `cli.py`, and `app/streamlit_app.py` wire `--format bdd100k` and `--profile bdd100k` end-to-end.

**Tech Stack:** Python 3.10+, NumPy >= 1.26, Pillow (`PIL`) >= 10.0, Shapely >= 2.1, OpenCV (`cv2`), PyYAML >= 6.0, Streamlit >= 1.35, Pytest >= 8.0.

**Spec:** `PROJECT_REQUIREMENTS.md` (Sections 2.1, 2.3, 4.2, 5 `FR-06`, `FR-08`, `FR-09`), `configs/qc_config.yaml`, `PROJECT_CONTEXT.md`.

## Global Constraints

- **Read-only invariance:** QC Engine never modifies raw BDD100K JSON, RGBA bitmask PNGs, or `.jpg` images.
- **Config-driven rules:** All 12 `bdd100k` class names, `frame_required` (`weather`, `scene`, `timeofday`), `by_shape`, `by_class` (`trafficLightColor`, `areaType`), `bezier_samples_per_segment` (`8`), and `mask_bbox_alignment` thresholds (`iou_error_threshold: 0.70`, `iou_warning_threshold: 0.85`, `max_edge_delta_px_error: 12.0`, `max_edge_delta_px_warn: 5.0`, `small_object_area_px2: 1024.0`, `small_object_min_delta_px: 3.0`) are read from `configs/qc_config.yaml`.
- **Taxonomy preservation:** `BDD100KParser` preserves verbatim class names (`person`, `motor`, `bike`, `drivable area`, `lane`, `traffic light`, `traffic sign`), while `normalize_frames` populates `canonical_class_name` via `class_alias_map`.
- **Bezier `'C'` tessellation:** `poly2d` vertices with `'C'` in `types` must be discretized into linear segments before creating `PolygonGeometry` / Shapely polygons (`has_bezier=True`).
- **Fault tolerance & determinism:** Malformed JSON records, `NaN`/`Inf` coordinates, missing images/bitmasks, and empty masks never crash the batch; findings are sorted deterministically by `(frame_id, annotation_id, error_type, message)`.

## Review Focus

- **Cubic Bezier `'C'` segment indexing:** `poly2d` with `types="LCCC"` (start `'L'` + 3 Bezier points `'C','C','C'`) and closed vs open `poly2d` wrap-around must tessellate cleanly without `IndexError` when `len(types) != len(vertices)` or `len(vertices) < 4`.
- **Small object dual-criterion (`<= 1024 px²`):** A `20x20` (`400 px²`) box + mask shifted by `1 px` (`IoU ≈ 0.90`, `delta_max = 1.0 <= 3.0`) must NOT trigger `MASK_BBOX_MISALIGNED`, whereas shifted by `5 px` (`IoU < 0.70` and `delta_max = 5.0 > 3.0`) MUST emit `ERROR`.
- **Large object edge-delta catch (`> 1024 px²`):** A large `200x200` (`40000 px²`) box + mask where `IoU = 0.88` (`>= 0.85`) but one edge is off by `15.0 px` (`> 12.0`) MUST emit `MASK_BBOX_MISALIGNED` (`ERROR`) because of the dual `OR` criterion.
- **Multi-fragment union (`unary_union` / mask OR):** An occluded car split into 2 polygon/mask fragments sharing `group_id="grp_1"` with a `bbox` whose bounds match their union must NOT emit `MASK_BBOX_MISALIGNED`.
- **10K `ins_seg` RGBA bitmask decoding:** Background pixels (`R == 0` and `B == 0` and `A == 0`, or `alpha == 0` / background `R == 0` depending on encoding) must not be emitted as foreground instance masks, and `mask` coordinates must stay aligned to `(W, H)`.

---

### Task 1: BDD100K JSON + Bezier `'C'` + `10K ins_seg` Bitmask Parser

**Files:**
- Create: `src/qc_engine/parsers/bdd100k_parser.py`
- Modify: `src/qc_engine/parsers/__init__.py`
- Create: `tests/test_bdd100k_parser.py`

**Interfaces:**
- Consumes: `BaseParser` (`src/qc_engine/parsers/base.py`), `FrameRecord`, `AnnotationRecord`, `BBox`, `PolygonGeometry`, `MaskGeometry` (`src/qc_engine/models.py`).
- Produces: `BDD100KParser(BaseParser)` with `__init__(self, bezier_samples: int = 8, ins_seg_dir: Optional[Path] = None)` and `parse(self, annotation_path: Path, images_dir: Optional[Path] = None) -> list[FrameRecord]`.

- [ ] **Step 1: Write the failing tests in `tests/test_bdd100k_parser.py`**

Write tests covering:
1. `test_bdd100k_parser_inherits_base_parser`: `issubclass(BDD100KParser, BaseParser)`.
2. `test_parse_box2d_and_frame_attributes`: parses `name`, `attributes` (`weather`, `scene`, `timeofday`), `box2d` (`x1, y1, x2, y2`), `trafficLightColor`, `occluded`, `truncated`, and deterministic `annotation_id`.
3. `test_parse_poly2d_with_bezier_c_tessellation`: parses `poly2d` with `types="LCCC"` (`closed=True` -> `drivable area`, `closed=False` -> `lane`), verifies `has_bezier=True` and discretized `len(exterior) > 4` lying on the cubic Bezier curve.
4. `test_parse_ins_seg_rgba_bitmask_instances`: creates a synthetic RGBA PNG (`R=3` car, `B=0, A=1` instance 1; `R=3, B=0, A=2` instance 2; background `0,0,0,0`), parses it via `ins_seg_dir`, and verifies 2 `MaskGeometry` annotations with accurate binary masks.
5. `test_bdd100k_fault_tolerance_nan_and_malformed_poly2d`: non-finite `box2d` coords -> `float("nan")`, malformed `types` length -> no crash, missing image -> `image_load_error` set.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_bdd100k_parser.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'qc_engine.parsers.bdd100k_parser'`.

- [ ] **Step 3: Implement `BDD100KParser` in `src/qc_engine/parsers/bdd100k_parser.py` and export in `src/qc_engine/parsers/__init__.py`**

Implement:
- `_tessellate_poly2d(vertices, types, closed, samples_per_segment)` for `'L'` and cubic Bezier `'C'` segments.
- `_decode_ins_seg_png(png_path)` reading RGBA via Pillow (`Image.open`), extracting unique non-zero `(R, B, A)` instances where `R > 0`.
- Reuse `_parse_coord`, `_find_image_file`, `_inspect_image` patterns cleanly (shared or local read-only inspection).

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_bdd100k_parser.py -v`
Expected: PASS (5/5 tests green).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/parsers/bdd100k_parser.py src/qc_engine/parsers/__init__.py tests/test_bdd100k_parser.py
git commit -m "feat(parsers): add BDD100K JSON, Bezier poly2d, and 10K ins_seg bitmask parser"
```

---

### Task 2: Mask / Polygon ↔ BBox Alignment Rule (`FR-06`)

**Files:**
- Create: `src/qc_engine/rules/mask_bbox_rules.py`
- Modify: `src/qc_engine/rules/__init__.py`
- Create: `tests/test_mask_bbox_rules.py`

**Interfaces:**
- Consumes: `BaseRule`, `empty_location` (`src/qc_engine/rules/base.py`), `FrameRecord`, `AnnotationRecord`, `BBox`, `ErrorRecord` (`src/qc_engine/models.py`), `QCConfig` (`src/qc_engine/config.py`).
- Produces: `MaskBBoxRule(BaseRule)` with `rule_id = "mask_bbox_alignment"` and `evaluate(frame, config, profile_name) -> list[ErrorRecord]`.

- [ ] **Step 1: Write the failing tests in `tests/test_mask_bbox_rules.py`**

Write tests covering:
1. `test_mask_bbox_rule_skips_when_no_pairs_or_disabled`: returns `[]` on BBox-only frames (`det_20`) or `cvat_semantic_seg` masks without paired bboxes.
2. `test_mask_empty_emits_error`: paired `bbox` + all-zero `MaskGeometry` emits `MASK_EMPTY` (`ERROR`).
3. `test_mask_bbox_misaligned_error_and_warning_by_iou_and_edge_delta`:
   - `IoU < 0.70` -> `MASK_BBOX_MISALIGNED` (`ERROR`, `cvat_issue_type="UNCERTAIN_BOUNDARY"`, `location["bbox"]` and `location["mask_bbox"]` populated).
   - Large object (`200x200`) with `IoU = 0.88` (`>= 0.85`) but `delta_max = 15.0 px` (`> 12.0`) -> `ERROR`.
   - Object with `IoU = 0.78` (`0.70 <= IoU < 0.85`) -> `WARNING`.
4. `test_small_object_pixel_jitter_ignored_vs_large_shift_flagged`:
   - `20x20` (`400 px² <= 1024`) shifted by `1 px` -> `0` errors.
   - `20x20` shifted by `5 px` (`IoU < 0.70` and `delta_max = 5.0 > 3.0`) -> `ERROR`.
5. `test_multi_fragment_polygon_and_mask_union_matches_bbox`:
   - 2 polygon fragments sharing `group_id="g1"` with a `bbox` matching their `unary_union` -> `0` errors.
   - 2 cropped `<mask>` fragments with `origin_xy=(left, top)` sharing `group_id="g2"` with a `bbox` matching their union -> `0` errors.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_mask_bbox_rules.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'qc_engine.rules.mask_bbox_rules'`.

- [ ] **Step 3: Implement `MaskBBoxRule` in `src/qc_engine/rules/mask_bbox_rules.py` and export in `src/qc_engine/rules/__init__.py`**

Pair `(bbox_ann, mask_or_poly_anns)` when an annotation has both `bbox` and `mask`/`polygons` OR when `group_id` matches a `bbox` annotation in the same frame. Compute `mask_bbox` from binary mask (`np.where(M > 0)` shifted by `origin_xy`) or `shapely.unary_union(polys).bounds`. Evaluate `IoU` and `delta_max` against `config.get_rule("mask_bbox_alignment")`.

- [ ] **Step 4: Run tests to verify pass**

Run: `pytest tests/test_mask_bbox_rules.py -v`
Expected: PASS (5/5 tests green).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/rules/mask_bbox_rules.py src/qc_engine/rules/__init__.py tests/test_mask_bbox_rules.py
git commit -m "feat(rules): implement MaskBBoxRule (FR-06) with multi-fragment union and dual IoU/delta criteria"
```

---

### Task 3: Engine, CLI, Streamlit UI & Profile C E2E Integration

**Files:**
- Modify: `src/qc_engine/engine.py`
- Modify: `src/qc_engine/cli.py`
- Modify: `app/streamlit_app.py`
- Test: `tests/test_e2e_pipeline.py`

**Interfaces:**
- Consumes: `BDD100KParser` (`src/qc_engine/parsers/bdd100k_parser.py`), `MaskBBoxRule` (`src/qc_engine/rules/mask_bbox_rules.py`).
- Produces: `--format bdd100k` and `--ins-seg-dir` in `cli.py`, `MaskBBoxRule()` in `engine.py`, `bdd100k` JSON upload & format selection in `app/streamlit_app.py`.

- [ ] **Step 1: Write failing E2E tests in `tests/test_e2e_pipeline.py`**

Add:
1. `test_e2e_profile_c_bdd100k_det20_and_poly2d_pipeline`: writes a synthetic BDD100K JSON (missing `trafficLightColor` on `traffic light`, valid `weather="undefined"`, `drivable area` with `poly2d` Bezier `'C'` and `areaType="direct"`, `lane` polyline) + `1280x720` image, runs `cli.main(["--input", ..., "--images", ..., "--format", "bdd100k", "--profile", "bdd100k", "--config", "configs/qc_config.yaml", "--out", ...])`, asserts exit code `20` (`REWORK`) and `MISSING_REQUIRED_ATTRIBUTE` for `trafficLightColor` while `weather="undefined"` passes.
2. `test_streamlit_app_profile_c_bdd100k`: exercises `AppTest` / `run_qc_pipeline_cached` with `dataset_format="bdd100k"` and `profile_name="bdd100k"` with 0 exceptions.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_e2e_pipeline.py::test_e2e_profile_c_bdd100k_det20_and_poly2d_pipeline tests/test_e2e_pipeline.py::test_streamlit_app_profile_c_bdd100k -v`
Expected: FAIL (`Unsupported format 'bdd100k'` in `cli.py`).

- [ ] **Step 3: Wire `MaskBBoxRule` into `engine.py`, `--format bdd100k` + `--ins-seg-dir` into `cli.py`, and format selector into `app/streamlit_app.py`**

1. `src/qc_engine/engine.py`: add `MaskBBoxRule()` to default `active_rules` in `run_qc(...)`.
2. `src/qc_engine/cli.py`: add `--ins-seg-dir` optional argument, support `--format bdd100k` using `BDD100KParser(bezier_samples=..., ins_seg_dir=...)`.
3. `app/streamlit_app.py`: add `dataset_format` selectbox (`cvat_xml` | `bdd100k`) and accept `["xml", "json"]` in `st.file_uploader`, routing `bdd100k` through `BDD100KParser` in `run_qc_pipeline_cached`.

- [ ] **Step 4: Run full test suite**

Run: `pytest -q`
Expected: All tests PASS with pristine output.

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/engine.py src/qc_engine/cli.py app/streamlit_app.py tests/test_e2e_pipeline.py
git commit -m "feat(profile-c): wire BDD100KParser and MaskBBoxRule into engine, CLI, and Streamlit UI"
```
