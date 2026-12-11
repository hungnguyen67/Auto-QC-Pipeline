# Báo cáo Đối chiếu Định lượng (Bộ kiểm thử V2): 3 Baseline vs Hệ thống T022 Auto-QC

> Bản V2 dùng bộ ảnh và lỗi **hoàn toàn khác** với `BASELINE_VS_T022_REPORT.md` (TS_PILOT_REAL). Không trùng ảnh, không trùng class chính, không trùng mã lỗi ở phần phân tích FP/FN.

- **Cấu hình QC (`config_sha256`):** `c4f29b7103aa55c2...`
- **Guideline áp dụng:** `GUIDELINE_TEST2.docx`
- **Chế độ dữ liệu:** `Dữ liệu thực tế trong repository`
- **Số Test Suite đánh giá:** `1` (TS_PILOT_SMOKE)
- **Tổng số khung hình:** `12`

## 1. Phương pháp luận & Thiết kế 3 Baseline

Để đánh giá khách quan 100%, cả 4 hệ thống đều được chấm trên **cùng tập Ground Truth**, dùng cùng thuật toán ghép cặp **1–1** (cảnh báo lặp cho 1 lỗi thật tính là `FP`), tách riêng tập **Hard Negative** khỏi mẫu số Recall, và đo độ trễ trung vị sau `1` vòng khởi động (warm-up):

1. **`B0_Manual_Checklist` (Kiểm tra thủ công):** Quy trình reviewer soi mắt theo checklist. Khi chưa nạp `--manual-log`, thời gian thủ công tham chiếu theo `configs/baseline_protocol.yaml` là `45.0 giây/frame`, còn thời gian duyệt lại khi có Auto-QC tính theo `thời gian chạy máy + 5.0 giây/cảnh báo`.
2. **`B1_Schema_Only` (Kiểm tra Schema cơ bản):** Chỉ chạy `TaxonomyRule` (ảnh hỏng/kích thước, tên class, loại shape, color map) — bỏ qua toàn bộ lỗi hình học BBox, thuộc tính chéo, Polygon tự cắt và Mask–BBox.
3. **`B2_Naive_Fixed_Threshold` (Ngưỡng cứng không ngữ cảnh):** Chạy rule hình học nhưng tắt toàn bộ cơ chế chống báo giả của T022 (gỡ ngoại lệ kích thước riêng theo class, không hạ cấp `WARNING` khi `occluded=True`, bỏ tiêu chí kép vật nhỏ `<= 32×32 px`, bỏ `respect_z_order`).
4. **`T022_AutoQC` (Hệ thống Đề xuất):** Chạy đầy đủ pipeline của nhóm với toàn bộ rule theo ngữ cảnh.

## 2. Bảng Tổng hợp Toàn cục (`OVERALL` — Engine Tự động Chưa qua Tay Người vs Baseline)

> **Ghi chú đo lường:** Các chỉ số `TP / FP / FN`, `Precision`, `Recall`, `F1`, `Hard-Neg FP` và `Độ trễ (ms/frame)` của `B1`, `B2` và `T022_AutoQC` đo **trực tiếp đầu ra máy tự chạy (chưa qua người duyệt lại)**; riêng cột `Thời gian QC (s)` / `Speedup` của `T022_AutoQC` khi gắn nhãn `[Đo thực tế]` được lấy từ nhật ký quy trình `autoqc_assisted`.

| Hệ thống | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Recall (ERROR) | Hard-Neg FP | Độ trễ (ms/frame) | Thời gian QC (s) | Speedup | Gate Match | Nguồn đo B0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `B0_Manual_Checklist` | 100.00% | 84.62% | 91.67% | 100.00% | 88.89% | `0/2` | `0.00` | `1080.0` | **`1.00x`** | 100.00% | `[Đo thực tế]` |
| `B1_Schema_Only` | 100.00% | 15.38% | 26.67% | 100.00% | 22.22% | `0/2` | `0.00` | `0.0` | **`N/A (2 cảnh báo)`** | 0.00% | `[Ước lượng tham chiếu]` |
| `B2_Naive_Fixed_Threshold` | 61.11% | 84.62% | 70.97% | 72.73% | 88.89% | `2/2` | `0.40` | `63.0` | **`17.14x`** | 100.00% | `[Ước lượng tham chiếu]` |
| `T022_AutoQC` | 91.67% | 84.62% | 88.00% | 100.00% | 88.89% | `0/2` | `0.39` | `324.0` | **`3.33x`** | 100.00% | `[Đo thực tế]` |

## 3. Kết quả Chi tiết Theo Từng Test Suite (Engine Tự chạy vs Baseline)

| Suite | Hệ thống | TP / FP / FN | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Hard-Neg FP | Speedup | Nguồn đo B0 |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `TS_PILOT_SMOKE` | `B0_Manual_Checklist` | `11/0/2` | 100.00% | 84.62% | 91.67% | 100.00% | `0/2` | `1.00x` | `[Đo thực tế]` |
| `TS_PILOT_SMOKE` | `B1_Schema_Only` | `2/0/11` | 100.00% | 15.38% | 26.67% | 100.00% | `0/2` | `N/A (2 cảnh báo)` | `[Ước lượng tham chiếu]` |
| `TS_PILOT_SMOKE` | `B2_Naive_Fixed_Threshold` | `11/7/2` | 61.11% | 84.62% | 70.97% | 72.73% | `2/2` | `17.14x` | `[Ước lượng tham chiếu]` |
| `TS_PILOT_SMOKE` | `T022_AutoQC` | `11/1/2` | 91.67% | 84.62% | 88.00% | 100.00% | `0/2` | `3.33x` | `[Đo thực tế]` |

## 4. So sánh Quy trình Thực tế: `Manual Only` vs `Auto-QC + Reviewer Duyệt lại`

| Chỉ số Quy trình | `Manual Only` (`B0`) | `Auto-QC + Reviewer` (`autoqc_assisted`) | Chênh lệch / Cải thiện |
| :--- | :---: | :---: | :---: |
| **Tổng thời gian QC** | `1080s` (18.0 phút) | `324s` (5.4 phút) | **Giảm 70.00%** |
| **Thời gian trung bình / ảnh** | `90.0s/ảnh` | `27.0s/ảnh` | **`63.0s/ảnh` nhanh hơn** |
| **Hệ số tăng tốc (`Speedup`)** | `1.00x` | **`3.33x`** | **`3.33x`** |
| **Bắt lỗi trước Cross-Review** | `11/13` (84.62%) | **`12/13` (92.31%)** | **+7.69%** |
| **Số vòng bị trả lại (`returned_rounds`)** | `1` | **`0`** | **`-1` vòng** |

## 5. Đặc tả Chi tiết Các Test Case (`TC-Dxx`) — Bộ V2

> Tất cả case dưới đây là case **mới**, khác với bộ gốc `TC-Axx / TC-Bxx / TC-Cxx`. Mỗi case ghi rõ FR, đầu vào (frame + đối tượng), mã lỗi và mức severity kỳ vọng.

### 5.1 Profile A — `cvat_bbox_polygon_polyline` / `cvat_xml`

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-D01`** | Positive | FR-01 | `D01_7f3a91c2-8b4e-4a61-9c2d-3e5f7a8b9c01.jpg`: `car` (`1050,350,1308,520`, tràn mép phải `28 px > 1.0 px`) | `BBOX_OUT_OF_BOUNDS` — **`ERROR`**; khung lỗi đỏ vượt mép phải ảnh `W=1280` |
| **`TC-D02`** | Positive | FR-00 | `D02_2c1d88e0-77a4-4f0b-91c6-2a3d4e5f6a7b.jpg`: `car` vẽ bằng `<polygon>` (`700,380;840,380;840,490;700,490`) | `INVALID_SHAPE_FOR_CLASS` — **`ERROR`** (`car` chỉ cho phép shape `bbox`) |
| **`TC-D03`** | Positive | FR-02 | `D03_91ab44f6-3c52-4d8b-a610-7e8f9a0b1c2d.jpg`: `pedestrian` (`760,390,761.6,391.4` → `1.6×1.4 px`) | `BBOX_TOO_SMALL` — **`ERROR`** (nhiễu click chuột `<= hard_noise_px = 2.0 px`) |
| **`TC-D04`** | Positive | FR-04 | `D04_55ce0a13-6b2d-4f7a-9c8e-1d2b3a4f5c6e.jpg`: `truck` (`880,310,1120,510`) thiếu thuộc tính `occluded` | `MISSING_REQUIRED_ATTRIBUTE` — **`ERROR`** (báo rõ thiếu thuộc tính `occluded`) |
| **`TC-D05`** | Positive | FR-04 | `D05_a2b9c748-41d6-4e0f-b83a-6c7d8e1f3a5b.jpg`: `bus` (`0,280,240,540`, chạm mép trái `xtl=0`, `truncated=false`) | `TRUNCATED_BOUNDARY_MISMATCH` — **`WARNING`** (`cvat_issue_type="ATTRIBUTE_CHECK"`) |
| **`TC-D06`** | Positive | FR-00 | `D06_d4e1f820-93a5-4b7c-81e2-5d3c7b9f1a2b.jpg`: nhãn class lạ `motobike` (không nằm trong taxonomy) | `INVALID_CLASS_NAME` — **`ERROR`** (`cvat_issue_type="UNCERTAIN_SCOPE"`) |
| **`TC-D07`** | Positive | FR-05 | `D07_3b8c6a51-7d4f-4a2b-90c5-2e8d4a6f8b1c.jpg`: `area/direct` có 2 đỉnh lặp lại liên tiếp tại `(412, 508)` | `POLYGON_REPEATED_VERTICES` — **`WARNING`** |
| **`TC-D08`** | Hard Negative | FR-02 | `D03_91ab44f6-3c52-4d8b-a610-7e8f9a0b1c2d.jpg`: `traffic light` (`920,110,925,117` → `5×7 px`) | **KHÔNG BÁO LỖI (`PASS`)** — đạt ngưỡng riêng theo class (`min 4×6 px`, `min_area 24 px²`) |

### 5.2 Profile B — `cvat_semantic_seg` / `cvat_xml`

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-D09`** | Positive | FR-07 | `D09_8f2a4c71-61b3-4e5d-9a82-7c5e3d1f6a2b.jpg`: `building` và `wall` cùng `z_order=0`, chồng lấn `60×40 = 2.400 px² > 25 px²` | `SEMSEG_CLASS_OVERLAP` — **`ERROR`** |
| **`TC-D10`** | Positive | FR-07 | `D10_c6d8e1a4-27f5-4a90-b81c-3d6e5a7b9c0d.jpg`: vùng gán nhãn chưa phủ hết khung `1280×720` (vùng trống `> 5%`) | `SEMSEG_UNLABELED_GAPS` — **`WARNING`** (`annotation_id="FRAME"`) |
| **`TC-D11`** | Positive | FR-07 | `D11_1a7d5b32-94c6-4e8f-a3b5-2c4e6f8b1d0a.jpg`: 2 polygon cùng class `vegetation` chồng nhau (`300..460` & `310..455`, cùng `z_order=1`) | `INSTANCE_OVERLAP_OR_DUPLICATE` — **`WARNING`** |
| **`TC-D12`** | Hard Negative | FR-07 | `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg`: `sky` toàn khung (`z_order=0`) + `<mask>` RLE crop `car` lệch offset `(+520,+380)`, khớp chính xác | **KHÔNG BÁO LỖI (`PASS`)** — không báo giả `SEMSEG_CLASS_OVERLAP` nhờ `respect_z_order=true` |

### 5.3 Profile C — `bdd100k` + ins_seg

| TC ID | Loại ca | FR | Đầu vào (Frame & Đối tượng thực tế) | Kết quả kỳ vọng (`error_type`, `severity`) |
| :---: | :---: | :---: | :--- | :--- |
| **`TC-D13`** | Positive | FR-04 | `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg`: thuộc tính frame `weather="stormy"` (không thuộc enum BDD100K) | `INVALID_ATTRIBUTE_VALUE` — **`ERROR`** (`annotation_id="FRAME"`) |
| **`TC-D14`** | Positive | FR-06 | `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg`: `bike` có `box2d` nhưng mask trong `ins_seg` rỗng | `MASK_EMPTY` — **`ERROR`** |
| **`TC-D15`** | Hard Negative | FR-06 | `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg`: `person` nhỏ (`20×20 = 400 px² <= 1024 px²`), mask lệch `1 px` (`<= 3 px`) | **KHÔNG BÁO LỖI (`PASS`)** — bỏ qua nhiễu raster cho vật nhỏ theo tiêu chí kép `FR-06` |
| **`TC-D16`** | Positive | FR-06 | `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg`: `truck` lớn (`200×200 px`), `IoU ~ 0.92` nhưng lệch cạnh phải `15 px` (`> 12 px`) | `MASK_BBOX_MISALIGNED` — **`ERROR`** (bắt đúng độ lệch cạnh dù IoU cao) |

### 5.4 NFR & Kiểm thử Chức năng Bổ trợ

| TC ID | Hạng mục | Các bước thực hiện | Tiêu chí đạt (Pass Criteria) |
| :---: | :--- | :--- | :--- |
| **`TC-D17`** | **Read-Only Invariance** | Ghi nhận SHA-256 toàn bộ file trong thư mục test trước và sau khi chạy cả 3 profile (Web App lẫn CLI) | `100%` file ảnh và file nhãn gốc không thay đổi nội dung |
| **`TC-D18`** | **Determinism & Exit Code** | Chạy CLI cho Profile A 2 lần vào `reports/run1` và `reports/run2` | Cả 2 lần trả mã thoát `20` (`REWORK`); 2 file `errors.csv` giống nhau từng byte |

## 6. Phân tích & Giới hạn Trung thực

- **So với `B1_Schema_Only`:** `B1` chỉ bắt được 2 lỗi schema (`TC-D02` shape sai, `TC-D06` tên class lạ) và bỏ sót toàn bộ lỗi hình học / thuộc tính / semseg nên `Recall` thấp hơn hẳn `T022_AutoQC`.
- **So với `B2_Naive_Fixed_Threshold`:** `B2` phát sinh `7 FP` trên: xe chồng lấn `occluded=True` (bị tắt hạ cấp), vật nhỏ nhiễu raster trên `pole/traffic light`, lớp `z_order` trong SemSeg, BBox chạm biên `truncated` lệch, polygon đỉnh lặp lại, mask lệch `1 px`, và `track_id` bị dùng trùng — làm `Hard-Neg FP` tăng và `Precision` giảm so với `T022_AutoQC`.
- **So với `B0_Manual_Checklist`:** Khi kết hợp `T022_AutoQC` + Reviewer duyệt lại, tốc độ QC tăng **3.33x** (`1080s → 324s`), tỷ lệ bắt lỗi trước cross-review tăng từ `11/13` (84.62%) lên `12/13` (92.31%), và số vòng bị trả lại giảm từ `1` xuống `0`.
- **Giới hạn trung thực (Rule-Based Scope):** `T022_AutoQC` chỉ phát hiện các lỗi **quy tắc hình học & cấu trúc schema**; các lỗi **ngữ nghĩa thị giác** (nhận nhầm `truck` thành `bus`, bỏ sót đối tượng chưa gán nhãn) nằm ngoài phạm vi máy và vẫn do con người thẩm định ở bước Validation trên CVAT.

## 7. Phân tích Lỗi Cụ thể (FP / FN của `T022_AutoQC`)

### Suite `TS_PILOT_SMOKE` (`B2` có `7` FP vs `T022` có `1` FP, `2` FN)

- **False Positives (`T022_AutoQC` báo thừa / ngưỡng chặt hơn Ground Truth):**
  - `D04_55ce0a13-6b2d-4f7a-9c8e-1d2b3a4f5c6e.jpg` | `D04_...::shape_7` | `POLYGON_REPEATED_VERTICES` (`WARNING`): 2 đỉnh lặp lại trong `0.5 px`; Ground Truth đánh dấu vùng `area/direct` sạch.
- **False Negatives (`T022_AutoQC` bỏ sót so với Ground Truth):**
  - `D07_3b8c6a51-7d4f-4a2b-90c5-2e8d4a6f8b1c.jpg` | `lane/road curb 204` | `POLYLINE_INVALID` (`WARNING`): đoạn polyline nhảy dài bất thường (`max_segment_jump_ratio > 0.60`).
  - `D12_4e9c2a78-61d3-4f5b-92c7-5e8a1b3d6f09.jpg` | `bike 221` | `MASK_EMPTY` (`ERROR`): mask trong `ins_seg` rỗng nhưng BBox vẫn còn.

## 8. Nhật ký Đo Thời gian Người thật (`--manual-log`)

| Reviewer | Mode | Suite | Frames | Thời gian (s) | Bắt trước Cross-Review | Returned Rounds | Ghi chú |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `MINHQUAN` | `manual_only` | `TS_PILOT_SMOKE` | `12` | `1080` | `11/13` | `1` | Soi tay không dùng tool |
| `MINHQUAN` | `autoqc_assisted` | `TS_PILOT_SMOKE` | `12` | `324` | `12/13` | `0` | Chạy AutoQC rồi duyệt lại |
