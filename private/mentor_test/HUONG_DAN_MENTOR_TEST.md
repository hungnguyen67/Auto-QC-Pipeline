# TÀI LIỆU ĐẶC TẢ KIỂM THỬ ĐỘC LẬP (VERIFICATION & UAT TEST SPECIFICATION)
## Hệ thống T022 Auto-QC — Kiểm định Chất lượng Nhãn 2D (BBox & Segmentation)

---

## 1. Thông tin Kiểm soát Tài liệu (Document Control)

| Hạng mục | Chi tiết |
| :--- | :--- |
| **Mã tài liệu (Document ID)** | `T022-UAT-001` |
| **Phiên bản** | `2.0` (Chuẩn hóa theo giao diện Auto-QC Web App & CLI hiện hành) |
| **Hệ thống được kiểm thử (SUT)** | **T022 Auto-QC** (`src/qc_engine`, Web App `app/orca_server.py` + `app/web/`, CLI `qc_engine.cli`) |
| **Cấu hình chuẩn (Config Baseline)** | `configs/qc_config.yaml` (3 Profile: `cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k`) |
| **Kho dữ liệu kiểm thử (Test Data)** | `private/mentor_test/` (9 ảnh thực tế `1280 × 720`, tách biệt khỏi `tests/fixtures/demo_sample`) |
| **Đối tượng thực hiện** | Mentor / Reviewer độc lập |
| **Mục đích** | Xác minh độ chính xác phát hiện lỗi (**Positive**), khả năng chống báo giả (**Hard Negative**), tính bất biến dữ liệu gốc (**Read-Only**) và vận hành E2E trên Web App & CLI |

---

## 2. Mục tiêu, Phạm vi & Ma trận Truy vết (Scope & Traceability Matrix)

### 2.1 Phạm vi kiểm thử (In-Scope / Out-of-Scope)
- **Trong phạm vi (In-Scope):**
  - Xác minh các quy tắc kiểm tra tự động dạng **Rule-Based** cho hình học, cấu trúc, taxonomy, thuộc tính bắt buộc, độ khớp Mask–BBox và Semantic Segmentation (`FR-00` → `FR-07`).
  - Xác minh báo cáo lỗi (`errors.csv`, `errors.json`), quyết định cổng (`REWORK` / `HOLD` / `RELEASE`), mã thoát CLI (`FR-08`, `FR-09`) và luồng thao tác trên **Auto-QC Web App** (`FR-10`).
  - Xác minh các yêu cầu phi chức năng cốt lõi: **Read-Only** (không sửa dữ liệu gốc), **Determinism** (tái lập kết quả).
- **Ngoài phạm vi (Out-of-Scope):**
  - Kiểm thử lỗi ngữ nghĩa cần phán đoán của con người (ví dụ: nhận nhầm `truck` thành `bus`, bỏ sót đối tượng chưa vẽ nhãn).

### 2.2 Ma trận Truy vết Yêu cầu — Bộ Kiểm thử (RTM)

| Mã Yêu cầu | Nội dung quy tắc / Chức năng | Test Suite | Mã Test Case (`TC ID`) |
| :--- | :--- | :---: | :--- |
| **FR-00** | Taxonomy, loại Shape hợp lệ, Color Map Semantic Seg | `TS-01`, `TS-02` | `TC-A08`, `TC-B03` |
| **FR-01** | BBox vượt biên khung ảnh (`BBOX_OUT_OF_BOUNDS`) | `TS-01` | `TC-A03` |
| **FR-02** | BBox quá nhỏ & ngưỡng riêng theo class (`BBOX_TOO_SMALL`) | `TS-01` | `TC-A01`, `TC-A05` |
| **FR-03** | BBox trùng cùng class & hạ cấp theo `occluded`/`z_order` | `TS-01` | `TC-A02`, `TC-A04` |
| **FR-04** | Thuộc tính bắt buộc & kiểm tra chéo `truncated` chạm biên | `TS-01`, `TS-03` | `TC-A06`, `TC-A09`, `TC-C01`, `TC-C02`, `TC-C03` |
| **FR-05** | Polygon tự cắt (bowtie), repair preview, Bezier `'C'`, Polyline | `TS-01`, `TS-03` | `TC-A01`, `TC-A07`, `TC-C01` |
| **FR-06** | Mask–BBox alignment (tiêu chí kép IoU + lệch cạnh, vật nhỏ vs lớn) | `TS-03` | `TC-C01`, `TC-C04`, `TC-C05`, `TC-C06` |
| **FR-07** | Semantic Seg: `z_order`, chồng lấn class, hở pixel, trùng instance | `TS-02` | `TC-B01`, `TC-B02`, `TC-B04`, `TC-B05` |
| **FR-08..10** | Báo cáo CSV/JSON, Gate, Exit Code CLI, Web App & Sign-off | `TS-04` | `TC-X02`, `TC-X03`, `TC-X04` |
| **NFR** | Bất biến dữ liệu gốc (Read-Only) & Tính tái lập (Determinism) | `TS-04` | `TC-X01`, `TC-X04` |

---

## 3. Môi trường, Điều kiện Tiên quyết & Kho Dữ liệu Kiểm thử

### 3.1 Môi trường & Điều kiện tiên quyết (Preconditions)
1. **Hệ điều hành:** Windows (PowerShell) hoặc Linux/macOS (Bash).
2. **Python:** `>= 3.10`, đã cài đủ thư viện từ `requirements.txt` (không yêu cầu GPU).
3. **Thư mục làm việc:** Mọi đường dẫn trong tài liệu này là **đường dẫn tương đối tính từ thư mục gốc repository** (`T022/`).
4. **Cấu hình mặc định:** Không thay đổi ngưỡng trong `configs/qc_config.yaml` trong suốt quá trình chạy bộ kiểm thử chuẩn.

### 3.2 Kho Dữ liệu Kiểm thử (Test Data Inventory)

| Suite | Thư mục gốc | Profile / Format | Dữ liệu đầu vào | Bảng đối chiếu (Ground Truth) | Gate & Tổng lỗi kỳ vọng |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **`TS-01`** | `private/mentor_test/01_profile_a_cvat_urban/` | `cvat_bbox_polygon_polyline` / `cvat_xml` | `annotations.xml` + `images/` (`A01`–`A03`) | `MANIFEST_BAO_CAO.csv` (9 dòng) | **`REWORK`** (`6 ERROR`, `2 WARNING`) |
| **`TS-02`** | `private/mentor_test/02_profile_b_semseg/` | `cvat_semantic_seg` / `cvat_xml` | `annotations.xml` + `images/` (`A04`–`A06`) | `MANIFEST_BAO_CAO.csv` (5 dòng) | **`REWORK`** (`1 ERROR`, `3 WARNING`) |
| **`TS-03`** | `private/mentor_test/03_profile_c_bdd100k/` | `bdd100k` / `bdd100k` | `annotations.json` + `images/` + `ins_seg/` (`A07`–`A09`) | `MANIFEST_BAO_CAO.csv` (6 dòng) | **`REWORK`** (`4 ERROR`, `0 WARNING`) |

---

## 4. Quy trình Thực thi Kiểm thử (Test Execution Procedures)

Mentor có thể thực thi kiểm thử bằng **Auto-QC Web App** (khuyến nghị để kiểm tra trực quan cả Overlay & luồng Sign-off) hoặc **CLI** (để kiểm tra tự động mã thoát & file báo cáo).

### 4.1 Quy trình A — Kiểm thử trên Auto-QC Web App (Khuyến nghị)
1. Tại thư mục gốc repo, khởi chạy server cục bộ bằng 1 lệnh:
   ```bash
   python scripts/run_demo.py
   ```
   *(Tùy chọn: thêm `--port <cổng>` hoặc `--no-browser`. Địa chỉ mặc định: `http://127.0.0.1:8000`.)*
2. Tại trang **Dataset Overview → Datasets**, chọn trực tiếp thẻ Preset tương ứng (hoặc bấm nút **Settings** ở góc trên → mục **Preset** → chọn gói → bấm **Load Preset**):
   - **`Profile A · Mentor Test (Urban)`** → chạy `TS-01`.
   - **`Profile B · Mentor Test (SemSeg)`** → chạy `TS-02`.
   - **`Profile C · Mentor Test (BDD100K + ins_seg)`** → chạy `TS-03`.
3. Quan sát khu vực **Analysis & Decision**:
   - Xác minh quyết định Gate (`REWORK`), số lượng `ERROR` / `WARNING` và biểu đồ phân bố (**By Rule**, **By Class**).
   - Bấm vào từng dòng trong danh sách lỗi để kiểm tra **Inspector** (overlay khung đỏ/xanh lá/cyan, dấu `+` đỏ tại điểm tự cắt, zoom & nút **Fit**). Double-click ảnh hoặc nút **Fit** để xem ở `100%` kích thước gốc; click một lần **Fit** để vừa ảnh vào khung.
   - Thử chức năng **Warning Sign-off** (**Acknowledge** / **Undo**), nút **Copy** nội dung Issue và **Export CSV** / **Export JSON**.

### 4.2 Quy trình B — Kiểm thử qua Dòng lệnh (CLI Headless)

**Linux / macOS (Bash):**
```bash
export PYTHONPATH=src

# TS-01: Profile A (CVAT Urban)
python -m qc_engine.cli \
  --input private/mentor_test/01_profile_a_cvat_urban/annotations.xml \
  --images private/mentor_test/01_profile_a_cvat_urban/images \
  --format cvat_xml --profile cvat_bbox_polygon_polyline \
  --config configs/qc_config.yaml --out reports/mentor_p1
echo "Exit code TS-01: $?"

# TS-02: Profile B (Semantic Segmentation)
python -m qc_engine.cli \
  --input private/mentor_test/02_profile_b_semseg/annotations.xml \
  --images private/mentor_test/02_profile_b_semseg/images \
  --format cvat_xml --profile cvat_semantic_seg \
  --config configs/qc_config.yaml --out reports/mentor_p2
echo "Exit code TS-02: $?"

# TS-03: Profile C (BDD100K + 10K ins_seg)
python -m qc_engine.cli \
  --input private/mentor_test/03_profile_c_bdd100k/annotations.json \
  --images private/mentor_test/03_profile_c_bdd100k/images \
  --ins-seg-dir private/mentor_test/03_profile_c_bdd100k/ins_seg \
  --format bdd100k --profile bdd100k \
  --config configs/qc_config.yaml --out reports/mentor_p3
echo "Exit code TS-03: $?"
```

**Windows (PowerShell):**
```powershell
$env:PYTHONPATH = "src"

# TS-01: Profile A
python -m qc_engine.cli --input private/mentor_test/01_profile_a_cvat_urban/annotations.xml --images private/mentor_test/01_profile_a_cvat_urban/images --format cvat_xml --profile cvat_bbox_polygon_polyline --config configs/qc_config.yaml --out reports/mentor_p1
Write-Host "Exit code TS-01: $LASTEXITCODE"

# TS-02: Profile B
python -m qc_engine.cli --input private/mentor_test/02_profile_b_semseg/annotations.xml --images private/mentor_test/02_profile_b_semseg/images --format cvat_xml --profile cvat_semantic_seg --config configs/qc_config.yaml --out reports/mentor_p2
Write-Host "Exit code TS-02: $LASTEXITCODE"

# TS-03: Profile C
python -m qc_engine.cli --input private/mentor_test/03_profile_c_bdd100k/annotations.json --images private/mentor_test/03_profile_c_bdd100k/images --ins-seg-dir private/mentor_test/03_profile_c_bdd100k/ins_seg --format bdd100k --profile bdd100k --config configs/qc_config.yaml --out reports/mentor_p3
Write-Host "Exit code TS-03: $LASTEXITCODE"
```

**Bảng mã thoát chuẩn (CLI Exit Codes):**

| Mã thoát | Trạng thái Gate | Ý nghĩa |
| :---: | :---: | :--- |
| `0` | `RELEASE` | `0 ERROR` và tỷ lệ frame có `WARNING` chưa duyệt `< warn_ratio_hold` (`10%`) |
| `10` | `HOLD` | `0 ERROR` nhưng tỷ lệ frame có `WARNING` chưa duyệt `≥ 10%` |
| `20` | `REWORK` | Tồn tại ít nhất `1 ERROR` (kỳ vọng cho cả `TS-01`, `TS-02`, `TS-03`) |
| `1` | `RUNTIME_ERROR` | Sai tham số dòng lệnh hoặc không đọc được file đầu vào |

---

## 5. Đặc tả Chi tiết Các Test Case (Test Case Specifications)

### 5.1 Suite `TS-01` — Profile A (`cvat_bbox_polygon_polyline` / `cvat_xml`)
- **Dữ liệu:** `private/mentor_test/01_profile_a_cvat_urban/annotations.xml` + `images/` (`A01`–`A03`)
- **Tổng kết kỳ vọng:** Gate = **`REWORK`** (`6 ERROR`, `2 WARNING`, CLI exit code = `20`)

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`, kiểm tra trực quan) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-A01`** | Hard Negative | FR-02, FR-05 | `A01_bc5fadac-fa6dd225.jpg`: `traffic light` (`920,110,926,120` → `6×10 px`); `pedestrian`, `rider`, `motorcycle`; polygon `area/direct` chữ L lõm; polyline `lane/single white` | **KHÔNG BÁO LỖI (`PASS`)** — `traffic light` đạt ngưỡng riêng theo class (`min 4×6 px`), polygon lõm và polyline hở hợp lệ |
| **`TC-A02`** | Hard Negative | FR-03 | `A01_bc5fadac-fa6dd225.jpg`: 2 `car` chồng lấn (`520,360,700,490` `z=0`, `occluded=0` & `524,364,703,492` `z=1`, `occluded=1`) | `BBOX_DUPLICATE_SAME_CLASS` — mức **`WARNING`** (hạ cấp từ `ERROR` vì `occluded=1` / khác `z_order`) |
| **`TC-A03`** | Positive | FR-01 | `A02_b3c26aff-63a0d7d6.jpg`: `car` (`1080,380,1315,530`, tràn mép phải `35 px > 1.0 px`) | `BBOX_OUT_OF_BOUNDS` — mức **`ERROR`**; khung lỗi đỏ vượt mép phải ảnh `W=1280` |
| **`TC-A04`** | Positive | FR-03 | `A02_b3c26aff-63a0d7d6.jpg`: 2 `car` copy-paste (`420,370,610,500` & `422,371,609,499`, cùng `occluded=0`) | `BBOX_DUPLICATE_SAME_CLASS` — mức **`ERROR`** (`IoU > 0.90`, có `related_annotation_id`) |
| **`TC-A05`** | Positive | FR-02 | `A02_b3c26aff-63a0d7d6.jpg`: `pedestrian` (`760,390,762,391.5` → `2.0×1.5 px`) | `BBOX_TOO_SMALL` — mức **`ERROR`** (nhiễu click chuột `<= hard_noise_px = 2.0 px`) |
| **`TC-A06`** | Positive | FR-04 | `A02_b3c26aff-63a0d7d6.jpg`: `bus` (`0,280,240,540`, chạm mép trái `xtl=0`, `truncated=false`) | `TRUNCATED_BOUNDARY_MISMATCH` — mức **`WARNING`** (`cvat_issue_type="ATTRIBUTE_CHECK"`) |
| **`TC-A07`** | Positive | FR-05 | `A03_b1c66a42-6f7d68ca.jpg`: `area/alternative` hình nơ bowtie (`280,410;560,610;560,410;280,610`) | `POLYGON_SELF_INTERSECTION` — mức **`ERROR`**; Inspector vẽ dấu `+` đỏ tại `(420, 510)` và viền xanh lá bản sửa xem trước (2 tam giác) |
| **`TC-A08`** | Positive | FR-00 | `A03_b1c66a42-6f7d68ca.jpg`: `car` vẽ bằng `<polygon>` (`700,380;840,380;840,490;700,490`) | `INVALID_SHAPE_FOR_CLASS` — mức **`ERROR`** (`car` chỉ cho phép shape `bbox`) |
| **`TC-A09`** | Positive | FR-04 | `A03_b1c66a42-6f7d68ca.jpg`: `truck` (`880,310,1120,510`) thiếu thuộc tính `occluded` | `MISSING_REQUIRED_ATTRIBUTE` — mức **`ERROR`** (báo rõ thiếu thuộc tính `occluded`) |

---

### 5.2 Suite `TS-02` — Profile B (`cvat_semantic_seg` / `cvat_xml`)
- **Dữ liệu:** `private/mentor_test/02_profile_b_semseg/annotations.xml` + `images/` (`A04`–`A06`)
- **Tổng kết kỳ vọng:** Gate = **`REWORK`** (`1 ERROR`, `3 WARNING`, CLI exit code = `20`)

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`, kiểm tra trực quan) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-B01`** | Hard Negative | FR-07 | `A04_b7a8e795-0ff55db2.jpg`: `road` toàn khung (`z_order=0`) + `<mask>` RLE crop `car` (`left=520, top=380, 120×60`, `z_order=1`) | **KHÔNG BÁO LỖI (`PASS`)** — dịch offset `(+520, +380)` chính xác và không báo giả `SEMSEG_CLASS_OVERLAP` nhờ `respect_z_order=true` |
| **`TC-B02`** | Positive | FR-07 | `A05_b2576c8c-2de20b8a.jpg`: `road` (`0..700, 320..720`) và `sidewalk` (`600..1100, 320..720`) cùng `z_order=0` | `SEMSEG_CLASS_OVERLAP` — mức **`ERROR`** (diện tích chồng lấn `100×400 = 40.000 px² > 25 px²`) |
| **`TC-B03`** | Positive | FR-00 | `A05_b2576c8c-2de20b8a.jpg`: `<meta>` khai báo `building` màu `#999999` (màu chuẩn là `#464646`) | `COLOR_MAP_MISMATCH` — mức **`WARNING`** |
| **`TC-B04`** | Positive | FR-07 | `A05_b2576c8c-2de20b8a.jpg`: Các vùng gán nhãn chưa phủ hết khung `1280×720` (vùng trống `> 5%`) | `SEMSEG_UNLABELED_GAPS` — mức **`WARNING`** (`annotation_id="FRAME"`) |
| **`TC-B05`** | Positive | FR-07 | `A06_b8c66e31-37045eec.jpg`: 2 polygon cùng class `car` chồng nhau (`400..600` & `410..595`, cùng `z_order=1`) | `INSTANCE_OVERLAP_OR_DUPLICATE` — mức **`WARNING`** |

---

### 5.3 Suite `TS-03` — Profile C (`bdd100k` + `10K ins_seg`)
- **Dữ liệu:** `private/mentor_test/03_profile_c_bdd100k/annotations.json` + `images/` + `ins_seg/` (`A07`–`A09`)
- **Tổng kết kỳ vọng:** Gate = **`REWORK`** (`4 ERROR`, `0 WARNING`, CLI exit code = `20`)

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`, kiểm tra trực quan) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-C01`** | Hard Negative | FR-04, FR-05, FR-06 | `A07_b41ace08-c8468690.jpg`: `weather="undefined"`, `trafficLightColor="green"`, `drivable area` có đường cong Bezier `types="LCCCLL"`, mask `car` trong `ins_seg` khớp hoàn toàn `box2d` | **KHÔNG BÁO LỖI (`PASS`)** — xử lý an toàn `undefined`, rời rạc hóa Bezier `'C'` và đối chiếu mask khớp box |
| **`TC-C02`** | Positive | FR-04 | `A08_c0deebc1-16cfa791.jpg`: Thuộc tính frame `weather="stormy"` (không thuộc enum BDD100K) | `INVALID_ATTRIBUTE_VALUE` — mức **`ERROR`** (`annotation_id="FRAME"`) |
| **`TC-C03`** | Positive | FR-04 | `A08_c0deebc1-16cfa791.jpg`: `traffic light` (`id=2`) thiếu thuộc tính `trafficLightColor` | `MISSING_REQUIRED_ATTRIBUTE` — mức **`ERROR`** |
| **`TC-C04`** | Positive | FR-06 | `A08_c0deebc1-16cfa791.jpg`: `car` (`id=1`, `500..680, 350..470`) có mask `ins_seg` lệch `30 px` so với `box2d` | `MASK_BBOX_MISALIGNED` — mức **`ERROR`**; Inspector vẽ đồng thời khung `bbox` (đỏ) và `mask_bbox` (cyan) |
| **`TC-C05`** | Hard Negative | FR-06 | `A09_c7e6d5d1-c8af9fe3.jpg`: `person` nhỏ (`300..320, 380..400` → `20×20 = 400 px² <= 1024 px²`), mask lệch `1 px` (`<= 3 px`) | **KHÔNG BÁO LỖI (`PASS`)** — bỏ qua nhiễu raster cho vật nhỏ theo tiêu chí kép `FR-06` |
| **`TC-C06`** | Positive | FR-06 | `A09_c7e6d5d1-c8af9fe3.jpg`: `truck` lớn (`700..900, 280..480` → `200×200 px`), `IoU ~ 0.92` nhưng lệch cạnh phải `16 px` (`> 12 px`) | `MASK_BBOX_MISALIGNED` — mức **`ERROR`** (bắt đúng độ lệch cạnh dù IoU cao) |

---

### 5.4 Suite `TS-04` — Kiểm thử Chức năng Bổ trợ & Phi chức năng (UI / CLI / NFR)

| TC ID | Hạng mục | Các bước thực hiện | Tiêu chí đạt (Pass Criteria) |
| :---: | :--- | :--- | :--- |
| **`TC-X01`** | **Read-Only Invariance** | Ghi nhận thời gian sửa đổi / mã băm SHA-256 của toàn bộ file trong `private/mentor_test/` trước và sau khi chạy cả `TS-01..TS-03` (cả Web App lẫn CLI) | `100%` file ảnh và file nhãn gốc không thay đổi nội dung |
| **`TC-X02`** | **Warning Sign-off** | Trên Web App (gói `TS-01`), chọn 1 dòng `WARNING` (VD: `TC-A02` hoặc `TC-A06`), nhập lý do và bấm **Acknowledge**, sau đó thử bấm **Undo** | Trạng thái duyệt cập nhật tức thì trên UI, ghi tách biệt vào `reports/reviewed_warnings.json`, không chạm file nhãn gốc |
| **`TC-X03`** | **Issue Copy & Export** | Chọn 1 lỗi bất kỳ → bấm **Copy**; sau đó bấm **Export CSV** và **Export JSON** | Clipboard có đủ `frame_id`, `annotation_id`, mã lỗi, mô tả; file CSV/JSON tải về mở được, số dòng khớp bảng trên UI |
| **`TC-X04`** | **Exit Code & Determinism** | Chạy CLI cho `TS-01` 2 lần liên tiếp vào 2 thư mục `reports/run1` và `reports/run2` | Cả 2 lần trả về mã thoát `20` (`REWORK`); 2 file `errors.csv` giống nhau từng byte |

---

## 6. Tiêu chí Đạt / Không đạt (Pass/Fail & Exit Criteria)

Bộ kiểm thử độc lập được xác nhận **PASS (Đạt nghiệm thu)** khi thỏa mãn đồng thời 4 điều kiện:
1. **Độ nhạy trên ca dương (Recall = 100%):** Toàn bộ `11 ERROR` và `5 WARNING` dự kiến trên `TS-01..TS-03` đều được phát hiện đúng `error_type` và `severity` khớp với `MANIFEST_BAO_CAO.csv`.
2. **Chống báo giả trên ca âm khó (FP = 0):** Toàn bộ 4 ca Hard Negative (`TC-A01`, `TC-B01`, `TC-C01`, `TC-C05`) không phát sinh lỗi giả; `TC-A02` được hạ đúng xuống `WARNING`.
3. **Bất biến dữ liệu gốc:** `TC-X01` đạt `PASS` tuyệt đối (không sửa/ghi đè dữ liệu đầu vào).
4. **Ổn định vận hành:** Không xảy ra crash/exception trong suốt quá trình chạy Web App (`scripts/run_demo.py`) và CLI.

---

## 7. Bảng Ghi nhận Kết quả & Xác nhận của Mentor (Test Execution Log & Sign-Off)

| Suite / Hạng mục | Gate kỳ vọng | Gate thực tế | Kết quả (`ERROR` / `WARNING` thực tế) | Trạng thái | Ghi chú |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`TS-01`** — Profile A (`01_profile_a_cvat_urban`) | `REWORK` (`6E / 2W`) | | | `[ ] PASS` `[ ] FAIL` | |
| **`TS-02`** — Profile B (`02_profile_b_semseg`) | `REWORK` (`1E / 3W`) | | | `[ ] PASS` `[ ] FAIL` | |
| **`TS-03`** — Profile C (`03_profile_c_bdd100k`) | `REWORK` (`4E / 0W`) | | | `[ ] PASS` `[ ] FAIL` | |
| **`TS-04`** — Read-Only, Sign-off, Export, Exit Code | `PASS` (4/4 TC) | | | `[ ] PASS` `[ ] FAIL` | |

- **Người kiểm thử (Mentor / Reviewer):** `............................................`
- **Ngày thực hiện:** `.... / .... / 2026`
- **Môi trường chạy:** `[ ] Windows` `[ ] Linux` `[ ] macOS` · `[ ] Web App` `[ ] CLI`
- **Kết luận chung:** `[ ] ĐẠT (APPROVED)` · `[ ] CẦN CHỈNH SỬA (CHANGES REQUESTED)`
- **Nhận xét bổ sung:**
  > *(Ghi chú các điểm cần cải thiện hoặc đề xuất bổ sung nếu có)*
