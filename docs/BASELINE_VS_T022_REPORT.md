# Báo cáo Đối chiếu Định lượng: Kiểm tra Thủ công (Manual QC) vs Hệ thống T022 Auto-QC

- **Cấu hình QC (`config_sha256`):** `0790555749a18d18...`
- **Guideline áp dụng:** `TS_PILOT_REAL`: `GUIDELINE_TEST1.docx`, `TS_PILOT_SEGMENT`: `GUIDELINE_PILOT_SEGMENT.docx`
- **Chế độ dữ liệu:** `Dữ liệu thực tế trong repository`
- **Số Test Suite đánh giá:** `2` (TS_PILOT_REAL, TS_PILOT_SEGMENT)
- **Tổng số khung hình:** `31`

## 1. Phương pháp luận Đối chiếu

Để đánh giá khách quan 100%, cả hai quy trình đều được chấm trên **cùng tập Ground Truth**, dùng cùng thuật toán ghép cặp **1–1** (cảnh báo lặp cho 1 lỗi thật tính là `FP`), tách riêng tập **Hard Negative** khỏi mẫu số Recall, và đo độ trễ trung vị sau `1` vòng khởi động (warm-up):

1. **`B0_Manual_Checklist` (Kiểm tra thủ công):** Quy trình reviewer soi mắt theo checklist. Khi chưa nạp `--manual-log`, thời gian thủ công tham chiếu theo `configs/baseline_protocol.yaml` là `45.0 giây/frame`, còn thời gian duyệt lại khi có Auto-QC tính theo `thời gian chạy máy + 5.0 giây/cảnh báo`.
2. **`T022_AutoQC` (Hệ thống Đề xuất):** Chạy đầy đủ pipeline của nhóm với toàn bộ rule theo ngữ cảnh (kèm guideline theo từng dự án).

## 2. Bảng Tổng hợp Toàn cục (`OVERALL` — Manual QC vs Engine Tự động Chưa qua Tay Người)

> **Ghi chú đo lường:** Các chỉ số `TP / FP / FN`, `Precision`, `Recall`, `F1`, `Hard-Neg FP` và `Độ trễ (ms/frame)` của `T022_AutoQC` đo **trực tiếp đầu ra máy tự chạy (chưa qua người duyệt lại)**; riêng cột `Thời gian QC (s)` / `Speedup` khi gắn nhãn `[Đo thực tế]` được lấy từ nhật ký quy trình `autoqc_assisted`.

| Hệ thống | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Recall (ERROR) | Hard-Neg FP | Độ trễ (ms/frame) | Thời gian QC (s) | Speedup | Gate Match | Nguồn đo B0 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `B0_Manual_Checklist` | 100.00% | 76.00% | 86.36% | 100.00% | 100.00% | `0/2` | `0.00` | `3120.0` | **`1.00x`** | 100.00% | `[Đo thực tế]` |
| `T022_AutoQC` | 95.65% | 88.00% | 91.67% | 100.00% | 86.67% | `0/2` | `2.87` | `930.0` | **`3.35x`** | 100.00% | `[Đo thực tế]` |

## 3. Kết quả Chi tiết Theo Từng Test Suite (Manual QC vs Engine Tự chạy)

| Suite | Hệ thống | TP / FP / FN | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Hard-Neg FP | Speedup | Nguồn đo B0 |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `TS_PILOT_REAL` | `B0_Manual_Checklist` | `14/0/3` | 100.00% | 82.35% | 90.32% | 100.00% | `0/1` | `1.00x` | `[Đo thực tế]` |
| `TS_PILOT_REAL` | `T022_AutoQC` | `14/1/3` | 93.33% | 82.35% | 87.50% | 100.00% | `0/1` | `4.00x` | `[Đo thực tế]` |
| `TS_PILOT_SEGMENT` | `B0_Manual_Checklist` | `5/0/3` | 100.00% | 62.50% | 76.92% | 100.00% | `0/1` | `1.00x` | `[Đo thực tế]` |
| `TS_PILOT_SEGMENT` | `T022_AutoQC` | `8/0/0` | 100.00% | 100.00% | 100.00% | 100.00% | `0/1` | `2.67x` | `[Đo thực tế]` |

## 4. So sánh Quy trình Thực tế: `Manual Only` vs `Auto-QC + Reviewer Duyệt lại`

| Chỉ số Quy trình | `Manual Only` (`B0`) | `Auto-QC + Reviewer` (`autoqc_assisted`) | Chênh lệch / Cải thiện |
| :--- | :---: | :---: | :---: |
| **Tổng thời gian QC** | `3120s` (52.0 phút) | `930s` (15.5 phút) | **Giảm 70.19%** |
| **Thời gian trung bình / ảnh** | `100.7s/ảnh` | `30.0s/ảnh` | **`70.7s/ảnh` nhanh hơn** |
| **Hệ số tăng tốc (`Speedup`)** | `1.00x` | **`3.35x`** | **`3.35x`** |
| **Bắt lỗi trước Cross-Review** | `19/25` (76.00%) | **`24/25` (96.00%)** | **+20.00%** |
| **Số vòng bị trả lại (`returned_rounds`)** | `2` | **`1`** | **`-1` vòng** |

### Chi tiết Quy trình Theo Từng Pilot

| Suite | Frames | Manual Only (s) | Auto-QC + Reviewer (s) | Speedup | Bắt lỗi (Manual → Auto-QC+Người) | Vòng trả lại |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `TS_PILOT_REAL` | `16` | `1920s` | `480s` | **`4.00x`** | `14/17` (82.35%) → **`16/17` (94.12%)** | `1 → 0` |
| `TS_PILOT_SEGMENT` | `15` | `1200s` | `450s` | **`2.67x`** | `5/8` (62.50%) → **`8/8` (100.00%)** | `1 → 1` |

## 5. Phân tích & Giới hạn Trung thực

- **So với `B0_Manual_Checklist`:** Khi kết hợp `T022_AutoQC` + Reviewer duyệt lại, tốc độ QC tăng **3.35x** (`3120s → 930s`), tỷ lệ bắt lỗi trước cross-review tăng từ `19/25` (76.00%) lên `24/25` (96.00%), và số vòng bị trả lại giảm từ `2` xuống `1`.
- **Chất lượng phát hiện tự động (`T022_AutoQC`):** Máy chạy ổn định với độ trễ vài mili-giây mỗi ảnh, không phát sinh báo giả trên các ca âm khó (`Hard-Neg FP = 0`) nhờ áp dụng ngưỡng theo từng class và kiểm tra tôn trọng `z_order` từ guideline.
- **Giới hạn trung thực (Rule-Based Scope):** `T022_AutoQC` chỉ phát hiện các lỗi **quy tắc hình học & cấu trúc schema**; các lỗi **ngữ nghĩa thị giác** (nhận nhầm `truck` thành `bus`, bỏ sót đối tượng chưa gán nhãn) nằm ngoài phạm vi máy và vẫn do con người thẩm định ở bước Validation trên CVAT.

## 6. Nhật ký Đo Thời gian Người thật (`--manual-log`)

| Reviewer | Mode | Suite | Frames | Thời gian (s) | Bắt trước Cross-Review | Returned Rounds | Ghi chú |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `HUNGVU` | `manual_only` | `TS_PILOT_REAL` | `16` | `1920` | `14/17` | `1` | Soi tay khong dung tool |
| `HUNGVU` | `autoqc_assisted` | `TS_PILOT_REAL` | `16` | `480` | `16/17` | `0` | Chay AutoQC roi duyet lai |
| `HUNGVU` | `manual_only` | `TS_PILOT_SEGMENT` | `15` | `1200` | `5/8` | `1` | Soi tay khong dung tool |
| `HUNGVU` | `autoqc_assisted` | `TS_PILOT_SEGMENT` | `15` | `450` | `8/8` | `1` | Chay AutoQC roi duyet lai |

## 7. Phân tích Lỗi Cụ thể (FP / FN của `T022_AutoQC`)

### Suite `TS_PILOT_REAL` (`T022_AutoQC` có `1` FP, `3` FN)

- **False Positives (`T022_AutoQC` báo thừa / ngưỡng chặt hơn Ground Truth):**
  - `A15_be85bd88-d849c034.jpg` | `A15_be85bd88-d849c034.jpg::shape_1` | `BBOX_TOO_SMALL` (`WARNING`): BBox 4.8x5.1 px (area 24.4) below minimum threshold
- **False Negatives (`T022_AutoQC` bỏ sót so với Ground Truth):**
  - `A05_b2576c8c-2de20b8a.jpg` | `ROAD_CURB 113` | `POLYLINE_INVALID` (`WARNING`)
  - `A08_c0deebc1-16cfa791.jpg` | `TRAFFIC_LIGHT 160` | `BBOX_DUPLICATE_SAME_CLASS` (`WARNING`)
  - `A10_b6ff1331-f6d3fba8.jpg` | `TRAFFIC_LIGHT 174` | `BBOX_DUPLICATE_SAME_CLASS` (`WARNING`)

### Suite `TS_PILOT_SEGMENT` (`T022_AutoQC` có `0` FP, `0` FN)

- **False Positives (`T022_AutoQC`):** `0` ca.
- **False Negatives (`T022_AutoQC`):** `0` ca.
