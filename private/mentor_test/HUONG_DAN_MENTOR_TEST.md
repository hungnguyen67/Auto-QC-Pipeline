# Bộ Dữ liệu & Kịch bản Kiểm thử Độc lập cho Mentor (`private/mentor_test`)

Thư mục này chứa **3 bộ dữ liệu ảnh thật `1280 × 720`** (tách biệt hoàn toàn khỏi `demo_sample` và `Lec d10`) kèm file đối chiếu `MANIFEST_BAO_CAO.csv` và kết quả chuẩn `expected_out/` để Mentor kiểm tra độc lập cả **3 Profile (A, B, C)** trên giao diện **ORCA Web IDE** (`http://127.0.0.1:8000`) hoặc dòng lệnh **CLI**.

---

## Tổng quan 3 Bộ Kiểm thử

| Bộ test | Thư mục | Profile | Định dạng | Số ảnh thật | Kết quả chuẩn (`Gate`) |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Gói 1** | `01_profile_a_cvat_urban/` | `cvat_bbox_polygon_polyline` | `cvat_xml` | 3 (`A01`–`A03`) | `REWORK` (`6 ERROR`, `2 WARNING`) |
| **Gói 2** | `02_profile_b_semseg/` | `cvat_semantic_seg` | `cvat_xml` | 3 (`A04`–`A06`) | `REWORK` (`1 ERROR`, `3 WARNING`) |
| **Gói 3** | `03_profile_c_bdd100k/` | `bdd100k` | `bdd100k` | 3 (`A07`–`A09`) + `ins_seg/` | `REWORK` (`4 ERROR`, `0 WARNING`) |

---

## Gói 1 — Profile A (`01_profile_a_cvat_urban`)

- **File nhãn:** `private/mentor_test/01_profile_a_cvat_urban/annotations.xml`
- **Thư mục ảnh:** `D:\VINUNI\Level 2\Demo Day\T022\private\mentor_test\01_profile_a_cvat_urban\images`
- **Bảng đối chiếu:** `private/mentor_test/01_profile_a_cvat_urban/MANIFEST_BAO_CAO.csv`

### Các kịch bản kiểm tra (Ca dương & Ca âm khó)
1. **Ảnh 1 (`A01` — Ca âm khó):**
   - `traffic light` kích thước nhỏ `6 × 10 px` → **Hợp lệ (không báo lỗi)** nhờ ngưỡng riêng theo class.
   - Hai xe `car` chồng lấn có `occluded="1"` và khác `z_order` → **Hạ xuống `WARNING`** thay vì chặn `ERROR`.
   - Đầy đủ `pedestrian`, `rider`, `motorcycle`, polygon `area/direct` hình chữ L lõm, polyline `lane/single white` → **Hợp lệ**.
2. **Ảnh 2 (`A02` — Lỗi BBox & Thuộc tính):**
   - `car` tràn mép phải (`xbr=1315 > 1280`) → `BBOX_OUT_OF_BOUNDS` (`ERROR`).
   - `car` copy-paste trùng lặp (`IoU > 0.90`, không `occluded`) → `BBOX_DUPLICATE_SAME_CLASS` (`ERROR`).
   - `pedestrian` nhiễu click chuột `2.0 × 1.5 px` → `BBOX_TOO_SMALL` (`ERROR`).
   - `bus` chạm mép trái (`xtl=0`) nhưng `truncated="false"` → `TRUNCATED_BOUNDARY_MISMATCH` (`WARNING`).
3. **Ảnh 3 (`A03` — Lỗi Polygon, Shape & Thuộc tính):**
   - `area/alternative` hình nơ (bowtie) → `POLYGON_SELF_INTERSECTION` (`ERROR`, vẽ dấu `+` đỏ tại `(420, 510)` + viền xanh lá `Xem trước bản sửa` 2 tam giác).
   - `car` vẽ bằng `<polygon>` → `INVALID_SHAPE_FOR_CLASS` (`ERROR`).
   - `truck` thiếu thuộc tính `occluded` → `MISSING_REQUIRED_ATTRIBUTE` (`ERROR`).

---

## Gói 2 — Profile B (`02_profile_b_semseg`)

- **File nhãn:** `private/mentor_test/02_profile_b_semseg/annotations.xml`
- **Thư mục ảnh:** `D:\VINUNI\Level 2\Demo Day\T022\private\mentor_test\02_profile_b_semseg\images`
- **Bảng đối chiếu:** `private/mentor_test/02_profile_b_semseg/MANIFEST_BAO_CAO.csv`

### Các kịch bản kiểm tra
1. **Ảnh 1 (`A04` — Ca âm khó `z_order` + `<mask>` crop RLE):**
   - `<mask>` RLE của `car` ở `z_order="1"` (tọa độ crop `left=520, top=380`) nằm đè lên `road` ở `z_order="0"` → **Không báo giả `SEMSEG_CLASS_OVERLAP`** vì `respect_z_order=true`.
2. **Ảnh 2 (`A05` — Chồng lấn class, sai Color Map & hở pixel):**
   - `road` và `sidewalk` cùng `z_order="0"` chồng lấn `> 25 px²` → `SEMSEG_CLASS_OVERLAP` (`ERROR`).
   - `building` khai báo màu `#999999` trong `<meta>` (chuẩn là `#464646`) → `COLOR_MAP_MISMATCH` (`WARNING`).
   - Vùng chưa gán nhãn `> 5%` diện tích ảnh → `SEMSEG_UNLABELED_GAPS` (`WARNING`).
3. **Ảnh 3 (`A06` — Trùng lặp cùng class):**
   - Hai polygon `car` chồng lấn nhau tại cùng `z_order="1"` → `INSTANCE_OVERLAP_OR_DUPLICATE` (`WARNING`).

---

## Gói 3 — Profile C (`03_profile_c_bdd100k`)

- **File nhãn:** `private/mentor_test/03_profile_c_bdd100k/annotations.json`
- **Thư mục ảnh:** `D:\VINUNI\Level 2\Demo Day\T022\private\mentor_test\03_profile_c_bdd100k\images`
- **Thư mục `10K ins_seg` PNG:** `D:\VINUNI\Level 2\Demo Day\T022\private\mentor_test\03_profile_c_bdd100k\ins_seg`
- **Bảng đối chiếu:** `private/mentor_test/03_profile_c_bdd100k/MANIFEST_BAO_CAO.csv`

### Các kịch bản kiểm tra
1. **Ảnh 1 (`A07` — Ca âm khó BDD100K):**
   - `weather="undefined"`, `trafficLightColor="green"`, đường cong Bezier `'C'` (`drivable area`), và mask `ins_seg` của `car` khớp hoàn toàn với `box2d` → **Hợp lệ (0 lỗi)**.
2. **Ảnh 2 (`A08` — Lỗi thuộc tính & Mask lệch Box):**
   - `weather="stormy"` → `INVALID_ATTRIBUTE_VALUE` (`ERROR`).
   - `traffic light` thiếu `trafficLightColor` → `MISSING_REQUIRED_ATTRIBUTE` (`ERROR`).
   - `car` có mask `ins_seg` lệch `30 px` so với `box2d` → `MASK_BBOX_MISALIGNED` (`ERROR`, vẽ cả `bbox` đỏ và `mask_bbox` cyan).
3. **Ảnh 3 (`A09` — Tiêu chí kép vật nhỏ vs vật lớn `FR-06`):**
   - `person` nhỏ `20 × 20 px` (`<= 1024 px²`) lệch `1 px` → **Hợp lệ (bỏ qua nhiễu raster)**.
   - `truck` lớn `200 × 200 px` tuy `IoU` cao (`~0.92`) nhưng lệch cạnh phải `16 px` (`> 12 px`) → `MASK_BBOX_MISALIGNED` (`ERROR`).

---

## Cách chạy kiểm tra nhanh

### Cách 1: Khởi chạy 1 lệnh & Chọn Preset 1 chạm trên ORCA Web IDE (Khuyến nghị)
1. Tại thư mục gốc dự án, chạy **1 lệnh duy nhất**:
   ```powershell
   python scripts/run_demo.py
   ```
   Lệnh này tự khởi động **ORCA Web IDE** tại `http://127.0.0.1:8000` và tự mở trình duyệt (có thể dùng `--port <cổng>` hoặc `--no-browser` nếu cần).
2. Trên giao diện **ORCA Web IDE**, tại mục **Demo Preset**, chọn trực tiếp 1 trong 3 gói kiểm thử của Mentor (không cần gõ hay dán đường dẫn):
   - **`Profile A · Mentor Test (Urban)`** (Gói 1 — `cvat_bbox_polygon_polyline`)
   - **`Profile B · Mentor Test (SemSeg)`** (Gói 2 — `cvat_semantic_seg`)
   - **`Profile C · Mentor Test (BDD100K + ins_seg)`** (Gói 3 — `bdd100k`)
3. Bấm **Load & Run Preset** và đối chiếu kết quả Gate, Overlay, và danh sách lỗi với file `MANIFEST_BAO_CAO.csv` tương ứng của từng gói.
   *(Tùy chọn thủ công: vẫn có thể chọn **QC Profile** & **Dataset Format**, tải lên `annotations.xml`/`annotations.json`, dán **Images Directory** / **Ins Seg Dir** rồi bấm **Run QC** (`Ctrl + Enter`).)*

### Cách 2: Qua dòng lệnh CLI
```powershell
$env:PYTHONPATH = "src"

# Gói 1 (Profile A)
python -m qc_engine.cli --input private/mentor_test/01_profile_a_cvat_urban/annotations.xml --images private/mentor_test/01_profile_a_cvat_urban/images --format cvat_xml --profile cvat_bbox_polygon_polyline --config configs/qc_config.yaml --out reports/mentor_p1

# Gói 2 (Profile B)
python -m qc_engine.cli --input private/mentor_test/02_profile_b_semseg/annotations.xml --images private/mentor_test/02_profile_b_semseg/images --format cvat_xml --profile cvat_semantic_seg --config configs/qc_config.yaml --out reports/mentor_p2

# Gói 3 (Profile C)
python -m qc_engine.cli --input private/mentor_test/03_profile_c_bdd100k/annotations.json --images private/mentor_test/03_profile_c_bdd100k/images --ins-seg-dir private/mentor_test/03_profile_c_bdd100k/ins_seg --format bdd100k --profile bdd100k --config configs/qc_config.yaml --out reports/mentor_p3
```
