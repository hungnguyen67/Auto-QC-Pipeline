# Profile A (`cvat_bbox_polygon_polyline`) QC Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the complete Profile A (`cvat_bbox_polygon_polyline` + `CVAT XML 1.1`) AutoQC pipeline (`models`, `config`, `cvat_xml_parser`, `normalizer`, `taxonomy_rules`, `attribute_rules`, `bbox_rules`, `polygon_rules`, `engine`, `reporter`, `cli`) with full `pytest` coverage on branch `feat/profile-a-qc-engine`.

**Architecture:** Read-only pipeline: `CVAT XML 1.1 + Images -> CVATXMLParser -> Canonical Normalizer -> Rule-Based QC Engine (FR-00..FR-05) -> Deterministic Reporter (errors.csv / errors.json + 3-state Gate) -> CLI`.

**Tech Stack:** Python 3.10+, NumPy >= 1.26, OpenCV (`cv2`), Shapely >= 2.1, Pillow (`PIL`), Pandas >= 2.2, PyYAML >= 6.0, Pytest >= 8.0.

**Spec:** `PROJECT_REQUIREMENTS.md`, `configs/qc_config.yaml`, `PROJECT_CONTEXT.md`, `docs/plans/2026-11-30-sync-mentor-spec.md`.

## Global Constraints

- **Read-only invariance:** QC Engine never modifies raw images/annotations and never uploads annotations to CVAT.
- **Config-driven rules:** 100% of numeric thresholds, class lists, and required attributes reside in `configs/qc_config.yaml` — zero hardcoded thresholds or class lists in rule modules.
- **ErrorRecord schema:** Every finding includes `frame_id`, `annotation_id`, `related_annotation_id`, `class_name`, `error_type`, `severity` (`"ERROR" | "WARNING"`), `qc_category` (`"Taxonomy" | "Geometry" | "Attributes" | "Instance_Overlap" | "Consistency"`), `guideline_ref` (`Optional[str]`), `cvat_issue_type` (`Optional[str]` — set only for `WARNING` requiring human judgment, `None` for certain `ERROR` unless spec explicitly specifies otherwise, e.g. `INVALID_CLASS_NAME` / `POLYGON_SELF_INTERSECTION` / `BBOX_TOO_SMALL`), `message`, `location`, `metrics`.
- **Determinism & Fault Tolerance:** Output sorted by `(frame_id, annotation_id, error_type)`. Malformed coordinates (`NaN`/`Inf`), missing images, or invalid geometries emit structured errors/logs and never crash the batch.
- **Shapely 2.x safety:** Filter `NaN`/`Inf` and `< 3` distinct vertices before calling Shapely; use `shapely.make_valid(geom, method="structure", keep_collapsed=False)` (never `buffer(0)`); never check `area == 0` before `make_valid`.

---

### Task 1: Core Data Models & YAML Config Loader

**Files:**
- Create: `src/qc_engine/__init__.py`
- Create: `src/qc_engine/models.py`
- Create: `src/qc_engine/config.py`
- Create: `tests/test_models_config.py`

**Requirements:**
1. `src/qc_engine/models.py`:
   - `Severity = Literal["ERROR", "WARNING"]`
   - `ShapeType = Literal["bbox", "polygon", "polyline", "mask"]`
   - `QCCategory = Literal["Taxonomy", "Geometry", "Attributes", "Instance_Overlap", "Consistency"]`
   - `BBox(frozen=True)` with `x_min, y_min, x_max, y_max` and `@property width, height, area` (`max(0.0, width) * max(0.0, height)`).
   - `PolygonGeometry` with `exterior: list[tuple[float, float]]`, `holes: list[list[tuple[float, float]]]`, `closed: bool = True`, `has_bezier: bool = False`.
   - `MaskGeometry` with `mask: Optional[np.ndarray] = None`, `origin_xy: tuple[int, int] = (0, 0)`, `full_size_wh: tuple[int, int] = (0, 0)`.
   - `AnnotationRecord` with `frame_id`, `annotation_id`, `class_name`, `shape_type`, `bbox`, `polygons`, `mask`, `attributes`, `track_id`, `group_id`, `z_order`, `color_hex`, `source_format="cvat_xml"`, plus `canonical_class_name: Optional[str] = None`.
   - `FrameRecord` with `frame_id`, `image_path`, `width`, `height`, `frame_attributes`, `annotations`, plus optional `image_load_error: Optional[str] = None`, `actual_size_wh: Optional[tuple[int, int]] = None`.
   - `ErrorRecord` with `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `message`, `location: dict[str, Any]`, `qc_category: str = "Geometry"`, `guideline_ref: Optional[str] = None`, `related_annotation_id: Optional[str] = None`, `cvat_issue_type: Optional[str] = None`, `metrics: dict[str, Any] = field(default_factory=dict)`.
2. `src/qc_engine/config.py`:
   - `QCConfig` dataclass holding `raw: dict[str, Any]`, `config_sha256: str`, `dataset: dict[str, Any]`, `gate: dict[str, Any]`, `class_alias_map: dict[str, str]`, `profiles: dict[str, Any]`, `rules: dict[str, Any]`.
   - `load_config(config_path: str | Path) -> QCConfig` reading UTF-8 YAML, computing SHA-256 of raw file bytes, validating required top-level keys (`dataset`, `gate`, `profiles`, `rules`), raising `ValueError` on invalid/missing config.
   - Helper methods `get_profile(profile_name: Optional[str] = None) -> dict[str, Any]` and `get_rule(rule_name: str) -> dict[str, Any]`.
3. `tests/test_models_config.py`:
   - Test `BBox` width/height/area (normal and inverted).
   - Test `load_config("configs/qc_config.yaml")` loads 3 profiles, `cvat_bbox_polygon_polyline` has 20 classes, `config_sha256` is 64-char hex, and missing config raises `FileNotFoundError`/`ValueError`.

---

### Task 2: CVAT XML 1.1 Parser & Canonical Normalizer

**Files:**
- Create: `src/qc_engine/parsers/base.py`
- Create: `src/qc_engine/parsers/cvat_xml_parser.py`
- Create: `src/qc_engine/parsers/normalizer.py`
- Update: `src/qc_engine/parsers/__init__.py`
- Create: `tests/test_cvat_xml_parser.py`

**Requirements:**
1. `src/qc_engine/parsers/base.py`: `BaseParser` ABC with `parse(annotation_path: Path, images_dir: Optional[Path] = None) -> list[FrameRecord]`.
2. `src/qc_engine/parsers/cvat_xml_parser.py`:
   - Parse CVAT for Images 1.1 XML (`<annotations><image id="..." name="..." width="..." height="...">...`).
   - Support `<box label="..." xtl="..." ytl="..." xbr="..." ybr="..." occluded="..." z_order="..." group_id="...">` and child `<attribute name="...">value</attribute>`.
   - Support `<polygon label="..." points="x0,y0;x1,y1;...">` and `<polyline label="..." points="...">` (`closed=False`).
   - Support `<mask label="..." rle="..." left="..." top="..." width="..." height="...">`: decode CVAT RLE (comma-separated integer run lengths starting with 0-run) into binary 2D `np.ndarray` and store `origin_xy=(left, top)` and `full_size_wh=(img_w, img_h)` so coordinates are offset by `(+left, +top)`.
   - Deterministic `annotation_id`: `f"{frame_id}::shape_{idx}"` (0-indexed per image in XML order).
   - Image inspection (read-only): if `images_dir` is provided, locate image case-insensitively (`.jpg`/`.JPG`/`.png`/`.jpeg`), read actual `(W, H)` via Pillow (`Image.open` without decoding pixels, falling back cleanly and recording `image_load_error` if missing or corrupt).
   - Fault tolerance: if a coordinate is `NaN`, `Inf`, or non-float, do not crash; store `float("nan")` or empty geometry so rule checks can emit `BBOX_INVALID_COORDS` / `POLYGON_INVALID_COORDS`.
3. `src/qc_engine/parsers/normalizer.py`:
   - `normalize_frames(frames: list[FrameRecord], config: QCConfig) -> list[FrameRecord]`:
   - Lowercase attribute keys; coerce `"true"`/`"false"` (case-insensitive) to `bool`.
   - Preserve `class_name` verbatim; populate `canonical_class_name = config.class_alias_map.get(class_name, class_name)`.
4. `tests/test_cvat_xml_parser.py`:
   - Test parsing box, polygon, polyline, cropped `<mask>` RLE with `(+left, +top)` offset, `<attribute>`, deterministic `annotation_id`, `NaN` coordinate fault tolerance, and image dimension reading.

---

### Task 3: Taxonomy & Attribute QC Rules (`FR-00`, `FR-04`)

**Files:**
- Create: `src/qc_engine/rules/base.py`
- Create: `src/qc_engine/rules/taxonomy_rules.py`
- Create: `src/qc_engine/rules/attribute_rules.py`
- Update: `src/qc_engine/rules/__init__.py`
- Create: `tests/test_taxonomy_attribute_rules.py`

**Requirements:**
1. `src/qc_engine/rules/base.py`: `BaseRule` ABC with `rule_id: str` and `evaluate(frame: FrameRecord, config: QCConfig, profile_name: str) -> list[ErrorRecord]`.
2. `src/qc_engine/rules/taxonomy_rules.py` (`FR-00`):
   - `IMAGE_SPEC_MISMATCH`:
     - If `frame.image_load_error` is set -> `ERROR` (`qc_category="Taxonomy"`, `guideline_ref="Image Spec"`).
     - If `dataset.verify_image_dimensions` and `frame.actual_size_wh` differs from `dataset.expected_image_size` or `(frame.width, frame.height)` -> `ERROR`.
     - If image extension (lowercased) not in `dataset.allowed_image_extensions` -> `WARNING`.
   - `INVALID_CLASS_NAME`: `ann.class_name` not in `profile["allowed_shapes_by_class"]` -> `ERROR`, `qc_category="Taxonomy"`, `cvat_issue_type="UNCERTAIN_SCOPE"`.
   - `INVALID_SHAPE_FOR_CLASS`: `ann.class_name` is valid, but `ann.shape_type` not in `allowed_shapes_by_class[ann.class_name]` -> `ERROR`, `qc_category="Taxonomy"`.
3. `src/qc_engine/rules/attribute_rules.py` (`FR-04`):
   - Check `frame_required`, `by_shape[ann.shape_type]`, and `by_class[ann.class_name]` from `profile["required_attributes"]`.
   - `MISSING_REQUIRED_ATTRIBUTE`: key missing, `None`, or `""` -> `ERROR`, `qc_category="Attributes"`, `cvat_issue_type="ATTRIBUTE_CHECK"`.
   - `INVALID_ATTRIBUTE_VALUE`: if schema specifies `"bool"` and value is not `bool`; or if schema specifies list of allowed values and value not in list -> `ERROR`, `qc_category="Attributes"`, `cvat_issue_type="ATTRIBUTE_CHECK"`.
   - `TRUNCATED_BOUNDARY_MISMATCH`: for valid `bbox` with `truncated is False`, if `x_min <= boundary_touch_px` or `y_min <= boundary_touch_px` or `x_max >= W - boundary_touch_px` or `y_max >= H - boundary_touch_px` (using `rules.bbox_bounds.boundary_touch_px` and frame `(W, H)`) -> `WARNING`, `qc_category="Attributes"`, `cvat_issue_type="ATTRIBUTE_CHECK"`.
4. `tests/test_taxonomy_attribute_rules.py`:
   - Positive cases: `person` instead of `pedestrian`, `car` as `polygon`, `lane/single white` as `polygon`, missing `occluded`, invalid `occluded`, boundary-touching box with `truncated=False`, wrong image size.
   - Hard negative cases: all 20 Profile A classes with valid shapes, center box with `truncated=False`, box touching border with `truncated=True`.

---

### Task 4: BBox Geometry QC Rules (`FR-01`, `FR-02`, `FR-03`)

**Files:**
- Create: `src/qc_engine/rules/bbox_rules.py`
- Create: `tests/test_bbox_rules.py`

**Requirements:**
1. `src/qc_engine/rules/bbox_rules.py`:
   - `FR-01` (`rules.bbox_bounds`):
     - `BBOX_INVALID_COORDS` (`ERROR`, `qc_category="Geometry"`): any coordinate not `math.isfinite`, or `x_min >= x_max` or `y_min >= y_max`.
     - `BBOX_OUT_OF_BOUNDS` (`qc_category="Geometry"`): `overshoot = max(0.0, -x_min, -y_min, x_max - W, y_max - H)`. If `overshoot > tolerance_px` -> `ERROR`; elif `0.0 < overshoot <= tolerance_px` -> `WARNING`.
   - `FR-02` (`rules.bbox_tiny`):
     - Skip boxes with `BBOX_INVALID_COORDS`.
     - Lookup `(min_width_px, min_height_px, min_area_px2)` in `per_class_overrides.get(ann.class_name)` else defaults.
     - If `width <= hard_noise_px` or `height <= hard_noise_px` -> `BBOX_TOO_SMALL` (`ERROR`).
     - Elif `width < min_w` or `height < min_h` or `area < min_area` -> `BBOX_TOO_SMALL` (`WARNING`, `cvat_issue_type="LOW_VISIBILITY"`).
   - `FR-03` (`rules.bbox_duplicate`):
     - Group valid boxes by `class_name` within the frame. Check each pair `(A, B)` (`i < j`):
     - If both have `track_id` and `A.track_id == B.track_id` -> `DUPLICATE_TRACK_ID_IN_FRAME` (`ERROR`, `related_annotation_id=B.annotation_id`).
     - If both have `track_id` and `A.track_id != B.track_id` and `ignore_if_distinct_track_id` -> skip.
     - Compute `iou`, `d_norm = center_dist / max(diag_A, diag_B)`, `r_area = min(area_A, area_B) / max(area_A, area_B)`.
     - If `iou >= iou_error_threshold` and `d_norm <= max_center_dist_ratio` and `r_area >= min_area_ratio`:
       - If `downgrade_if_occluded` and (`A.attributes.get("occluded") is True` or `B.attributes.get("occluded") is True` or (`A.z_order is not None and B.z_order is not None and A.z_order != B.z_order`)) -> `WARNING` (`cvat_issue_type="UNCERTAIN_BOUNDARY"`), else `ERROR`.
     - Elif `iou >= iou_warning_threshold` and `d_norm <= 1.5 * max_center_dist_ratio` and `r_area >= 0.85 * min_area_ratio`:
       - `WARNING` (`cvat_issue_type="UNCERTAIN_BOUNDARY"`).
     - Record `related_annotation_id=B.annotation_id` and `metrics={"iou": ..., "center_dist_ratio": ..., "area_ratio": ...}`.
2. `tests/test_bbox_rules.py`:
   - Positive: NaN, inverted box, out of bounds > 1px (`ERROR`) & <= 1px (`WARNING`), click noise <= 2px (`ERROR`), small car (`WARNING`), copy-paste duplicate (`ERROR`), duplicate `track_id` (`ERROR`).
   - Hard negative: exact `(0, 0, W, H)` box, valid `traffic light` `6x10 px`, two cars `IoU=0.65`, occluded overlapping cars downgraded to `WARNING`, `rider` overlapping `motorcycle` (different classes).

---

### Task 5: Polygon & Polyline Geometry QC Rules (`FR-05`)

**Files:**
- Create: `src/qc_engine/rules/polygon_rules.py`
- Create: `tests/test_polygon_rules.py`

**Requirements:**
1. `src/qc_engine/rules/polygon_rules.py` (`rules.polygon_validity`, `rules.polyline_validity`):
   - For `shape_type == "polygon"` (`area/*` in Profile A):
     - `POLYGON_INVALID_COORDS` (`ERROR`): any vertex with non-finite (`NaN`/`Inf`) coordinate — checked BEFORE Shapely!
     - `POLYGON_REPEATED_VERTICES` (`WARNING`): consecutive identical vertices.
     - Deduplicate consecutive identical vertices for vertex-count check; if `< 3` distinct vertices -> `POLYGON_TOO_FEW_VERTICES` (`ERROR`).
     - Bounds check: if any vertex exceeds `[0, W] x [0, H]` by `> bounds_tolerance_px` -> `GEOMETRY_OUT_OF_BOUNDS` (`ERROR`); elif `> 0` -> `WARNING`.
     - Build `shapely.geometry.Polygon(exterior, holes)`.
     - If `not geom.is_valid`:
       - Call `shapely.validation.explain_validity(geom)` and parse `Self-intersection[x y]` into `location["point"] = [x, y]` if present.
       - Emit `POLYGON_SELF_INTERSECTION` (`ERROR`, `qc_category="Geometry"`, `cvat_issue_type="UNCERTAIN_BOUNDARY"`).
     - Repair trial: `repaired = shapely.make_valid(geom, method="structure", keep_collapsed=False)` (never `buffer(0)`!). Measure `repaired.area` AFTER `make_valid`: if `repaired.area <= 0` or `repaired.area < min_polygon_area_px2` -> `POLYGON_ZERO_AREA` (`ERROR`).
     - Provide `compute_repair_preview(poly: PolygonGeometry) -> list[list[tuple[float, float]]]` helper for UI without mutating inputs.
   - For `shape_type == "polyline"` (`lane/*` in Profile A):
     - `POLYGON_INVALID_COORDS` (`ERROR`) on `NaN`/`Inf`.
     - `GEOMETRY_OUT_OF_BOUNDS` (`ERROR` / `WARNING`) if vertices exceed bounds.
     - `POLYLINE_INVALID`:
       - If `poly.closed` is `True` -> `ERROR`.
       - If `< 2` distinct vertices -> `ERROR`.
       - Compute total Euclidean length; if `< min_length_px` -> `ERROR`.
       - If any segment length `> max_segment_jump_ratio * frame.width` -> `WARNING` (`cvat_issue_type="UNCERTAIN_BOUNDARY"`).
2. `tests/test_polygon_rules.py`:
   - Positive: bowtie polygon (must detect `POLYGON_SELF_INTERSECTION` and NOT falsely trigger `POLYGON_ZERO_AREA` before `make_valid`), figure-8 with `location["point"]`, `< 3` vertices, `NaN` vertex, out-of-bounds vertex, closed polyline, 1-vertex polyline, long jump polyline.
   - Hard negative: valid concave L-shape polygon, valid polygon with interior hole, valid curved `lane/single white` polyline.

---

### Task 6: QC Engine Orchestrator, Reporter, Gate & CLI

**Files:**
- Create: `src/qc_engine/engine.py`
- Create: `src/qc_engine/reporter.py`
- Create: `src/qc_engine/cli.py`
- Update: `src/qc_engine/__init__.py`
- Create: `tests/test_e2e_pipeline.py`

**Requirements:**
1. `src/qc_engine/engine.py`:
   - `QCRunResult` dataclass with `profile`, `dataset_format`, `config_sha256`, `summary`, `errors: list[ErrorRecord]`, `gate_decision: Literal["RELEASE", "HOLD", "REWORK"]`, `exit_code: int`.
   - `run_qc(frames: list[FrameRecord], config: QCConfig, profile_name: Optional[str] = None, dataset_format: str = "cvat_xml", reviewed_warnings_path: Optional[Path] = None) -> QCRunResult`:
     - Runs `TaxonomyRule`, `AttributeRule`, `BBoxRule`, `PolygonRule` (respecting `enabled` flags in `config.rules`).
     - Wraps per-frame/per-rule execution in `try/except` so a single malformed frame/annotation logs/records an error without crashing the batch.
     - Deterministic sort: `(e.frame_id, e.annotation_id, e.error_type, e.message)`.
     - Loads `reviewed_warnings.json` if provided (keyed by `(frame_id, annotation_id, error_type)`).
     - Gate logic:
       - `error_count > 0` -> `REWORK` (exit `20`)
       - `error_count == 0` and `(unreviewed_warning_frames / max(1, total_frames)) >= warn_ratio_hold` -> `HOLD` (exit `10`)
       - Otherwise -> `RELEASE` (exit `0`).
2. `src/qc_engine/reporter.py`:
   - `write_reports(result: QCRunResult, out_dir: Path) -> tuple[Path, Path]`:
     - Writes `errors.csv` (UTF-8-SIG) with columns: `frame_id, annotation_id, related_annotation_id, class_name, error_type, severity, qc_category, cvat_issue_type, guideline_ref, message, loc_x_min, loc_y_min, loc_x_max, loc_y_max, loc_point_x, loc_point_y, metrics_json`.
     - Writes `errors.json` with `schema_version="1.0.0"`, `generated_at_utc`, `profile`, `dataset_format`, `config_sha256`, `summary`, `errors`.
3. `src/qc_engine/cli.py`:
   - `python -m qc_engine.cli --input <xml> --images <dir> --format cvat_xml --profile cvat_bbox_polygon_polyline --config configs/qc_config.yaml --out reports/ [--reviewed reports/reviewed_warnings.json]`
   - Returns exit code `0`, `10`, `20`, or `1` on runtime/input error.
4. `tests/test_e2e_pipeline.py`:
   - Full E2E test on synthetic CVAT XML (clean frames + injected errors): verifies `errors.csv` byte-for-byte determinism across 2 runs, `errors.json` schema, Gate `REWORK`/`HOLD`/`RELEASE` + `reviewed_warnings.json` transition `HOLD -> RELEASE`, read-only SHA-256 invariance of input files, and CLI exit codes.
