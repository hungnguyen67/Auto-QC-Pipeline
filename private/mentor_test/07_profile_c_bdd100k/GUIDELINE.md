# Profile C Drive Smoke — Tester Guideline

BDD100K smoke dataset with 10K instance-segmentation masks for the T022 Auto-QC
app. Profile: `bdd100k`, format `bdd100k`. Base images are reused from an old
`vin_AI` project and resized to `1280×720`.

## Folder

```
private/mentor_test/07_profile_c_bdd100k/
├── images/            C01.jpg … C07.jpg
├── ins_seg/           C01.png … masks (RGBA: R=category, A=instance id)
├── annotations.json   BDD100K labels + frame attributes
└── MANIFEST_BAO_CAO.csv
```

Preset id: **`drive_smoke_c`** — *"Profile C · Drive Smoke BDD100K"*.

## Run

1. Start the app: `.\.venv\Scripts\python.exe scripts\run_demo.py`
2. Select preset **"Profile C · Drive Smoke BDD100K"** and run the batch.
3. Export `errors.csv` and `errors.json`; send them back for scoring.

## Cases

| Frame | Label | Expected code | Severity | Type |
| --- | --- | --- | --- | --- |
| C01 | car / traffic light / drivable area | KHONG_BAO_LOI | PASS | Hard negative |
| C02 | FRAME (weather) | INVALID_ATTRIBUTE_VALUE | ERROR | Positive |
| C03 | traffic light | MISSING_REQUIRED_ATTRIBUTE | ERROR | Positive |
| C04 | car | MASK_BBOX_MISALIGNED | ERROR | Positive |
| C05 | person (small) | KHONG_BAO_LOI | PASS | Hard negative |
| C06 | truck | MASK_BBOX_MISALIGNED | ERROR | Positive |
| C07 | drivable area | MISSING_REQUIRED_ATTRIBUTE | ERROR | Positive |

## Verified baseline (engine run)

- Gate: **REWORK** · Frames: 7 · Annotations: 13
- Errors: 5 · Warnings: 0
- No finding on C01 or C05.
