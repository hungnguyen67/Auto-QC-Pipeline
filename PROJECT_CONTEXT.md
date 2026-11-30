# Ngữ cảnh Dự án (Project Context) — N2-04A AutoQC cho BBox & Segmentation 2D

## Tổng quan
- **Đề tài**: Hệ thống QC tự động dạng Rule-Based cho Bounding Box & Segmentation 2D (**Mã đề `N2-04A`**).
- **Tài liệu gốc trong thư mục dự án**:
  - [Ke_hoach_3_tuan_N2-04A_QC_BBox_Segmentation.docx](file:///h:/Projects/BuildPhase/Ke_hoach_3_tuan_N2-04A_QC_BBox_Segmentation.docx) — Kế hoạch 3 tuần & 6 nhóm rule cốt lõi.
  - [BBox_Polygon_Polyline_Annotation_Guideline_V1.docx](file:///h:/Projects/BuildPhase/BBox_Polygon_Polyline_Annotation_Guideline_V1.docx) — Guideline CVAT Task 1 (20 class: 10 BBox, 2 Polygon `area/*`, 8 Polyline `lane/*`; thuộc tính `occluded`, `truncated`).
  - [Semantic_Segmentation_Annotation_Guideline_V1.docx](file:///h:/Projects/BuildPhase/Semantic_Segmentation_Annotation_Guideline_V1.docx) — Guideline CVAT Task 2 (19 class + bảng màu HEX/RGB; quy tắc không chồng lấn class, không bỏ sót pixel, instance overlap).
  - [huong-dan-annotate-cvat-v2.pdf](file:///h:/Projects/BuildPhase/huong-dan-annotate-cvat-v2.pdf) — Quy trình CVAT Cohort 5A (`org: cohort-5a`, Lead/Annotator/Reviewer, cấm Upload annotations vào job, báo lỗi bằng CVAT Issue).
- **Tài liệu Đặc tả đầy đủ (Nguồn chuẩn phát triển 3 tuần)**: [PROJECT_REQUIREMENTS.md](file:///h:/Projects/BuildPhase/PROJECT_REQUIREMENTS.md)
- **Notebook nghiên cứu (NotebookLM)**: `N2-04A: CVAT & BDD100K 2D BBox & Segmentation AutoQC - Research & Requirements` (`f9965d39-14dd-4328-ab26-7e9fc7f28fcd`).

## Kiến trúc & 3 Profile dữ liệu cốt lõi
- **Luồng hệ thống**: `Input (Read-Only) → Parser (CVAT XML 1.1 / COCO 1.0 / BDD100K) → Canonical Normalizer → Rule-Based QC Engine → Báo cáo CSV/JSON & Gate → Web Demo Streamlit`.
- **3 Profile bắt buộc tách riêng trong `configs/qc_config.yaml`**:
  1. `cvat_bbox_polygon_polyline`: 10 BBox (`pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`), 2 Polygon (`area/direct`, `area/alternative`), 8 Polyline (`lane/*`); bắt buộc `occluded` & `truncated`.
  2. `cvat_semantic_seg`: 19 class (`road`..`bicycle`, dùng `person`, `traffic_light`, `traffic_sign`) kèm Color Map chuẩn; kiểm tra chồng lấn class & bỏ sót pixel.
  3. `bdd100k`: `det_20` (10 class `person`, `motor`, `bike`...) + `poly2d` (có đường cong Bezier `'C'`) + `10K ins_seg` bitmask RGBA.
- **Công nghệ chính**: Python 3.10+, OpenCV, NumPy, Shapely ≥ 2.1, Pillow, Pandas, PyYAML, Streamlit, Pytest.

## Nguyên tắc kỹ thuật bắt buộc
- **Không sửa dữ liệu gốc**: QC Engine chỉ đọc, tuyệt đối không chỉnh sửa ảnh/nhãn đầu vào và không upload ngược annotation lên CVAT Cohort 5A.
- **Không ghi cứng ngưỡng / taxonomy**: Mọi ngưỡng số, danh sách class, color map và thuộc tính bắt buộc đọc từ `configs/qc_config.yaml`.
- **Truy vết đầy đủ**: Mọi lỗi phát hiện phải có `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `message`, `location` và gợi ý nhóm `cvat_issue_type`.
- **Kiểm thử bắt buộc**: Chạy `pytest` sau mỗi thay đổi mã nguồn; kiểm tra cả ca lỗi giả lập (dương) và ca hợp lệ khó (âm).
- **Bẫy kỹ thuật cần nhớ**: Dịch tọa độ `(+left, +top)` cho CVAT XML `<mask>` RLE; rời rạc hóa Bezier `'C'` cho BDD100K; dùng `shapely.make_valid(method="structure", keep_collapsed=False)` thay cho `buffer(0)` và không kiểm tra `area == 0` trước khi sửa thử hình nơ (bowtie).
