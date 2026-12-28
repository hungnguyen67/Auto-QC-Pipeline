# Gate & rules

[← Back to the README](../README.md)

## The gate

One decision per run, expressed as an exit code:

- `0` **RELEASE** — no `ERROR`, unapproved `WARNING` below 10% of frames
- `10` **HOLD** — no `ERROR`, but unapproved `WARNING` at or above 10%
- `20` **REWORK** — at least one `ERROR` survives
- `1` **RUNTIME_ERROR** — bad arguments or unreadable input

The 10% divisor is `gate.warn_ratio_hold` in `configs/qc_config.yaml`. A `WARNING` leaves the ratio
as soon as a reviewer signs it off (`POST /api/reviewed`, or `--reviewed` on the CLI, which reads
`reports/reviewed_warnings.json` and recomputes the gate).

## Data profiles

- `cvat_bbox_polygon_polyline` — the primary flow: 10 BBox classes, `area/direct` and
  `area/alternative` polygons, 8 `lane/*` polylines, `occluded` + `truncated` required on boxes.
- `cvat_semantic_seg` — 19 classes with `color_map_hex`, `z_order` overlap, unlabelled pixels,
  duplicate instances.
- `bdd100k` — `det_20`, `poly2d`, RGBA bitmasks; reports `MASK_BBOX_MISALIGNED`.
- `bdd100k_ins_seg_pilot` — pilot variant, attribute checks skipped because `ins_seg` has none.

Class names are normalised through `class_alias_map` first (`pedestrian` → `person`,
`traffic light` → `traffic_light`, …), so a CVAT job that still uses the old vocabulary does not
fail taxonomy checks.

## Thresholds

BBox:

- out of bounds: ≤ 1 px is a `WARNING`, more is an `ERROR` (`tolerance_px: 1.0`)
- too small: under 8×8 px or 64 px²; traffic lights 4×6 / 24, traffic signs 5×5 / 25
- duplicate in the same class: IoU ≥ 0.90 `ERROR`, ≥ 0.75 `WARNING`, plus centre offset ≤ 10% of
  the diagonal and area ratio ≥ 0.80

Polygon / polyline:

- bounds tolerance 1 px, minimum area 16 px² measured **after** `make_valid`
- polyline minimum length 5 px, a single segment longer than 60% of the image width is flagged

Semantic segmentation and mask–box alignment:

- cross-class overlap above 25 px² is an `ERROR`, unlabelled pixels above 5% a `WARNING`
- mask vs box: IoU below 0.70 `ERROR`, below 0.85 `WARNING`; an edge drift above 12 px is an
  `ERROR` on its own, because IoU forgives big objects
- objects up to 32×32 px only fail when the edge drifts more than 3 px

Job level: class-count z-score above 2, area drift above 50%, attribute-rate shift above 25%.

Every number above lives in `configs/qc_config.yaml`; nothing is hard-coded in the rules.

## Findings

25 `error_type` values are emitted today:

| Family | Codes |
| :--- | :--- |
| Box | `BBOX_OUT_OF_BOUNDS`, `BBOX_TOO_SMALL`, `BBOX_DUPLICATE_SAME_CLASS`, `BBOX_INVALID_COORDS` |
| Polygon | `POLYGON_SELF_INTERSECTION`, `POLYGON_TOO_FEW_VERTICES`, `POLYGON_REPEATED_VERTICES`, `POLYGON_ZERO_AREA`, `POLYGON_INVALID_COORDS` |
| Polyline | `POLYLINE_INVALID` |
| Taxonomy | `INVALID_CLASS_NAME`, `INVALID_SHAPE_FOR_CLASS`, `GEOMETRY_OUT_OF_BOUNDS`, `DUPLICATE_TRACK_ID_IN_FRAME` |
| Attributes | `MISSING_REQUIRED_ATTRIBUTE`, `INVALID_ATTRIBUTE_VALUE` |
| Mask / seg | `MASK_BBOX_MISALIGNED`, `MASK_EMPTY`, `SEMSEG_CLASS_OVERLAP`, `SEMSEG_UNLABELED_GAPS`, `COLOR_MAP_MISMATCH`, `INSTANCE_OVERLAP_OR_DUPLICATE` |
| Job / infra | `IMAGE_SPEC_MISMATCH`, `TRUNCATED_BOUNDARY_MISMATCH`, `RULE_EXECUTION_ERROR` |

Each finding carries `frame_id`, `annotation_id`, `class_name`, `severity`, `message`, `location`,
`metrics` and `guideline_ref` — the same shape in the CSV, the JSON, the overlay and the API.

## Triage

`configs/triage.yaml` routes a finding to one of three lanes, first match wins
(`by_error_type` → `by_cvat_issue_type` → `by_severity`):

- `SELF_FIX` — the annotator can fix it from the coordinates alone; `ERROR` defaults here
- `ASK_LEAD` — boundary, visibility or attribute calls; `WARNING` defaults here
- `ASK_MODELING` — class or scope uncertainty that needs the customer

## What is not checked

No model training, no learned classifier, no "repair" write-back. `COCO` input and `FR-11` are
`P2`, and the `Consistency` tab is not wired to the backend yet.
