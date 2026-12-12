# Tóm tắt Thay đổi Đặc tả Yêu cầu (`PROJECT_REQUIREMENTS`)

> **Phạm vi đối chiếu:** `bb21e70` (bản đặc tả khởi tạo) → `4b4b72d` (bản đồng bộ với mã nguồn thực tế, [PRODUCT.md](../PRODUCT.md), [DESIGN.md](../DESIGN.md) và góp ý Mentor)  
> **File áp dụng:** [PROJECT_REQUIREMENTS.md](../PROJECT_REQUIREMENTS.md) và [PROJECT_REQUIREMENTS.html](../PROJECT_REQUIREMENTS.html)

---

## 1. Bảng đối chiếu Trước vs. Sau

| Mục | Bản cũ (`bb21e70`) | Bản mới (`4b4b72d`) |
| :--- | :--- | :--- |
| **Header & Liên kết** | Trỏ link tuyệt đối ổ Windows cũ (`file:///h:/Projects/BuildPhase/...`), chưa có định danh nhóm `T022`. | Chuẩn hóa tên nhóm **`T022`**, thay toàn bộ bằng đường dẫn tương đối tới `PRODUCT.md`, `DESIGN.md`, `huong-di-t022-auto-qc.html`, `docs/DEMO_SCRIPT_4MIN.md`, `private/mentor_test/HUONG_DAN_MENTOR_TEST.md`. |
| **§1.1–1.2 Pain Point & Mục tiêu** | Mục tiêu chung chung là "AutoQC" phục vụ nhiều vai. | Chốt sắc nét **1 vai chính (Annotator trước khi bấm *Finish the job*)** và nỗi đau cụ thể (lỗi kỹ thuật "vô hình bằng mắt thường" gây vòng `rejected` ping-pong). |
| **§1.3–1.4 Phạm vi & Ưu tiên** | Làm dàn trải cả 3 định dạng (`CVAT`, `COCO`, `BDD100K`), đẩy UI Streamlit xuống `P1` ở Tuần 3. | Áp chiến lược **Luồng chủ lực** (`CVAT XML` + `cvat_bbox_polygon_polyline` E2E + UI sớm từ cuối Tuần 1); đánh dấu rõ **`COCO 1.0`** và backend **`FR-11` (`job_stats.py`)** ở trạng thái **`P2 — Đang thảo luận`**. |
| **§2.3 Định dạng Parser** | Liệt kê ngang hàng cả 3 parser, chưa ghi rõ trích màu `<meta>`. | Gắn trạng thái rõ ràng (`CVAT XML 1.1` & `BDD100K`: **Đã triển khai**, `COCO 1.0`: **P2**); bổ sung trích xuất `<color>` từ `<meta>` vào `color_hex`. |
| **§3 Kiến trúc hệ thống** | Sơ đồ Mermaid dùng thẻ `<br/>` thô, chỉ có Streamlit, chưa có lối ra `HOLD`. | Chuyển sang `\n` sạch trong Mermaid; bổ sung **Auto-QC Web App (FastAPI + `app/web/`)**, **Path Sandboxing**, `reports/reviewed_warnings.json` và nhánh `FR-11` (P2). |
| **§4.1 `ErrorRecord`** | Thiếu `qc_category` và `guideline_ref`; gắn `cvat_issue_type` cho cả `ERROR`. | Đồng bộ khớp `src/qc_engine/models.py`: thêm `qc_category` (`Taxonomy`/`Geometry`/`Attributes`/`Instance_Overlap`/`Consistency`) và `guideline_ref`; quy định `cvat_issue_type` **chỉ gắn cho `WARNING` cần người phán đoán** (`None` với `ERROR`). |
| **§4.2 `qc_config.yaml`** | Thiếu `respect_z_order` và khối `job_stats` (lệch với file config thật). | Đồng bộ 100% với `configs/qc_config.yaml`, bổ sung `semantic_seg_rules.respect_z_order: true` và khối `job_stats`. |
| **§5 `FR-00` → `FR-07`** | Chưa tách `qc_category` / `guideline_ref`; `FR-07` chưa xử lý `z_order`. | Gắn đủ `qc_category` & `guideline_ref` cho từng rule; bổ sung rasterize theo `z_order` ở `FR-07` để tránh báo giả chồng lấn polygon CVAT. |
| **§5 `FR-08` & `FR-09`** | Chưa có lối ra cho cổng `HOLD`, thiếu cờ `--ins-seg-dir`. | Bổ sung `qc_category`, `guideline_ref` vào schema CSV/JSON; định nghĩa luồng `reports/reviewed_warnings.json` để thoát `HOLD → RELEASE` (Read-Only); thêm cờ `--ins-seg-dir` cho CLI BDD100K. |
| **§5 `FR-10` (Giao diện Web)** | Chỉ mô tả giao diện **Streamlit**. | Cập nhật theo **Auto-QC Web App** thực tế (`app/orca_server.py` + `app/web/`, thiết kế *Cartographic Survey Plate* trong `DESIGN.md`, 1-click Presets, Spatial Map, Frame Loupe, Bulk Sign-off, song ngữ VN/EN, Light/Dark, Path Sandboxing `403`, `ORCA_UPLOAD_ONLY=1`); giữ Streamlit là bản dự phòng. |
| **§5 `FR-11` (Cross-Job Stats)** | Tiêu đề mục 5 ghi `(FR-01 đến FR-11)` nhưng **thiếu hẳn nội dung `FR-11`**. | Bổ sung đầy đủ đặc tả `FR-11` (`JOB_STAT_OUTLIER`, `qc_category="Consistency"`) kèm ghi chú trạng thái **P2 — Đang thảo luận** (đã có config & tab UI, chưa có `job_stats.py`). |
| **§6 NFRs & §7.1 Repo Tree** | Thiếu yêu cầu Sandbox; cây thư mục cũ (`BuildPhase/`, chỉ có `streamlit_app.py`). | Bổ sung NFR **An toàn & Sandbox** (`403` ngoài `tests/fixtures/` & `private/`); cập nhật cây thư mục khớp 100% repo `T022/` (`orca_server.py`, `app/web/`, `scripts/run_demo.py`, `private/mentor_test/`, `Dockerfile`, `render.yaml`, `PRODUCT.md`, `DESIGN.md`, `UI_CHANGELOG.md`). |
| **§8.2 Pilot & §9.4 Demo** | Chưa tách tập chỉnh ngưỡng vs tập đo mù; chỉ có 5 chỉ số; chưa có kịch bản Demo. | Tách bắt buộc **Calibration Set vs Blind Test Set**, bổ sung chỉ số **Độ phủ lỗi thật (Real Defect Coverage)** & **Tốc độ xử lý**, thêm **§9.4 Kịch bản Demo 4 phút & 3 Điều cần tránh**. |
| **§10 Rủi ro & §11 Thư viện** | Chỉ có `R1..R6`; thiếu thư viện web FastAPI. | Bổ sung **`R7..R11`** (trùng tập Pilot, báo giả `z_order`, giật/lộ path trên Web, thiên lệch ground truth, câu hỏi giới hạn Rule-Based); thêm `fastapi`, `uvicorn`, `python-multipart`, `httpx` khớp `requirements.txt`. |
| **Bản HTML (`PROJECT_REQUIREMENTS.html`)** | Bản cũ chưa đồng bộ, dính typo `liệtLuồng xử lý`. | Tái xuất sạch từ bản `.md` mới, sửa typo, bổ sung hỗ trợ render trực tiếp sơ đồ **Mermaid** cùng KaTeX & sidebar mục lục. |

---

## 2. Các hạng mục mở chờ nhóm chốt thêm

- **Parser `COCO 1.0` (`P2`):** Quyết định giữ để triển khai bổ sung hay đưa hẳn vào *Future Work (sau MVP)*.
- **Backend `FR-11` (`src/qc_engine/rules/job_stats.py`, `P2`):** Quyết định triển khai nối với tab `Consistency` trên UI hay để ở giai đoạn sau MVP.
