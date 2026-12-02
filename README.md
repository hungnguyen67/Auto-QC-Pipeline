# T022 — AutoQC Rule-Based cho Bounding Box & Segmentation 2D

> **Mã đề tài:** `N2-04A` · **Nhóm:** `T022` · **Lĩnh vực:** Kiểm soát chất lượng dữ liệu thị giác máy tính (AutoQC / Data QA)
>
> Hệ thống kiểm định chất lượng tự động theo hướng **Rule-Based** (dựa trên quy tắc, dễ giải thích, tái lập 100%), quét các nhãn 2D — bounding box, polygon, polyline và mask segmentation — từ **CVAT** (`XML 1.1`, `COCO 1.0`) và **BDD100K** (`det_20`, `poly2d`, bitmask `10K ins_seg`). Nguyên tắc: **máy kiểm quy tắc, người kiểm ý nghĩa**; trong phạm vi MVP không huấn luyện/tinh chỉnh model AI mới.

---

## 1. Bảng thông tin cốt lõi (Quick Facts)

| Hạng mục | Chi tiết |
| :--- | :--- |
| **Mã đề án** | `N2-04A` (Chủ đề gốc: `04 · Quality control check`) |
| **Khối chuyên môn** | Giữ chất lượng (Quality Assurance & Data Governance) |
| **Tên giải pháp** | Pre-submission Auto-QC for 2D BBox & Segmentation |
| **Tập dữ liệu chuẩn** | **BDD100K** (camera hành trình) + nhãn **CVAT Cohort 5A** (`cohort-5a`) |
| **Tác vụ hỗ trợ** | 2D Bounding Box (Object Detection) & 2D Polygon / Mask (Segmentation) |
| **Người thụ hưởng** | **Annotator** (tự kiểm trước khi nộp) và **Reviewer / Lead QC** (giảm tải review thủ công) |
| **Định dạng đầu vào** | `cvat_xml` · `coco` · `bdd100k` |
| **Ngôn ngữ / Thư viện** | Python `>= 3.10`, NumPy, OpenCV headless, Shapely `>= 2.1`, Pillow, Pandas, PyYAML, Streamlit, Pytest |

### Bài toán & nút thắt cổ chai

Quy trình sản xuất nhãn công nghiệp gồm 5 giai đoạn: thu thập dữ liệu → sinh nhãn nháp AI → Annotator vẽ nhãn (BBox/Mask trên CVAT) → thẩm định & QC (Reviewer soi mắt) → training & deploy. Nút thắt nằm ở khâu QC thủ công:

- **Quá tải nhân lực:** soi mắt toàn bộ nhãn tốn nhiều giờ công và dễ bỏ sót lỗi hình học/schema.
- **Tắc nghẽn tại Quality Gate:** nhiều cảnh báo chưa duyệt vượt ngưỡng khiến cả lô bị `HOLD`.
- **Lỗi vi phạm bất biến hình học:** polygon tự cắt, box trùng/tràn viền/box bằng 0 gây sai lệch khi huấn luyện model.

Giải pháp đặt một **cổng QC tự động tiền nộp (Shift-Left Auto-QC)** chạy ngay trước khi gửi sang Review chéo, chặn sớm các lỗi cú pháp & hình học.

---

## 2. Luồng hệ thống

```text
Input (Read-Only) → Parser (CVAT XML 1.1 / COCO 1.0 / BDD100K)
→ Canonical Normalizer → Rule-Based QC Engine → Báo cáo CSV/JSON + QC Gate
→ Web Demo Streamlit
```

Mỗi lỗi phát hiện được truy vết đầy đủ: `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `message`, `location`, `qc_category`, `guideline_ref`, và gợi ý `cvat_issue_type` cho các cảnh báo cần người phán đoán.

### Nguyên tắc kỹ thuật bắt buộc

- **Bất biến dữ liệu gốc (Read-only):** engine chỉ đọc, tuyệt đối không ghi đè/sửa ảnh và nhãn đầu vào, không upload ngược annotation lên CVAT `cohort-5a` (Quy tắc #6 Cohort 5A).
- **Cấu hình hóa 100%:** mọi ngưỡng số, danh sách class, color map và thuộc tính bắt buộc đều đọc từ `configs/qc_config.yaml` — không ghi cứng trong mã nguồn.
- **Tính tái lập (Determinism):** chạy 2 lần trên cùng đầu vào & cấu hình cho báo cáo giống nhau từng byte (trừ timestamp trong JSON).
- **Truy vết đầy đủ:** mỗi lỗi gắn frame, annotation, điều khoản guideline bị vi phạm và nhóm Issue CVAT gợi ý.

---

## 3. Ba Profile dữ liệu

Ba profile được tách riêng trong `configs/qc_config.yaml`:

| Profile | Format | Nội dung |
| :--- | :--- | :--- |
| `cvat_bbox_polygon_polyline` | `cvat_xml` | 10 class BBox (`pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`), 2 polygon (`area/direct`, `area/alternative`), 8 polyline (`lane/*`); BBox bắt buộc `occluded` & `truncated`. **Luồng chủ lực 3 tuần.** |
| `cvat_semantic_seg` | `cvat_xml` | 19 class cố định kèm color map HEX chuẩn; kiểm tra chồng lấn class, pixel bỏ sót và đúng color map. |
| `bdd100k` | `bdd100k` | `det_20` BBox, `poly2d` (có đường cong Bezier `'C'`), bitmask RGBA `10K ins_seg`; thuộc tính frame `weather` / `scene` / `timeofday` và thuộc tính nhãn. |

> **Ánh xạ tên class (alias):** khi kiểm tra Taxonomy (`INVALID_CLASS_NAME`), engine đối chiếu nguyên văn tên class với danh sách chuẩn của profile (guideline cấm đổi tên). Bảng `class_alias_map` (`pedestrian ↔ person`, `motor ↔ motorcycle`, `bike ↔ bicycle`, `traffic light ↔ traffic_light`, `traffic sign ↔ traffic_sign`) chỉ được Normalizer dùng khi đối chiếu chéo Mask ↔ BBox giữa các nguồn dữ liệu.

---

## 4. Nhóm quy tắc QC & ngưỡng mặc định

Các quy tắc bật/tắt và tinh chỉnh theo profile trong `configs/qc_config.yaml`:

| Nhóm quy tắc | Khối config | Kiểm tra |
| :--- | :--- | :--- |
| Quy chuẩn ảnh, Taxonomy & Shape | `FR-00` | Kích thước/đuôi ảnh, tên class hợp lệ, loại shape cho phép theo class. |
| BBox ngoài ảnh / hình học không hợp lệ | `bbox_bounds` | Box tràn ảnh, kích thước sai; chạm biên so với `truncated`. |
| BBox quá nhỏ | `bbox_tiny` | Box quá nhỏ và nhiễu click chuột, có override theo từng class. |
| BBox trùng cùng class | `bbox_duplicate` | Trùng theo IoU + lệch tâm + tỷ lệ diện tích; hạ cấp WARNING khi bị `occluded`. |
| Thuộc tính bắt buộc & chéo `truncated` | (attribute rules) | Thiếu/sai thuộc tính bắt buộc, nhất quán `truncated` khi chạm biên. |
| Hợp lệ Polygon & Polyline | `polygon_validity`, `polyline_validity` | Tự giao cắt, hình học không hợp lệ, tràn biên, đỉnh lặp, độ dài/jump lane polyline; rời rạc hóa Bezier. |
| Lệch Mask ↔ BBox | `mask_bbox_alignment` | IoU và lệch cạnh giữa mask/polygon với BBox khớp tương ứng. |
| Semantic Segmentation | `semantic_seg_rules` | Chồng lấn class theo z-order, tỷ lệ pixel chưa gán nhãn, kiểm tra color map. |
| Thống kê cấp job | `job_stats` | Z-score số lượng theo class, drift diện tích, lệch tỷ lệ thuộc tính giữa các job. |

### Ngưỡng mặc định (lấy từ `qc_config.yaml`)

- **BBox bounds:** dung sai `1.0` px; cảnh báo chạm biên trong `2.0` px.
- **BBox tiny:** tối thiểu `8.0 × 8.0` px, diện tích `64.0 px²`; nhiễu cứng `≤ 2.0` px. Override: `traffic light` `4.0 × 6.0` / `24.0 px²`, `traffic sign` `5.0 × 5.0` / `25.0 px²`.
- **BBox trùng:** IoU ERROR `≥ 0.90`, WARNING `≥ 0.75`; tỷ lệ lệch tâm `≤ 0.10`; tỷ lệ diện tích `≥ 0.80`.
- **Polygon:** mẫu Bezier `8` đoạn; dung sai biên `1.0` px; diện tích tối thiểu `16.0 px²` (chỉ kiểm tra sau `make_valid`).
- **Polyline:** độ dài tối thiểu `5.0` px; tỷ lệ jump đoạn bất thường `0.60`.
- **Mask ↔ BBox:** IoU ERROR `≤ 0.70`, WARNING `≤ 0.85`; lệch cạnh ERROR `> 12.0` px, WARNING `> 5.0` px; vật nhỏ `≤ 1024 px²` chỉ báo khi lệch `> 3.0` px.
- **Semantic Seg:** chồng lấn khác class `> 25.0 px²` → ERROR; pixel chưa gán nhãn `> 0.05` → WARNING.
- **Gate:** tỷ lệ frame có WARNING `≥ 0.10` → `HOLD`.

---

## 5. Hợp đồng báo cáo lỗi (Error Contract)

Báo cáo xuất ra `errors.csv` và `errors.json`. Mỗi bản ghi (`ErrorRecord`) gồm:

| Trường | Ý nghĩa |
| :--- | :--- |
| `frame_id` | ID khung hình chứa lỗi. |
| `annotation_id` | ID đối tượng lỗi (hoặc `"FRAME"` nếu lỗi cấp khung hình). |
| `class_name` | Tên class gốc đúng như file annotation. |
| `error_type` | Mã lỗi chuẩn (xem Mục 5 trong `PROJECT_REQUIREMENTS.md`). |
| `severity` | `ERROR` hoặc `WARNING`. |
| `message` | Mô tả chi tiết kèm giá trị đo được. |
| `location` | `{"bbox": [...], "mask_bbox": [...], "point": [x, y]}`. |
| `qc_category` | Nhóm lỗi: `Taxonomy` · `Geometry` · `Attributes` · `Instance_Overlap` · `Consistency`. |
| `guideline_ref` | Điều khoản guideline bị vi phạm. |
| `related_annotation_id` | ID đối tượng thứ 2 (lỗi trùng lặp / chồng lấn). |
| `cvat_issue_type` | Gợi ý nhóm Issue Cohort 5A (VD: `ATTRIBUTE_CHECK`, `UNCERTAIN_*`, `LOW_VISIBILITY`) — chỉ gắn cho `WARNING` cần người phán đoán. |
| `metrics` | Số liệu đo kèm theo (IoU, diện tích, độ lệch tâm…). |

Ví dụ bản ghi JSON:

```json
{
  "frame_id": "b1c81faa-3df9d042.jpg",
  "annotation_id": "10423",
  "class_name": "car",
  "error_type": "BBOX_OUT_OF_IMAGE",
  "severity": "ERROR",
  "qc_category": "Geometry",
  "message": "Hộp bao vượt khung ảnh W=1280 (x2=1302.5 px). Mức tràn: 22.5 px.",
  "location": { "bbox": [12.0, 40.0, 1302.5, 210.0] },
  "guideline_ref": "BBox Guideline V1 §Bounds",
  "cvat_issue_type": null,
  "related_annotation_id": null,
  "metrics": { "overflow_px": 22.5 }
}
```

---

## 6. Cấu trúc Repository

```text
T022/
├── PROJECT_CONTEXT.md              # Ngữ cảnh nhanh & quy tắc kỹ thuật cốt lõi
├── PROJECT_REQUIREMENTS.md         # Đặc tả nguồn chuẩn (FR-00 … FR-11, NFR, vai trò, Pilot)
├── README.md                       # Hướng dẫn cài đặt, chạy CLI, Streamlit & Demo
├── requirements.txt                # Danh sách thư viện Python
├── configs/
│   └── qc_config.yaml              # 3 profile, color map, toàn bộ ngưỡng QC
├── src/
│   └── qc_engine/
│       ├── models.py               # FrameRecord, AnnotationRecord, ErrorRecord
│       ├── config.py               # Bộ nạp & kiểm tra cấu hình YAML
│       ├── parsers/                # Parser CVAT XML, COCO, BDD100K + Normalizer
│       ├── rules/                  # Taxonomy, BBox, attribute, polygon, mask-BBox, semseg
│       ├── engine.py               # Bộ điều phối chạy rule & đánh giá Gate
│       ├── reporter.py             # errors.csv / errors.json + thống kê
│       ├── visualizer.py            # Overlay OpenCV (chạy headless được)
│       └── cli.py                   # Giao diện dòng lệnh một bước
├── app/
│   └── streamlit_app.py            # Web demo Streamlit tương tác
├── scripts/
│   ├── inject_synthetic_errors.py  # Tập lỗi giả lập + MANIFEST.csv
│   └── evaluate_pilot.py           # Recall / Precision / F1 / thời gian QC
├── tests/
│   └── fixtures/                    # Mẫu sạch & mẫu lỗi giả lập (commit Git)
└── docs/
    └── plans/                       # Kế hoạch đồng bộ mentor & ghi chú thiết kế
```

---

## 7. Cài đặt

### Yêu cầu

- Python `>= 3.10`
- Thư viện trong `requirements.txt`: NumPy `>= 1.26`, OpenCV headless `>= 4.9`, Shapely `>= 2.1`, Pillow `>= 10.0`, Pandas `>= 2.2`, PyYAML `>= 6.0`, Streamlit `>= 1.35`, Pytest `>= 8.0`.

### Cài đặt môi trường

```powershell
# Từ thư mục gốc dự án
python -m venv .venv
.venv\Scripts\Activate.ps1            # Windows PowerShell
# source .venv/bin/activate          # Linux / macOS

pip install -r requirements.txt
```

Vì package nằm dưới `src/`, thêm vào `PYTHONPATH` hoặc cài ở chế độ editable:

```powershell
$env:PYTHONPATH = "src"
# hoặc: pip install -e .
```

---

## 8. Chạy engine QC

### CLI (một bước)

```powershell
python -m qc_engine.cli `
  --input <file_or_dir_annotation> `
  --images <thu_muc_anh> `
  --format <cvat_xml|coco|bdd100k> `
  --profile <cvat_bbox_polygon_polyline|cvat_semantic_seg|bdd100k> `
  --config configs/qc_config.yaml `
  --out reports/
```

### Mã thoát QC Gate

| Mã thoát | Quyết định | Điều kiện |
| :---: | :--- | :--- |
| `0` | `RELEASE` | 0 `ERROR` và tỷ lệ frame có WARNING `< warn_ratio_hold`. |
| `10` | `HOLD` | 0 `ERROR` nhưng tỷ lệ frame có WARNING `≥ warn_ratio_hold`. |
| `20` | `REWORK` | Còn ít nhất 1 `ERROR`. |
| `1` | `RUNTIME_ERROR` | Sai tham số hoặc không đọc được file đầu vào. |

**Xử lý HOLD:** các WARNING được đánh dấu *"đã xem, giữ nguyên"* kèm lý do được ghi vào `reports/reviewed_warnings.json`, khoá theo `(frame_id, annotation_id, error_type)`. Các cảnh báo đã review được loại khỏi `warn_ratio` mà không chạm dữ liệu gốc.

### Web demo Streamlit

```powershell
streamlit run app/streamlit_app.py
```

Demo cho phép: chọn profile & format, tải file annotation / trỏ thư mục cục bộ + thư mục ảnh, chỉnh ngưỡng trực tiếp (mặc định lấy từ `qc_config.yaml`), chạy QC, xem KPI tổng quan + bảng lỗi lọc được, hiển thị overlay OpenCV trên frame đã chọn, và tải báo cáo CSV/JSON.

---

## 9. Kiểm thử & Đánh giá Pilot

### Chạy test suite

```powershell
pytest
```

Test bao gồm parser, BBox, attribute, polygon, mask–BBox, semseg và pipeline end-to-end. Mỗi quy tắc phải qua cả **ca dương** (lỗi chèn có chủ ý, khai báo trong `MANIFEST.csv`) lẫn **ca âm khó** (nhãn hợp lệ dễ gây nhầm).

### Giao thức Pilot

Pilot tách **Tập hiệu chỉnh (Calibration Set)** (dùng để tinh chỉnh ngưỡng) và **Tập đo mù (Blind Test Set)** (`MANIFEST.csv`, do một thành viên không tham gia hiệu chỉnh giữ).

Chỉ số đo:

- **Recall**, **Precision**, **F1** theo nhóm lỗi luật và đối chiếu chéo.
- **Thời gian QC** trên CPU laptop thường.
- **Số vòng trả lại / job** (rework loops) so với baseline thực tế từ CVAT `cohort-5a`.
- **Real Defect Coverage:** tỷ lệ lỗi Reviewer thực tế (CVAT Issues) mà AutoQC bắt được.

```powershell
python scripts/evaluate_pilot.py
```

---

## 10. Lộ trình triển khai (3 tuần)

- **Tuần 1 — Đọc & chuẩn hóa dữ liệu, BBox QC:** parser và schema chuẩn (`Frame ID` / `Annotation ID`), quy tắc BBox & attribute/taxonomy; dựng UI Streamlit tối giản cuối tuần.
- **Tuần 2 — Segmentation QC, báo cáo, test lỗi giả lập:** polygon/polyline/mask QC, báo cáo CSV/JSON truy vết được, bộ test Pytest lỗi giả lập.
- **Tuần 3 — Web demo, tích hợp, Pilot:** dashboard Streamlit, tích hợp end-to-end, đánh giá pilot mù và báo cáo.

**Thứ tự ưu tiên luồng:** `cvat_bbox_polygon_polyline` + `CVAT XML 1.1` là luồng chủ lực chạy thông đầu-cuối; `bdd100k` (`10K ins_seg` + `det_20`) phục vụ chứng minh luật lệch Mask–BBox (`FR-06`); parser `COCO 1.0` làm sau cùng nếu còn thời gian.

---

## 11. Bẫy kỹ thuật cần nhớ

- **CVAT XML `<mask>` RLE:** áp dụng dịch tọa độ `(+left, +top)` khi giải mã RLE mask cropped.
- **BDD100K Bezier `'C'`:** rời rạc hóa đoạn cong thành đỉnh polyline trước khi kiểm tra hình học.
- **Sửa polygon:** dùng `shapely.make_valid(method="structure", keep_collapsed=False)` thay cho `buffer(0)`; không kiểm tra `area == 0` trước khi thử sửa hình nơ (bowtie).
- **Rasterization Semantic overlap:** rasterize theo `z_order` trước khi kiểm tra chồng lấn class, tránh false-positive dồn dập trên các polygon CVAT xếp chồng.
- **Vệ sinh Git:** không commit ảnh raw lớn, `.env`, `.venv/`, `work/`, `reports/`, `outputs/` (xem `.gitignore`).

---

## 12. Tài liệu dự án

- [`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md) — ngữ cảnh nhanh & quy tắc cốt lõi.
- [`PROJECT_REQUIREMENTS.md`](./PROJECT_REQUIREMENTS.md) — đặc tả chức năng/phi chức năng đầy đủ (FR-00 … FR-11, NFR, vai trò, giao thức Pilot).
- [`docs/plans/`](./docs/plans/) — kế hoạch đồng bộ phản hồi mentor.
