# Profile B Drive Smoke — Tester Guideline

Semantic-segmentation smoke dataset for the T022 Auto-QC app. Profile:
`cvat_semantic_seg`, format `cvat_xml`. Base images are reused from an old
`vin_AI` project and resized to `1280×720`.

## Folder

```
private/mentor_test/06_profile_b_semseg/
├── images/            B01.jpg … B06.jpg
├── annotations.xml    Polygon annotations (z-order layered)
└── MANIFEST_BAO_CAO.csv
```

Preset id: **`drive_smoke_b`** — *"Profile B · Drive Smoke SemSeg"*.

## Run

1. Start the app: `.\.venv\Scripts\python.exe scripts\run_demo.py`
2. Select preset **"Profile B · Drive Smoke SemSeg"** and run the batch.
3. Export `errors.csv` and `errors.json`; send them back for scoring.

## Cases

| Frame | Label | Expected code | Severity | Type |
| --- | --- | --- | --- | --- |
| B01 | road + car | KHONG_BAO_LOI | PASS | Hard negative |
| B02 | road / sidewalk | SEMSEG_CLASS_OVERLAP | ERROR | Positive |
| B03 | building | COLOR_MAP_MISMATCH | WARNING | Positive |
| B04 | road | SEMSEG_UNLABELED_GAPS | WARNING | Positive |
| B05 | car / car | INSTANCE_OVERLAP_OR_DUPLICATE | WARNING | Positive |
| B06 | road + building | KHONG_BAO_LOI | PASS | Hard negative |

## Verified baseline (engine run)

- Gate: **REWORK** · Frames: 6 · Annotations: 13
- Errors: 1 · Warnings: 3
- No finding on B01 or B06.
