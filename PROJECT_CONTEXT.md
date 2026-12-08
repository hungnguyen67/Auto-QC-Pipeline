# Ngữ cảnh Dự án (Project Context) — T022 (`N2-04A`) Auto-QC cho BBox & Segmentation 2D

## Tổng quan
- **Đề tài & Nhóm:** Hệ thống kiểm soát chất lượng tiền nộp (**Pre-submission Auto-QC**) dạng Rule-Based cho Bounding Box & Segmentation 2D — **Nhóm `T022`**, **Mã đề `N2-04A`**.
- **Người dùng chính & Pain Point:** **Annotator** trên CVAT (`cohort-5a`) ngay trước khi bấm *Finish the job* — cần quét nhanh tại máy để tự chặn lỗi kỹ thuật/hình học vô hình bằng mắt thường, cắt vòng `rejected` tốn công qua Reviewer & Lead (xem chi tiết tại [PRODUCT.md](./PRODUCT.md)).
- **Tài liệu chuẩn trong repository:**
  - [PROJECT_REQUIREMENTS.md](./PROJECT_REQUIREMENTS.md) & [PROJECT_REQUIREMENTS.html](./PROJECT_REQUIREMENTS.html) — Đặc tả yêu cầu nguồn chuẩn (`FR-00`…`FR-11`, NFR, kiến trúc, Pilot, rủi ro).
  - [PRODUCT.md](./PRODUCT.md) — Tóm tắt sự thật sản phẩm, vai người dùng và ràng buộc vận hành.
  - [DESIGN.md](./DESIGN.md) & [docs/UI_CHANGELOG.md](./docs/UI_CHANGELOG.md) — Hệ thống thiết kế *Cartographic Survey Plate* và lịch sử cập nhật UI.
  - [huong-di-t022-auto-qc.html](./huong-di-t022-auto-qc.html) — Định hướng & góp ý của Mentor cho nhóm `T022`.
  - [docs/DEMO_SCRIPT_4MIN.md](./docs/DEMO_SCRIPT_4MIN.md) — Kịch bản thuyết trình Demo Day 4 phút.
  - [private/mentor_test/HUONG_DAN_MENTOR_TEST.md](./private/mentor_test/HUONG_DAN_MENTOR_TEST.md) — Tài liệu kiểm thử độc lập (UAT `T022-UAT-001`) gồm 3 gói dữ liệu thật (`A01`–`A09`).
- **Tài liệu gốc (lưu trong NotebookLM nghiên cứu):** `N2-04A: CVAT & BDD100K 2D BBox & Segmentation AutoQC - Research & Requirements` (`f9965d39-14dd-4328-ab26-7e9fc7f28fcd`), bao gồm `Ke_hoach_3_tuan_N2-04A_QC_BBox_Segmentation.docx`, `BBox_Polygon_Polyline_Annotation_Guideline_V1.docx`, `Semantic_Segmentation_Annotation_Guideline_V1.docx`, `huong-dan-annotate-cvat-v2.pdf`.

## Kiến trúc, Giao diện & 3 Profile dữ liệu cốt lõi
- **Luồng hệ thống:**
  `Input (Read-Only) → Parser (CVAT XML 1.1 / BDD100K JSON + ins_seg) → Canonical Normalizer → Rule-Based QC Engine → Báo cáo CSV/JSON + 3-State Gate (REWORK / HOLD / RELEASE) → Auto-QC Web App (FastAPI + app/web/) & CLI`
- **3 Profile tách riêng trong [configs/qc_config.yaml](./configs/qc_config.yaml):**
  1. `cvat_bbox_polygon_polyline` *(luồng chủ lực)*: 10 BBox (`pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`), 2 Polygon (`area/direct`, `area/alternative`), 8 Polyline (`lane/*`); bắt buộc `occluded` & `truncated`.
  2. `cvat_semantic_seg`: 19 class (`road`…`bicycle`, dùng `person`, `traffic_light`, `traffic_sign`) kèm `color_map_hex` chuẩn; kiểm tra chồng lấn class có `respect_z_order: true`, bỏ sót pixel & trùng instance.
  3. `bdd100k`: `det_20` (10 class `person`, `motor`, `bike`…) + `poly2d` (có đường cong Bezier `'C'`) + `10K ins_seg` bitmask RGBA phục vụ luật `MASK_BBOX_MISALIGNED` (`FR-06`).
- **Trạng thái phạm vi đang thảo luận (`P2`):** Parser `COCO 1.0` và backend `FR-11` (`job_stats.py` — Cross-Job Consistency, đã có cấu hình trong `qc_config.yaml` và tab `Consistency` trên UI) đang được thảo luận phạm vi trước khi quyết định triển khai thêm hay chuyển sang sau MVP.
- **Công nghệ chính:** Python `>= 3.10`, FastAPI, Uvicorn, OpenCV headless, NumPy, Shapely `>= 2.1`, Pillow, Pandas, PyYAML, Pytest (kèm bản Streamlit dự phòng tại `app/streamlit_app.py`).

## Nguyên tắc kỹ thuật bắt buộc
- **Bất biến dữ liệu gốc (Strict Read-Only):** QC Engine chỉ đọc, tuyệt đối không chỉnh sửa ảnh/nhãn đầu vào và không upload ngược annotation lên CVAT `cohort-5a` (Quy tắc #6).
- **Cấu hình hóa 100%:** Mọi ngưỡng số, danh sách class, color map và thuộc tính bắt buộc đều đọc từ [configs/qc_config.yaml](./configs/qc_config.yaml).
- **Truy vết & Phân tách nhóm lỗi rõ ràng:** Mọi lỗi (`ErrorRecord`) đều có `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `qc_category` (`Taxonomy` | `Geometry` | `Attributes` | `Instance_Overlap` | `Consistency`), `guideline_ref`, `message`, `location`, `metrics`. Trường `cvat_issue_type` (`UNCERTAIN_*`, `ATTRIBUTE_CHECK`, `LOW_VISIBILITY`) **chỉ gắn cho `WARNING` cần người phán đoán** (để `None` với `ERROR` chắc chắn).
- **Lối ra cho cổng `HOLD`:** Các `WARNING` được xác nhận *"đã xem, giữ nguyên"* kèm lý do lưu tách biệt tại `reports/reviewed_warnings.json` theo khóa `(frame_id, annotation_id, error_type)` để cập nhật `warn_ratio` sang `RELEASE` mà không chạm dữ liệu gốc.
- **An toàn truy cập Web App:** API `/api/run` giới hạn đường dẫn trong `tests/fixtures/` và `private/` (trả `403` nếu vượt phạm vi); hỗ trợ biến môi trường `ORCA_UPLOAD_ONLY=1` khi triển khai công khai.
- **Kiểm thử bắt buộc:** Chạy `pytest` sau mỗi thay đổi mã nguồn; kiểm tra đồng thời ca dương (lỗi thật/giả lập) và ca âm khó (nhãn hợp lệ dễ báo giả); tách **Calibration Set** và **Blind Test Set** (`MANIFEST.csv`) khi đo Pilot.
- **Bẫy kỹ thuật cần nhớ:** Dịch tọa độ `(+left, +top)` cho CVAT XML `<mask>` RLE; rời rạc hóa Bezier `'C'` cho BDD100K; dùng `shapely.make_valid(method="structure", keep_collapsed=False)` thay cho `buffer(0)` và không kiểm tra `area == 0` trước khi sửa thử hình nơ (bowtie); rasterize theo `z_order` trước khi kiểm tra chồng lấn Semantic Segmentation (`FR-07`).


## Current deployment note

The current production path is FastAPI `app/orca_server.py` serving `app/web/`, configured by `render.yaml`. The former Streamlit fallback and Dockerfile are no longer part of the deployment.
