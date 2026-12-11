# Profile A Run Scoring — Result

Scored against the ground-truth manifests:
- Run 1 → `private/mentor_test/05_drive_smoke/MANIFEST_BAO_CAO.csv`
- Run 2 → `private/mentor_test/04_extra_smoke/MANIFEST_BAO_CAO.csv`

## Summary

| Run | Dataset | Frames | Findings | Errors | Warnings | Gate | TP | FP | FN | Precision | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Run 1 | Drive Smoke (S01–S25) | 25 | 18 | 12 | 6 | REWORK | 17 | 0 | 0 | 100% | 100% |
| Run 2 | Extra Smoke (E01–E06) | 6 | 10 | 7 | 3 | REWORK | 10 | 0 | 0 | 100% | 100% |

- **TP** — expected defect reported on the same frame with the same error code and severity.
- **FP** — a clean hard-negative frame was flagged.
- **FN** — a planted defect was missed.

## Run 1 — Drive Smoke

All 17 planted positives were detected; all 8 hard-negative frames stayed clean.

| Frame | Expected code | Severity | Result |
| --- | --- | --- | --- |
| S03 | BBOX_OUT_OF_BOUNDS | ERROR | TP |
| S04 | BBOX_OUT_OF_BOUNDS | ERROR | TP |
| S05 | BBOX_INVALID_COORDS | ERROR | TP |
| S06 | BBOX_INVALID_COORDS | ERROR | TP |
| S07 | BBOX_DUPLICATE_SAME_CLASS | ERROR | TP |
| S08 | INVALID_CLASS_NAME | ERROR | TP |
| S09 | BBOX_TOO_SMALL | ERROR | TP |
| S10 | BBOX_TOO_SMALL | WARNING | TP |
| S11 | MISSING_REQUIRED_ATTRIBUTE | ERROR | TP (two rows: occluded + truncated) |
| S12 | TRUNCATED_BOUNDARY_MISMATCH | WARNING | TP |
| S13 | POLYGON_SELF_INTERSECTION | ERROR | TP |
| S14 | POLYGON_REPEATED_VERTICES | WARNING | TP |
| S15 | INVALID_SHAPE_FOR_CLASS | ERROR | TP |
| S16 | POLYLINE_INVALID | WARNING | TP |
| S19 | BBOX_DUPLICATE_SAME_CLASS | WARNING | TP |
| S23 | BBOX_OUT_OF_BOUNDS | WARNING | TP |
| S24 | POLYGON_TOO_FEW_VERTICES | ERROR | TP |

Hard negatives (no finding): S01, S02, S17, S18, S20, S21, S22, S25. No FP, no FN, no code/severity mismatch.

## Run 2 — Extra Smoke

All 10 planted positives were detected; the 2 hard-negative frames stayed clean.

| Frame | Expected code | Severity | Result |
| --- | --- | --- | --- |
| E01 | BBOX_OUT_OF_BOUNDS | ERROR | TP |
| E02 | BBOX_TOO_SMALL | ERROR | TP |
| E02 | BBOX_DUPLICATE_SAME_CLASS | ERROR | TP |
| E03 | TRUNCATED_BOUNDARY_MISMATCH | WARNING | TP |
| E03 | POLYGON_SELF_INTERSECTION | ERROR | TP |
| E04 | POLYLINE_INVALID | WARNING | TP |
| E05 | INVALID_SHAPE_FOR_CLASS | ERROR | TP |
| E05 | MISSING_REQUIRED_ATTRIBUTE | ERROR | TP |
| E06 | POLYGON_REPEATED_VERTICES | WARNING | TP |
| E06 | INVALID_CLASS_NAME | ERROR | TP |

Hard negatives (no finding): E01 car, E04 traffic light. No FP, no FN, no code/severity mismatch.

## Notes

- Both runs ended at **REWORK** because they contain at least one ERROR. This is expected: the datasets intentionally carry planted defects.
- Warnings were left unreviewed in both runs (6 in Run 1, 3 in Run 2). Reviewing them in the UI can move the gate, but does not change the TP/FP/FN count above.
- No `IMAGE_SPEC_MISMATCH` was reported in either run.
