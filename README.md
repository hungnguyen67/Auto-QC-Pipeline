# T022 — Auto-QC Rule-Based cho Bounding Box & Segmentation 2D

> **Mã đề tài:** `N2-04A` · **Nhóm:** `T022` · **Lĩnh vực:** Kiểm soát chất lượng dữ liệu thị giác máy tính (Auto-QC / Data QA)
>
> Hệ thống kiểm định chất lượng tiền nộp (**Pre-submission Auto-QC**) theo hướng **Rule-Based** (dựa trên quy tắc, dễ giải thích, tái lập 100%, **Read-Only** tuyệt đối), quét nhãn 2D — bounding box, polygon, polyline và mask segmentation — từ **CVAT** (`XML 1.1`) và **BDD100K** (`det_20`, `poly2d`, bitmask `10K ins_seg`). Nguyên tắc: **máy kiểm quy tắc, người kiểm ý nghĩa**; trong phạm vi MVP không huấn luyện/tinh chỉnh model AI mới.

---

## 1. Bảng thông tin cốt lõi (Quick Facts)

| Hạng mục | Chi tiết |
| :--- | :--- |
| **Mã đề án** | `N2-04A` (Chủ đề gốc: `04 · Quality control check`) |
| **Khối chuyên môn** | Giữ chất lượng (Quality Assurance & Data Governance) |
| **Tên giải pháp** | Pre-submission Auto-QC for 2D BBox & Segmentation |
| **Tập dữ liệu chuẩn** | **BDD100K** (camera hành trình) + nhãn **CVAT Cohort 5A** (`cohort-5a`) |
| **Tác vụ hỗ trợ** | 2D Bounding Box (Object Detection) & 2D Polygon / Polyline / Mask (Segmentation) |
| **Người dùng chính** | **Annotator** (tự kiểm tại máy trước khi bấm *Finish the job*) & **Reviewer / Mentor** (kiểm chứng độc lập, rà soát `WARNING`) |
| **Định dạng đầu vào** | `cvat_xml` · `bdd100k` *(Parser `coco` ở trạng thái P2 / đang cân nhắc phạm vi)* |
| **Giao diện chính** | **Auto-QC Web App** (FastAPI `app/orca_server.py` + `app/web/`, thiết kế *Cartographic Survey Plate*) & CLI `qc_engine.cli` *(kèm bản Streamlit dự phòng)* |
| **Ngôn ngữ / Thư viện** | Python `>= 3.10`, FastAPI, Uvicorn, NumPy, OpenCV headless, Shapely `>= 2.1`, Pillow, Pandas, PyYAML, Pytest, HTTPX |

### Bài toán & nút thắt cổ chai

Trong vòng đời job trên CVAT `cohort-5a` (`annotation → validation → acceptance`), nút thắt nằm ở các vòng trả job (`rejected`) do lỗi kỹ thuật/hình học nhỏ rất dễ sót bằng mắt thường:

- **Lỗi "vô hình bằng mắt thường":** polygon tự cắt dạng hình nơ (bowtie), box click nhầm 1–2 px, box tràn mép ảnh vài pixel, quên bật `truncated` khi chạm biên, sai tên class/shape.
- **Lãng phí vòng ping-pong giữa 3 người:** Annotator nộp → Reviewer mất công soi lỗi vặt và mở Issue → Lead trả `rejected` → Annotator sửa lại.
- **Tắc nghẽn tại Quality Gate:** nhiều cảnh báo `WARNING` chưa duyệt vượt ngưỡng khiến cả lô bị `HOLD`.

Giải pháp đặt một **cổng QC tự động tiền nộp (Pre-flight Check)** chạy cục bộ ngay trước khi bấm *Finish the job*, chuyển vòng tự sửa về máy Annotator trong vài giây và để Reviewer tập trung vào kiểm tra ngữ nghĩa.

---

## 2. Luồng hệ thống

```text
Input (Read-Only) → Parser (CVAT XML 1.1 / BDD100K JSON + ins_seg)
→ Canonical Normalizer → Rule-Based QC Engine → Báo cáo CSV/JSON + 3-State Gate
→ Auto-QC Web App (FastAPI + app/web/) & CLI
```

Mỗi lỗi phát hiện (`ErrorRecord`) được truy vết đầy đủ: `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `qc_category`, `guideline_ref`, `message`, `location`, `metrics`, và gợi ý `cvat_issue_type` (chỉ gắn cho `WARNING` cần người phán đoán).

### Nguyên tắc kỹ thuật bắt buộc

- **Bất biến dữ liệu gốc (Strict Read-Only):** engine chỉ đọc, tuyệt đối không ghi đè/sửa ảnh và nhãn đầu vào, không upload ngược annotation lên CVAT `cohort-5a` (Quy tắc #6 Cohort 5A).
- **Cấu hình hóa 100%:** mọi ngưỡng số, danh sách class, color map và thuộc tính bắt buộc đều đọc từ [configs/qc_config.yaml](./configs/qc_config.yaml) — không ghi cứng trong mã nguồn.
- **Tính tái lập (Determinism):** chạy 2 lần trên cùng đầu vào & cấu hình cho `errors.csv` giống nhau từng byte.
- **An toàn đường dẫn (Path Sandboxing):** Web API `/api/run` chỉ cho phép đọc thư mục trong `tests/fixtures/` và `private/` (trả `403` nếu ngoài vùng cho phép); hỗ trợ `ORCA_UPLOAD_ONLY=1` khi triển khai Docker/Render.

---

## 3. Ba Profile dữ liệu

Ba profile được tách riêng trong [configs/qc_config.yaml](./configs/qc_config.yaml):

| Profile | Format | Nội dung |
| :--- | :--- | :--- |
| `cvat_bbox_polygon_polyline` | `cvat_xml` | 10 class BBox (`pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`), 2 polygon (`area/direct`, `area/alternative`), 8 polyline (`lane/*`); BBox bắt buộc `occluded` & `truncated`. **Luồng chủ lực.** |
| `cvat_semantic_seg` | `cvat_xml` | 19 class cố định kèm `color_map_hex` chuẩn; kiểm tra chồng lấn class có `respect_z_order: true`, pixel bỏ sót, trùng instance và màu label `<meta>`. |
| `bdd100k` | `bdd100k` | `det_20` BBox, `poly2d` (có đường cong Bezier `'C'`), bitmask RGBA `10K ins_seg`; thuộc tính frame `weather` / `scene` / `timeofday` và đối chiếu `MASK_BBOX_MISALIGNED` (`FR-06`). |

> **Ánh xạ tên class (`class_alias_map`):** khi kiểm tra Taxonomy (`INVALID_CLASS_NAME`), engine đối chiếu nguyên văn tên class với danh sách chuẩn của profile (guideline cấm đổi tên). Bảng `class_alias_map` (`pedestrian ↔ person`, `motor ↔ motorcycle`, `bike ↔ bicycle`, `traffic light ↔ traffic_light`, `traffic sign ↔ traffic_sign`) chỉ được Normalizer dùng khi đối chiếu chéo Mask ↔ BBox giữa các nguồn dữ liệu.

---

## 4. Nhóm quy tắc QC & ngưỡng mặc định

Các quy tắc bật/tắt và tinh chỉnh theo profile trong [configs/qc_config.yaml](./configs/qc_config.yaml):

| Nhóm quy tắc | Khối config | Kiểm tra | Trạng thái |
| :--- | :--- | :--- | :---: |
| Quy chuẩn ảnh, Taxonomy & Shape (`FR-00`) | `profiles.*` | Kích thước/đuôi ảnh, tên class hợp lệ, loại shape cho phép theo class, color map `<meta>`. | Đã triển khai |
| BBox ngoài ảnh / tọa độ (`FR-01`) | `bbox_bounds` | Box tràn ảnh, kích thước/tọa độ sai (`NaN`/đảo ngược). | Đã triển khai |
| BBox quá nhỏ (`FR-02`) | `bbox_tiny` | Box quá nhỏ và nhiễu click chuột (`<= 2 px`), có `per_class_overrides`. | Đã triển khai |
| BBox trùng cùng class (`FR-03`) | `bbox_duplicate` | Tổ hợp IoU + lệch tâm + tỷ lệ diện tích; xét `track_id`, hạ cấp `WARNING` khi `occluded=True`. | Đã triển khai |
| Thuộc tính & chéo `truncated` (`FR-04`) | `required_attributes` | Thiếu/sai thuộc tính bắt buộc, nhất quán `truncated` khi chạm biên `<= 2 px`. | Đã triển khai |
| Hợp lệ Polygon & Polyline (`FR-05`) | `polygon_validity`, `polyline_validity` | Tự giao cắt (bowtie-safe + repair preview), tràn biên, đỉnh lặp, độ dài/jump lane polyline; rời rạc hóa Bezier `'C'`. | Đã triển khai |
| Lệch Mask ↔ BBox (`FR-06`) | `mask_bbox_alignment` | Tiêu chí kép IoU + lệch cạnh pixel giữa mask/polygon và BBox (phân biệt vật nhỏ `<= 1024 px²` vs vật lớn). | Đã triển khai |
| Semantic Segmentation (`FR-07`) | `semantic_seg_rules` | Chồng lấn class theo `z_order` (`respect_z_order: true`), tỷ lệ pixel chưa gán nhãn, trùng instance, color map. | Đã triển khai |
| Thống kê liên job (`FR-11`) | `job_stats` | Z-score số lượng theo class, drift diện tích, lệch tỷ lệ thuộc tính giữa các job. | *P2 — Đang thảo luận* |

### Ngưỡng mặc định (từ `configs/qc_config.yaml`)

- **BBox bounds:** dung sai `1.0` px; cảnh báo chạm biên trong `2.0` px.
- **BBox tiny:** tối thiểu `8.0 × 8.0` px, diện tích `64.0 px²`; nhiễu cứng `≤ 2.0` px. Override: `traffic light` `4.0 × 6.0` / `24.0 px²`, `traffic sign` `5.0 × 5.0` / `25.0 px²`.
- **BBox trùng:** IoU ERROR `≥ 0.90`, WARNING `≥ 0.75`; tỷ lệ lệch tâm `≤ 0.10`; tỷ lệ diện tích `≥ 0.80`.
- **Polygon:** mẫu Bezier `8` đoạn; dung sai biên `1.0` px; diện tích tối thiểu `16.0 px²` (chỉ kiểm tra sau `make_valid`).
- **Polyline:** độ dài tối thiểu `5.0` px; tỷ lệ jump đoạn bất thường `0.60`.
- **Mask ↔ BBox:** IoU ERROR `< 0.70`, WARNING `< 0.85`; lệch cạnh ERROR `> 12.0` px, WARNING `> 5.0` px; vật nhỏ `≤ 1024 px²` chỉ báo khi đồng thời lệch `> 3.0` px.
- **Semantic Seg:** `respect_z_order: true`; chồng lấn khác class `> 25.0 px²` → ERROR; pixel chưa gán nhãn `> 0.05` → WARNING.
- **Gate:** tỷ lệ frame có WARNING chưa duyệt `≥ 0.10` → `HOLD`.

---

## 5. Hợp đồng báo cáo lỗi (Error Contract)

Báo cáo xuất ra `errors.csv` và `errors.json`. Mỗi bản ghi (`ErrorRecord`) gồm:

| Trường | Ý nghĩa |
| :--- | :--- |
| `frame_id` | ID khung hình chứa lỗi. |
| `annotation_id` | ID đối tượng lỗi (hoặc `"FRAME"` nếu lỗi cấp khung hình). |
| `class_name` | Tên class gốc đúng như file annotation. |
| `error_type` | Mã lỗi chuẩn (xem Mục 5 trong [PROJECT_REQUIREMENTS.md](./PROJECT_REQUIREMENTS.md)). |
| `severity` | `ERROR` hoặc `WARNING`. |
| `qc_category` | Nhóm lỗi: `Taxonomy` · `Geometry` · `Attributes` · `Instance_Overlap` · `Consistency`. |
| `guideline_ref` | Điều khoản guideline bị vi phạm. |
| `message` | Mô tả chi tiết kèm giá trị đo được. |
| `location` | `{"bbox": [...], "mask_bbox": [...], "point": [x, y]}`. |
| `related_annotation_id` | ID đối tượng thứ 2 (lỗi trùng lặp / chồng lấn). |
| `cvat_issue_type` | Gợi ý nhóm Issue Cohort 5A (`ATTRIBUTE_CHECK`, `UNCERTAIN_*`, `LOW_VISIBILITY`) — **chỉ gắn cho `WARNING` cần người phán đoán** (`null` với `ERROR`). |
| `metrics` | Số liệu đo kèm theo (IoU, diện tích, độ lệch cạnh…). |

Ví dụ bản ghi JSON:

```json
{
  "frame_id": "A02_b3c26aff-63a0d7d6.jpg",
  "annotation_id": "A02_b3c26aff-63a0d7d6.jpg::shape_0",
  "class_name": "car",
  "error_type": "BBOX_OUT_OF_BOUNDS",
  "severity": "ERROR",
  "qc_category": "Geometry",
  "message": "BBox vượt khung ảnh W=1280 (x_max=1315.0 px). Độ tràn: 35.0 px.",
  "location": { "bbox": [1080.0, 380.0, 1315.0, 530.0] },
  "guideline_ref": "BBox Guideline V1 §Bounds",
  "cvat_issue_type": null,
  "related_annotation_id": null,
  "metrics": { "overshoot_px": 35.0 }
}
```

---

## 6. Cấu trúc Repository

```text
T022/
├── PROJECT_CONTEXT.md              # Ngữ cảnh nhanh & quy tắc kỹ thuật cốt lõi
├── PROJECT_REQUIREMENTS.md         # Đặc tả nguồn chuẩn (FR-00 … FR-11, NFR, Pilot, Rủi ro)
├── PROJECT_REQUIREMENTS.html       # Bản HTML trực quan của Đặc tả yêu cầu
├── PRODUCT.md                      # Hồ sơ sản phẩm (Users, Purpose, Operating Context)
├── DESIGN.md                       # Hệ thống thiết kế UI (Cartographic Survey Plate)
├── README.md                       # Hướng dẫn cài đặt, chạy Web App, CLI & Kiểm thử
├── requirements.txt                # Danh sách thư viện Python
├── Dockerfile / render.yaml        # Đóng gói & triển khai chế độ ORCA_UPLOAD_ONLY=1
├── configs/
│   └── qc_config.yaml              # 3 profile, color map, toàn bộ ngưỡng QC
├── src/
│   └── qc_engine/
│       ├── models.py               # FrameRecord, AnnotationRecord, ErrorRecord
│       ├── config.py               # Bộ nạp & kiểm tra cấu hình YAML
│       ├── parsers/                # cvat_xml_parser.py, bdd100k_parser.py, normalizer.py
│       ├── rules/                  # taxonomy, bbox, attribute, polygon, mask_bbox, semseg
│       ├── engine.py               # Bộ điều phối chạy rule & đánh giá Gate
│       ├── reporter.py             # errors.csv / errors.json + thống kê
│       ├── visualizer.py           # Overlay OpenCV (chạy headless được)
│       └── cli.py                  # Giao diện dòng lệnh một bước
├── app/
│   ├── orca_server.py              # FastAPI backend, presets API & path sandboxing
│   ├── web/                        # Auto-QC Web App (index.html, app.js, styles.css)
│   └── streamlit_app.py            # Giao diện Streamlit dự phòng
├── scripts/
│   ├── run_demo.py                 # Khởi chạy Web App 1 lệnh (http://127.0.0.1:8000)
│   └── create_demo_sample.py       # Tạo mẫu demo tích hợp
├── private/
│   └── mentor_test/                # Bộ UAT độc lập 3 Profile + HUONG_DAN_MENTOR_TEST.md
├── tests/                          # 12 bộ test Pytest (unit, API, UI assets, real scenarios)
└── docs/
    ├── DEMO_SCRIPT_4MIN.md         # Kịch bản thuyết trình Demo Day 4 phút
    ├── DEMO_GUIDE.md               # Hướng dẫn demo chi tiết
    ├── UI_CHANGELOG.md             # Ghi chép thay đổi giao diện UI
    └── plans/                      # Kế hoạch triển khai theo từng giai đoạn
```

---

## 7. Cài đặt

### Yêu cầu
- Python `>= 3.10` (khuyến nghị `3.11` / `3.12`)
- Thư viện trong [requirements.txt](./requirements.txt): `numpy>=1.26`, `opencv-python-headless>=4.9`, `shapely>=2.1`, `pillow>=10.0`, `pandas>=2.2`, `pyyaml>=6.0`, `fastapi>=0.110`, `uvicorn>=0.30`, `python-multipart>=0.0.9`, `httpx>=0.27`, `streamlit>=1.35`, `pytest>=8.0`.

### Cài đặt môi trường

```bash
# Tạo môi trường ảo (Linux / macOS)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

```powershell
# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 8. Chạy Auto-QC

### Cách 1: Auto-QC Web App (Khuyến nghị)

```bash
python scripts/run_demo.py
```

Server khởi chạy tại `http://127.0.0.1:8000` (tùy chọn `--port <cổng>` hoặc `--no-browser`). Giao diện hỗ trợ:
- **1-click Presets** (chạy ngay Demo Sample hoặc 3 gói Mentor Test A/B/C không cần gõ đường dẫn).
- **Gate Verdict Plate** (`REWORK` / `HOLD` / `RELEASE`) + 4 chỉ số Telemetry + biểu đồ `By Rule` / `By Class` bấm drilldown trực tiếp.
- **Inspect Workbench:** ảnh overlay `1280 × 720` trên sân khấu tối, pan/zoom/`Fit` (double-click ảnh hoặc nút `Fit` để xem ở 100% kích thước gốc), **Frame Loupe**, **Spatial Map**, **Repair Preview** (Read-Only), nút **Copy** nội dung CVAT Issue.
- **Warning Sign-off:** duyệt đơn lẻ hoặc hàng loạt (`Acknowledge` / `Undo`), lưu tại `reports/reviewed_warnings.json` mà không sửa file nguồn.
- **Song ngữ VN/EN**, chế độ **Light / OLED Dark**, và tải báo cáo **Export CSV / Export JSON**.

### Cách 2: Dòng lệnh CLI (Headless)

```bash
export PYTHONPATH=src   # Windows PowerShell: $env:PYTHONPATH = "src"

python -m qc_engine.cli \
  --input <file_annotation> \
  --images <thu_muc_anh> \
  --format <cvat_xml|bdd100k> \
  --profile <cvat_bbox_polygon_polyline|cvat_semantic_seg|bdd100k> \
  --config configs/qc_config.yaml \
  --out reports/
# (Thêm --ins-seg-dir <thu_muc_ins_seg> khi chạy Profile C BDD100K)
```

### Mã thoát QC Gate

| Mã thoát | Quyết định | Điều kiện |
| :---: | :--- | :--- |
| `0` | `RELEASE` | `0 ERROR` và tỷ lệ frame có `WARNING` chưa duyệt `< warn_ratio_hold` (`10%`). |
| `10` | `HOLD` | `0 ERROR` nhưng tỷ lệ frame có `WARNING` chưa duyệt `≥ 10%`. |
| `20` | `REWORK` | Còn ít nhất `1 ERROR`. |
| `1` | `RUNTIME_ERROR` | Sai tham số hoặc không đọc được file đầu vào. |

### Cách 3: Giao diện Streamlit (Dự phòng)

```bash
streamlit run app/streamlit_app.py
```

---

## 9. Kiểm thử & Đánh giá Pilot

### Chạy Test Suite & UAT độc lập

```bash
pytest
```

Bộ test gồm 12 file kiểm thử parser, toàn bộ rule BBox/Attribute/Polygon/Mask–BBox/SemSeg, visualizer, FastAPI server/sandbox, UI assets và 6 kịch bản dữ liệu thật (`tests/test_real_scenarios.py`). Bộ kiểm thử UAT độc lập cho Mentor nằm tại [private/mentor_test/HUONG_DAN_MENTOR_TEST.md](./private/mentor_test/HUONG_DAN_MENTOR_TEST.md).

### Giao thức Pilot chống thiên lệch

Pilot tách riêng **Tập hiệu chỉnh (Calibration Set)** và **Tập đo mù (Blind Test Set)** (`MANIFEST.csv`, do thành viên không tham gia chỉnh ngưỡng giữ), đo đủ 6 chỉ số:
1. **Recall** (`≥ 95%` trên lỗi quy tắc/hình học, báo riêng từng `error_type`).
2. **Precision** (`≥ 90%` với `ERROR`, `≥ 80%` tính cả `WARNING`, kèm số FP trên ca âm khó & job thật).
3. **Thời gian QC** (giảm `≥ 5 lần`, đo 2 lượt chéo người).
4. **Số vòng `rejected` / job** (so với baseline thực tế từ CVAT `cohort-5a`).
5. **Độ phủ lỗi thật (Real Defect Coverage):** `%` Issue Reviewer đã mở thật trên CVAT mà AutoQC bắt được trước.
6. **Tốc độ xử lý:** `100` ảnh `< 10 giây` trên CPU laptop thường.

Quy trình chọn và chạy Pilot BDD100K 300 ảnh, form log Manual/Auto-QC, Ground Truth cross-review và lệnh sinh báo cáo nằm ở [docs/BDD100K_PILOT_RUNBOOK.md](./docs/BDD100K_PILOT_RUNBOOK.md).

---

## 10. Tài liệu dự án

- [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) — Ngữ cảnh nhanh & quy tắc cốt lõi.
- [PROJECT_REQUIREMENTS.md](./PROJECT_REQUIREMENTS.md) & [PROJECT_REQUIREMENTS.html](./PROJECT_REQUIREMENTS.html) — Đặc tả chức năng/phi chức năng đầy đủ.
- [PRODUCT.md](./PRODUCT.md) — Hồ sơ sản phẩm & đối tượng người dùng.
- [DESIGN.md](./DESIGN.md) & [docs/UI_CHANGELOG.md](./docs/UI_CHANGELOG.md) — Hệ thống thiết kế UI & ghi chép thay đổi giao diện.
- [docs/DEMO_SCRIPT_4MIN.md](./docs/DEMO_SCRIPT_4MIN.md) — Kịch bản thuyết trình Demo Day 4 phút.
- [docs/BDD100K_PILOT_CHECKLIST.md](./docs/BDD100K_PILOT_CHECKLIST.md) — Checklist chạy Pilot BDD100K, đối sánh QC và chốt Ground Truth.
- [docs/BDD100K_PILOT_RUNBOOK.md](./docs/BDD100K_PILOT_RUNBOOK.md) — Cài môi trường, chọn 300 ảnh và sinh báo cáo.
- [private/mentor_test/HUONG_DAN_MENTOR_TEST.md](./private/mentor_test/HUONG_DAN_MENTOR_TEST.md) — Tài liệu kiểm thử UAT độc lập cho Mentor.


## Current deployment note

The current production path is FastAPI `app/orca_server.py` serving `app/web/`, configured by `render.yaml`. The former Streamlit fallback and Dockerfile are no longer part of the deployment.
