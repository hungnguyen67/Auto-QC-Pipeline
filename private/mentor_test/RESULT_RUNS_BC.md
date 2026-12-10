# Profile B & C Run Scoring — Result

Scored against:
- Profile B → `private/mentor_test/06_profile_b_semseg/MANIFEST_BAO_CAO.csv`
- Profile C → `private/mentor_test/07_profile_c_bdd100k/MANIFEST_BAO_CAO.csv`

## Summary

| Run | Profile | Frames | Findings | Errors | Warnings | Gate | TP | FP | FN | Precision | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Run B | SemSeg (`cvat_semantic_seg`) | 6 | 4 | 1 | 3 | REWORK | 4 | 0 | 0 | 100% | 100% |
| Run C | BDD100K (`bdd100k`) | 7 | 5 | 5 | 0 | REWORK | 5 | 0 | 0 | 100% | 100% |

- **TP** — expected defect reported on the same frame with the same code and severity.
- **FP** — a clean hard-negative frame was flagged.
- **FN** — a planted defect was missed.

## Profile B — SemSeg

| Frame | Expected code | Severity | Result |
| --- | --- | --- | --- |
| B02 | SEMSEG_CLASS_OVERLAP | ERROR | TP |
| B03 | COLOR_MAP_MISMATCH | WARNING | TP |
| B04 | SEMSEG_UNLABELED_GAPS | WARNING | TP |
| B05 | INSTANCE_OVERLAP_OR_DUPLICATE | WARNING | TP |

Hard negatives (no finding): B01, B06. No FP, no FN, no code/severity mismatch.

## Profile C — BDD100K

| Frame | Expected code | Severity | Result |
| --- | --- | --- | --- |
| C02 | INVALID_ATTRIBUTE_VALUE | ERROR | TP |
| C03 | MISSING_REQUIRED_ATTRIBUTE | ERROR | TP |
| C04 | MASK_BBOX_MISALIGNED | ERROR | TP |
| C06 | MASK_BBOX_MISALIGNED | ERROR | TP |
| C07 | MISSING_REQUIRED_ATTRIBUTE | ERROR | TP |

Hard negatives (no finding): C01, C05. No FP, no FN, no code/severity mismatch.

## Notes

- Both runs end at **REWORK** because they contain planted ERRORs; this is expected.
- B warnings were left unreviewed (3); C has no warnings.
- No `IMAGE_SPEC_MISMATCH` was reported in either run.

## About the B02 view in the screenshot

The two colored outlines on `B02.jpg` are the two overlapping **polygon** annotations
(red = `road`, cyan = `sidewalk`). The flagged ERROR is the strip where these two
different classes overlap at the same z-order (40,400 px²). They are segmentation
region outlines, not detection bounding boxes.
