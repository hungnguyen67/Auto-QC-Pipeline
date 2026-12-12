# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary users (Người dùng chính):**
  - **QC Reviewer (`/?role=QC`):** Chạy quét Auto-QC cho batch (CVAT XML / BDD100K / UAT presets), soi lỗi chi tiết trên overlay `1280 × 720`, duyệt `WARNING` hợp lệ và chuyển các ca khó (`ASK_LEAD` / `ASK_MODELING` / `SELF_FIX`) lên hộp thư ca khó.
  - **Annotator (`/?role=Annotation`):** Làm việc trên **CVAT (`cohort-5a`)**, theo dõi các lỗi được gán sửa và phán quyết từ Lead trong **Fix & Feedback Workbench**, lấy tọa độ lỗi + CVAT Issue payload để sửa tay trên CVAT và kiểm tra kết nối máy chủ CVAT cục bộ trước khi bấm *Finish the job*.
- **Secondary users (Người dùng phụ):** **Team Lead / Modeling (`/?role=Lead`)** và **Mentor** thực hiện chốt phán quyết (`VALID` / `INVALID` / `NEEDS_CHANGE`) cho các ca khó dựa trên tiền lệ (**Precedents Rulebook**), theo dõi chỉ số quy trình (`Self-Fix Rate`, `Open/Ruled`), quản lý tài liệu QC Guideline (`.docx`/`.pdf`/`.md`) và chạy nghiệm thu **UAT presets** tại `private/mentor_test/`.

## Product Purpose

**T022 Auto-QC** là ứng dụng web kiểm soát chất lượng tiền nộp (**pre-submission Auto-QC**) hoạt động cục bộ theo hướng **Rule-Based** (`app/web/` chạy qua FastAPI `app/orca_server.py`) dành cho nhãn **2D Bounding Box & Segmentation** (**CVAT XML 1.1** và **BDD100K** + `10K ins_seg`). Sản phẩm loại bỏ các vòng trả job (`rejected`) không đáng có do những lỗi kỹ thuật rất dễ bị sót khi soi bằng mắt thường (BBox tràn biên, nhiễu click chuột quá nhỏ, BBox trùng cùng class, thiếu required attributes, polygon tự cắt dạng bowtie, mask–box misaligned, chồng lấn class hoặc hở pixel trong Semantic Segmentation), giúp Reviewer tập trung hoàn toàn vào việc kiểm tra ngữ nghĩa.

Tiêu chí thành công: Annotator có thể quét cả batch trong vài giây, nhảy thẳng tới từng lỗi kèm **visual overlay** và **CVAT Issue payload** có thể copy ngay, xác nhận (`Acknowledge`) các `WARNING` hợp lệ mà không làm thay đổi dữ liệu gốc, và đạt trạng thái **`RELEASE`** rõ ràng trước khi nộp job.

## Positioning

**"Máy kiểm quy tắc, người kiểm ý nghĩa" (Machines check rules, humans check meaning):** công cụ **pre-flight verification** dạng Rule-Based, **deterministic**, tái lập 100% và **Read-Only** tuyệt đối, thiết kế bám sát vòng đời job của **CVAT `cohort-5a`** và bộ guideline **BDD100K** — không huấn luyện AI model mới trong phạm vi MVP và không bao giờ ghi đè file annotation gốc.

## Operating Context

- **Môi trường vận hành:** Web app **desktop-first** (`http://127.0.0.1:8000`, khởi chạy bằng 1 lệnh `python scripts/run_demo.py`), mở song song với CVAT trên màn hình desktop để soi ảnh đường phố độ phân giải `1280 × 720` có mật độ dày đặc BBox, polygon, polyline và mask.
- **Workflow chuẩn 3 vai trò (Start-to-Finish):**
  1. **Landing & Chọn vai trò (`/`):** Mở trang giới thiệu Split-Stage để vào đúng bàn làm việc (`/?role=QC`, `/?role=Annotation`, hoặc `/?role=Lead`).
  2. **Quét & Soi lỗi (`/?role=QC`):** Mở `Bộ dữ liệu & Presets` trong ngăn kéo Cấu hình (`#sidebar`) để tải file CVAT XML/BDD100K/ZIP hoặc chọn **BDD100K Pilot / Mentor Preset** (xem trước profile & định dạng trước khi bấm `Tải Preset`) → theo dõi thanh tiến trình trực tiếp có nút **`Hủy`** (`#scan-progress-bar`) → xem quyết định **Release Gate** (`REWORK` / `HOLD` / `RELEASE`), **Chronometer Health Band** và bảng phân loại Rule / Class → bấm frame trong **Frame QC Strip** để mở cửa sổ nổi **Frame Quick-Peek** (lọc, sắp xếp 5 chế độ, xem ảnh overlay) → nhảy vào **Inspect Workbench** (`1280 × 720`, zoom/`Fit`, **repair preview**, **Copy** CVAT Issue payload) → chuyển sang **Sign-off & Cases** để **Acknowledge** `WARNING` hợp lệ (`reports/reviewed_warnings.json`) hoặc chuyển ca khó (`POST /api/cases`).
  3. **Phán quyết & Tích lũy Tiền lệ (`/?role=Lead`):** Lead mở **Adjudication Inbox** (hỗ trợ nút **`Tải ca mẫu demo`** khi hộp thư trống), đối chiếu **Tiền lệ tương tự** (`/api/precedents`), trao đổi trực tiếp trên luồng tin nhắn và chốt phán quyết `VALID` / `INVALID` / `NEEDS_CHANGE` (`POST /api/cases/{id}/ruling`). Mọi phán quyết tự động lưu vào **Precedents Rulebook**; Lead đồng thời theo dõi **Process Metrics** và tải/xem trước **QC Guideline** (`.docx`/`.pdf`/`.md`).
  4. **Sửa nhãn & Đóng vòng Read-Only (`/?role=Annotator` → CVAT → `/?role=QC`):** Annotator xem danh sách `SELF_FIX` & ca đã chốt từ Lead trong **Fix & Feedback Inbox**, đọc tọa độ trên **CVAT Fix Coordinates**, bấm **Sao chép CVAT Issue Payload** hoặc **Hướng dẫn sửa CVAT (Hermes)**; đồng thời có thể mở **Tab 2: Kết nối CVAT** (`http://127.0.0.1:8080`) để xem danh sách Jobs CVAT cục bộ (`/api/cvat/jobs`), chạy **Quét thử Auto-QC** Read-Only ngay trên từng Job (`/api/cvat/pull`) và bấm **Mở trên CVAT / Mở frame** để sửa tay trên CVAT rồi phản hồi cho QC quét lại đến khi đạt **`RELEASE`**.
- **Ngôn ngữ giao diện:** Hỗ trợ song ngữ Tiếng Việt / Tiếng Anh kỹ thuật (giữ nguyên các thuật ngữ QC/CVAT chuẩn như `error_type`, `severity`, `Gate`, `frame_id`, `annotation_id`).

## Capabilities and Constraints

- **Giao diện web chính thức:** `app/web/` (`index.html`, `app.js`, `role-workspaces.js`, `styles.css`, `landing.*`) kết nối FastAPI backend (`app/orca_server.py`) và lõi `src/qc_engine/` (bao gồm **Hermes In-App Copilot** Read-Only tại `src/qc_engine/hermes_copilot.py` hỗ trợ LLM trực tiếp qua biến môi trường `HERMES_LLM_BASE_URL`/`HERMES_MODEL`/`HERMES_API_KEY` hoặc `~/.hermes/config.yaml` kèm fallback tất định theo guideline & tiền lệ khi offline). Module `role-workspaces.js` chỉ tải theo yêu cầu ở `/?role=Lead` và `/?role=Annotation`.
- **Bất biến dữ liệu gốc (Strict Read-Only):** Tuyệt đối không chỉnh sửa ảnh hay file nhãn đầu vào, và không bao giờ upload ngược annotation lên CVAT (**Quy tắc #6 của `cohort-5a`**). Mọi thao tác duyệt `WARNING` được lưu riêng trong `reports/reviewed_warnings.json`.
- **Release Gate 3 trạng thái:**
  - `REWORK` (exit code `20`): còn `>= 1 ERROR` chặn nộp.
  - `HOLD` (exit code `10`): `0 ERROR` nhưng tỷ lệ frame có `WARNING` chưa duyệt `>= 10%` (`warn_ratio_hold`).
  - `RELEASE` (exit code `0`): đủ điều kiện bấm *Finish the job*.
- **Config-driven 100%:** Toàn bộ ngưỡng kiểm tra, 3 profile (`cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k`), `color_map_hex` và `required_attributes` đều đọc từ `configs/qc_config.yaml`.
- **Path Sandboxing:** API chỉ cho phép đọc thư mục nằm trong `tests/fixtures/` và `private/`; hỗ trợ chế độ triển khai `ORCA_UPLOAD_ONLY=1` để khóa hoàn toàn đường dẫn phía server.

## Evidence on Hand

- **Bộ dữ liệu UAT độc lập cho Mentor:** `private/mentor_test/` (9 ảnh thật `1280 × 720` phủ đủ 3 Profile, kèm bảng ground-truth `MANIFEST_BAO_CAO.csv` và tài liệu kiểm thử chuẩn `HUONG_DAN_MENTOR_TEST.md`).
- **Mẫu demo tích hợp:** `tests/fixtures/demo_sample/`.
- **Kịch bản Demo Day 4 phút:** `docs/DEMO_SCRIPT_4MIN.md`.
- **Bộ kiểm thử tự động:** `tests/` (unit test, API test, UI asset test và E2E real-scenario tests).

## Product Principles

1. **Read-Only by default:** Mọi thao tác kiểm tra, xem trước bản sửa (`repair preview`) và duyệt cảnh báo (`Warning Sign-off`) không bao giờ làm thay đổi dữ liệu gốc.
2. **Evidence over ambiguity:** Mỗi lỗi phát hiện đều truy vết trực tiếp đến `frame_id`, `annotation_id`, mã lỗi (`error_type`), mức độ (`severity`), thông số đo (`metrics`) và vùng hiển thị trên overlay.
3. **Zero false-alarm fatigue:** Tôn trọng ngưỡng riêng theo class (`per_class_overrides`), ngữ cảnh `occluded` / `z_order` và tiêu chí kép cho vật nhỏ vs vật lớn để Annotator tin tưởng mọi `ERROR` bị chặn.
4. **Fast desktop triage:** Giữ trạng thái Gate, danh sách lỗi và khung ảnh `1280 × 720` rõ ràng, dễ quét mắt để rà soát xong một batch chỉ trong vài phút.
