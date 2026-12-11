# Drive Smoke Test Dataset — T022 Auto-QC

A medium smoke dataset for the T022 Auto-QC web app. It is built from real driving
photos reused from an old `vin_AI` project, resized to the required `1280×720`.
The dataset itself carries **no profile**; the app runs the rules from the active
configured profile (Profile A: bbox / polygon / polyline) automatically.

## 1. What is inside

```
private/mentor_test/05_drive_smoke/
├── images/                     S01.jpg … S25.jpg  (1280×720)
├── annotations.xml             CVAT XML, 25 frames, 27 shapes
└── MANIFEST_BAO_CAO.csv       Ground truth (expected finding per case)
```

- 25 frames total: **17 positive cases** (a planted defect the engine should flag)
  and **8 hard-negative cases** (clean annotations that should NOT be flagged).
- Preset id in the web app: **`drive_smoke`** — label *"Profile A · Drive Smoke (25 cases)"*.

## 2. How to run it yourself

1. Start the app (project root `E:\tailieu\vin_AI\T022`):

   ```powershell
   .\.venv\Scripts\python.exe scripts\run_demo.py
   ```

   The app opens at `http://127.0.0.1:8000`. If the new preset is not listed yet,
   stop the server (Ctrl+C) and start it again — presets are registered when the
   server boots.

2. In the QC page, select the preset **"Profile A · Drive Smoke (25 cases)"**.
3. Run the QC batch. The app returns a gate decision (`RELEASE` / `HOLD` / `REWORK`)
   plus the list of findings per frame.
4. You can review warnings in the UI; your rulings are saved to
   `reports/reviewed_warnings.json` and `reports/rulings.json`.

## 3. What to send back so the result can be scored

After the run, export the findings and send them back:

- Download **`errors.csv`** from the session export (endpoint:
  `GET /api/export/{session_id}/errors.csv`).
- Download **`errors.json`** (`GET /api/export/{session_id}/errors.json`).
- If you reviewed/accepted warnings, also attach:
  `reports/reviewed_warnings.json` and `reports/rulings.json`.

I will compare each exported finding against `MANIFEST_BAO_CAO.csv` and score:

- **TP** — manifest expects a defect, the app reports the same code on the same frame.
- **FP** — app flags a clean hard-negative frame (false positive).
- **FN** — app misses a planted defect (false negative).
- A mismatch in error code or severity is reported separately.

## 4. Ground-truth manifest columns

`MANIFEST_BAO_CAO.csv` columns:

| Column | Meaning |
| --- | --- |
| `anh` | Frame image file name |
| `doi_tuong` | Label and geometry of the annotated object |
| `loai_ca` | `Ca dương` = positive case; `Ca âm khó` = hard negative |
| `ma_loi_ky_vong` | Expected error code, or `KHONG_BAO_LOI` (clean) |
| `muc_do` | `ERROR` / `WARNING` / `PASS` |
| `mo_ta_tieng_viet` | Short description of the planted defect |

## 5. Case inventory

| Frame | Label | Expected code | Severity | Type |
| --- | --- | --- | --- | --- |
| S01 | car | KHONG_BAO_LOI | PASS | Hard negative |
| S02 | truck | KHONG_BAO_LOI | PASS | Hard negative |
| S03 | car | BBOX_OUT_OF_BOUNDS | ERROR | Positive |
| S04 | pedestrian | BBOX_OUT_OF_BOUNDS | ERROR | Positive |
| S05 | car | BBOX_INVALID_COORDS | ERROR | Positive |
| S06 | truck | BBOX_INVALID_COORDS | ERROR | Positive |
| S07 | car | BBOX_DUPLICATE_SAME_CLASS | ERROR | Positive |
| S08 | van | INVALID_CLASS_NAME | ERROR | Positive |
| S09 | pedestrian | BBOX_TOO_SMALL | ERROR | Positive |
| S10 | car | BBOX_TOO_SMALL | WARNING | Positive |
| S11 | truck | MISSING_REQUIRED_ATTRIBUTE | ERROR | Positive |
| S12 | bus | TRUNCATED_BOUNDARY_MISMATCH | WARNING | Positive |
| S13 | area/alternative | POLYGON_SELF_INTERSECTION | ERROR | Positive |
| S14 | area/direct | POLYGON_REPEATED_VERTICES | WARNING | Positive |
| S15 | car | INVALID_SHAPE_FOR_CLASS | ERROR | Positive |
| S16 | lane/single white | POLYLINE_INVALID | WARNING | Positive |
| S17 | train | KHONG_BAO_LOI | PASS | Hard negative |
| S18 | traffic light | KHONG_BAO_LOI | PASS | Hard negative |
| S19 | car | BBOX_DUPLICATE_SAME_CLASS | WARNING | Positive |
| S20 | area/direct | KHONG_BAO_LOI | PASS | Hard negative |
| S21 | lane/double yellow | KHONG_BAO_LOI | PASS | Hard negative |
| S22 | motorcycle | KHONG_BAO_LOI | PASS | Hard negative |
| S23 | bicycle | BBOX_OUT_OF_BOUNDS | WARNING | Positive |
| S24 | area/alternative | POLYGON_TOO_FEW_VERTICES | ERROR | Positive |
| S25 | traffic sign | KHONG_BAO_LOI | PASS | Hard negative |

> Note: S11 is missing both required attributes (`occluded` and `truncated`), so the
> engine emits two `MISSING_REQUIRED_ATTRIBUTE` rows for that one frame; the manifest
> lists the expected code once.

## 6. Verified baseline (engine run, before your test)

The dataset was run through the QC engine once to confirm every planted defect fires
and every hard-negative frame stays clean:

- Gate: **REWORK**
- Frames: 25 · Annotations: 27
- Errors: 12 · Warnings: 6 · Unreviewed warnings: 6
- No `IMAGE_SPEC_MISMATCH` on any frame.

This baseline is the reference; your web-app run may differ in gate decision if you
review warnings (rulings can move the gate between HOLD / RELEASE).
