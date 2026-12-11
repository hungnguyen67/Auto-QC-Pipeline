# Đặc tả Chi tiết Màn hình Lead & Annotation — T022 Auto-QC

Tài liệu này tổng hợp chi tiết toàn bộ thay đổi giao diện, định nghĩa, chức năng, cách sử dụng của từng thành phần trên 2 không gian làm việc mới (**Lead** và **Annotation**), cùng **luồng vận hành cơ bản từ đầu đến cuối** trong hệ thống **T022 Auto-QC**.

> [!IMPORTANT]
> **Nguyên tắc cô lập tuyệt đối:** Toàn bộ nâng cấp dưới đây chỉ kích hoạt khi mở `/?role=Lead` hoặc `/?role=Annotation`. Luồng **QC (`/?role=QC`)**, **Landing Page (`/`)**, các API backend hiện có và nguyên tắc **Read-Only tuyệt đối (Cohort 5A — Rule #6)** được giữ nguyên 100%.

---

## 1. Tổng quan Thay đổi Màn hình & Kiến trúc

### 1.1 Trước và Sau khi nâng cấp

| Hạng mục | Trước nâng cấp | Sau nâng cấp (`Observatory Master–Detail Desk`) |
| :--- | :--- | :--- |
| **Màn hình Lead (`/?role=Lead`)** | Dùng chung khung QC nhưng bị ẩn hàng loạt panel, để lại vùng trống rời rạc, thiếu định hướng thao tác. | Không gian **3 tab chuyên biệt** trên Left Rail: **Hộp thư phán quyết (Master–Detail)**, **Sổ tiền lệ (Precedents Rulebook)** và **Guideline & Chỉ số**. |
| **Màn hình Annotation (`/?role=Annotation`)** | Dùng chung khung QC bị rút gọn, lẫn lộn giữa xem ca khó và kết nối CVAT. | Không gian **2 tab tinh gọn**: **Ca cần sửa & Phản hồi** (kèm thẻ tọa độ sửa nhanh + 1-click Copy CVAT Issue) và **Kết nối CVAT** (kèm hướng dẫn Read-Only Cohort 5A). |
| **Hiệu năng tải trang** | Nạp chung mã JS. | Tách module riêng [role-workspaces.js](file:///mnt/samsung/Project/aithucchien/T022/app/web/role-workspaces.js), **chỉ lazy-import** khi `role === "Lead"` hoặc `role === "Annotation"` (`0 KB` tải thêm trên `/?role=QC`). |
| **Trạng thái rỗng khi demo** | Hộp thư trống trơn nếu chưa có ca nào trong DB. | Tích hợp nút 1-click **`Tải ca mẫu demo`** tạo 3 ca mẫu thực tế (`ASK_LEAD`, `ASK_MODELING`, `SELF_FIX`) + 1 tiền lệ đã chốt qua API thật. |
| **Thẩm mỹ & Hỗ trợ sử dụng** | Chưa đồng bộ hoàn toàn giữa Dark/Light. | Đồng bộ 100% hệ **Observatory Coordinate Atlas** (Night Sky Dark & Daylight Observatory Vellum Light), song ngữ **VI / EN**, `0px` tràn ngang trên `1440×900`, `1024×768`, `390×844`, phím tắt mũi tên `↑`/`↓`, vùng chạm tối thiểu `44px`. |

### 1.2 Tệp mã nguồn liên quan
- Khung HTML phân tách vai trò: [index.html](file:///mnt/samsung/Project/aithucchien/T022/app/web/index.html#L412-L418) và [index.html](file:///mnt/samsung/Project/aithucchien/T022/app/web/index.html#L970-L1163)
- Logic tương tác & kết nối API cho Lead / Annotation: [role-workspaces.js](file:///mnt/samsung/Project/aithucchien/T022/app/web/role-workspaces.js)
- Hệ thống giao diện & responsive 100% token hóa: [styles.css](file:///mnt/samsung/Project/aithucchien/T022/app/web/styles.css#L197-L209) và [styles.css](file:///mnt/samsung/Project/aithucchien/T022/app/web/styles.css#L4804-L5511)
- API Backend hiện có (không đổi schema DB): [orca_server.py](file:///mnt/samsung/Project/aithucchien/T022/app/orca_server.py#L1415-L1752)

---

## 2. Màn hình Lead — Observatory Adjudication Desk (`/?role=Lead`)

Màn hình **Lead** được thiết kế cho **Team Lead / Modeling** để rà soát các ca khó chuyển lên từ QC hoặc Annotator, đối chiếu các tiền lệ đã chốt trước đó, ghi nhận phán quyết chính thức theo guideline và theo dõi chỉ số vận hành của nhóm.

### 2.1 Khung điều hướng Rail trái & Đầu trang (Shared Lead Frame)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Bộ chuyển vai trò (`Lead · Đổi vai trò`)** | Thanh Rail trái trên cùng | URL `/?role=...` | Cho phép chuyển nhanh giữa `Lead`, `QC`, `Annotation` hoặc quay lại Landing Page `/`. |
| **Thanh điều hướng 3 tab** | `#role-rail-nav` (`[data-role-tab]`) | Đếm trực tiếp từ `GET /api/cases`, `GET /api/precedents` | Chuyển đổi giữa 3 phân hệ: **(1) Hộp thư phán quyết** (huy hiệu số ca mở), **(2) Sổ tiền lệ (Precedents)** (huy hiệu số tiền lệ đã lưu), **(3) Guideline & Chỉ số** (`YAML` / `LIVE`). |
| **Khối tóm tắt `Adjudicate`** | `#role-rail-summary` (`#role-rail-word`, `#role-rail-sub`, `#role-rail-kv`) | Tổng hợp từ `/api/cases` & `/api/process-metrics` | Hiển thị khẩu hiệu trạng thái in nghiêng (`Adjudicate` màu hổ phách khi còn ca mở, xanh ngọc khi sạch ca) cùng 3 dòng số liệu nhanh: **Ca đang mở**, **Đã chốt phán quyết**, **Tỷ lệ tự sửa (%)**. |
| **Thanh tiện ích đáy Rail** | `#btn-lang-toggle`, `#btn-theme-toggle` | `localStorage` | Chuyển đổi tức thì ngôn ngữ **VI / EN** và giao diện **Night Sky (Tối) / Daylight Vellum (Sáng)**. |
| **Role Masthead** | `#role-masthead-title`, `#role-masthead-stamp`, `#btn-role-seed`, `#btn-role-refresh` | `POST /api/cases`, `POST /api/cases/{id}/ruling`, `GET /api/cases` | Tiêu đề **Hộp thư Phán quyết Lead**, tem đếm `N OPEN` / `SẠCH CA MỞ`, nút **`Tải ca mẫu demo`** (nạp 3 ca mở + 1 tiền lệ để kiểm thử ngay) và nút **`Làm mới`** đồng bộ lại toàn bộ dữ liệu từ server. |
| **Dải 4 ô KPI gia công** | `#role-kpi-band` (`.mini-stat` + `.kpi-spark`) | `GET /api/cases`, `GET /api/process-metrics` | Gồm 4 buồng số liệu kèm thanh spark meter: **(1) Ca đang mở** (tách rõ `N LEAD · M MOD`), **(2) Đã chốt phán quyết** (kèm `%` hoàn thành), **(3) Tỷ lệ tự sửa (`SELF_FIX`)**, **(4) Guideline áp dụng** (`v1.0` hoặc tên file vừa tải lên). |
| **Thanh trạng thái chân trang** | `.survey-footer` (`#status-profile`, `#status-sha`) | Trạng thái phiên làm việc | Hiển thị tóm tắt `role: Lead · cases: N`, `open: X · ruled: Y` và nhãn cố định `Chỉ đọc · Cục bộ`. |

### 2.2 Tab 1 — Hộp thư phán quyết (`#role-tab-inbox`, Bố cục Master–Detail)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Ô tìm kiếm ca khó** | `#role-case-search` (Cột trái `356px`) | Lọc client-side trên danh sách `cases` | Nhập `case_id`, `frame_id`, `error_type`, `class_name` hoặc từ khóa câu hỏi để thu hẹp danh sách ngay lập tức. |
| **4 nút lọc nhanh** | `#role-filter-pills` (`.role-fp`) | Trạng thái & luồng (`lane`) của ca | Lọc nhanh theo: **`Tất cả`**, **`Mở`**, **`Chốt`** (`RULED`), **`Lead`** (`ASK_LEAD`), có kèm số lượng trực tiếp trên từng nút. |
| **Danh sách hàng đợi ca** | `#role-case-queue` (`.role-case-row`) | `GET /api/cases` | Hiển thị từng ca với `case_id`, huy hiệu luồng/trạng thái (`ASK_LEAD`, `ASK_MODELING`, `SELF_FIX`, `RULED · VALID/INVALID/NEEDS_CHANGE`), mã lỗi (`error_type`), `frame_id` và `class_name`. Bấm chọn hoặc dùng phím mũi tên `↑`/`↓` để duyệt. |
| **Tiêu đề chi tiết ca & Nút Copy** | `#role-case-title`, `#role-case-lane-pill`, `#role-case-status-pill`, `#role-case-coords`, `#btn-role-copy-cvat` | Bản ghi ca đang chọn | Hiển thị `case_id · error_type`, tem luồng (`lane`), tem trạng thái (`OPEN` hoặc `RULED (DECISION)`), chuỗi tọa độ đầy đủ (`frame`, `ann_id`, `class`, `actor`) và nút **`Copy CVAT Issue`** sao chép nhanh mô tả chuẩn sang clipboard. |
| **Khung câu hỏi gốc** | `#role-case-question` (Cột giữa) | `case.question`, `case.opened_by` | Trình bày mô tả vấn đề và câu hỏi do QC/Annotator gửi lên khi mở ca. |
| **Luồng trao đổi ca khó** | `#role-thread-list`, `#role-thread-count` | `GET /api/cases/{id}/messages` | Hiển thị toàn bộ lịch sử tin nhắn theo thứ tự thời gian; tin nhắn của vai trò `Lead` được tô nền và viền hổ phách nổi bật để dễ phân biệt. |
| **Ô gửi phản hồi** | `#role-reply-form` (`#role-reply-input`, `#btn-role-reply-send`) | `POST /api/cases/{id}/messages` (`role: "Lead"`) | Nhập câu hỏi làm rõ hoặc hướng dẫn sửa nhãn rồi nhấn `Enter` / bấm **`Gửi`** để lưu vào luồng trao đổi. |
| **Khung Tiền lệ tương tự** | `#role-prec-inline-list`, `#role-prec-inline-count` (Cột phải trên) | `GET /api/precedents?error_type=&class_name=&limit=3` | Tự động tìm tối đa 3 phán quyết trước đó có cùng `error_type` / `class_name` ngay khi Lead chọn một ca, giúp đảm bảo tính nhất quán mà không phải rời khỏi màn hình. |
| **Khung Chốt phán quyết Lead** | `#role-lead-ruling-panel`, `#role-ruling-form` (`[data-role-dec]`), `#role-ruling-answer`, `#btn-role-submit-ruling`, `#role-ruled-banner` | `POST /api/cases/{id}/ruling` (`role: "Lead"`) | Cho phép chọn 1 trong 3 phán quyết: **`VALID`** (nhãn hiện tại hợp lệ), **`INVALID`** (nhãn sai, cần xóa/bỏ), hoặc **`NEEDS_CHANGE`** (cần chỉnh sửa hình học/thuộc tính); nhập giải thích theo guideline rồi bấm **`Chốt phán quyết`**. Sau khi chốt, form tự chuyển thành thẻ kết quả màu xanh `#role-ruled-banner` và tự lưu làm tiền lệ. |

### 2.3 Tab 2 — Sổ tiền lệ (`#role-tab-precedents`)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Thanh tìm kiếm & Lọc quyết định** | `#role-rulebook-search`, `#role-rulebook-filters` (`[data-rb-dec]`) | Hợp nhất `GET /api/precedents?limit=100` và các ca đã chốt | Tìm tiền lệ theo mã rule, tên class hoặc nội dung giải thích; lọc nhanh theo `Tất cả`, `VALID`, `INVALID`, `NEEDS_CHANGE`. |
| **Lưới thẻ Tiền lệ** | `#role-rulebook-list` (`.role-rulebook-card`) | Danh sách ca `RULED` | Mỗi thẻ hiển thị `case_id`, `error_type`, huy hiệu phán quyết, `class`, `frame`, người chốt và toàn văn giải thích theo guideline để cả nhóm tra cứu. |

### 2.4 Tab 3 — Guideline & Chỉ số (`#role-tab-guidelines`)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Bảng Chỉ số quy trình** | `#role-metrics-detail` (`.role-metric-row`, Cột trái) | `GET /api/process-metrics` | Hiển thị 5 chỉ số vận hành trực tiếp: **Tổng số ca ghi nhận**, **Ca đang mở (`OPEN`)**, **Ca đã chốt (`RULED`)**, **Tỷ lệ tự sửa (`SELF_FIX %`)** và **Tiền lệ đã tích lũy**. |
| **Quản lý QC Guideline** | `#btn-role-dl-tpl`, `#role-guideline-file`, `#role-guideline-status`, `#role-guideline-preview` (Cột phải) | `GET /api/guideline/template`, `POST /api/guideline/preview` | Cho phép tải xuống mẫu form guideline tiếng Việt (`.docx`) hoặc tải lên file guideline đã điền (`.docx` / `.pdf` / `.md`) để xem trước bảng cấu hình ngưỡng YAML được trích xuất. |

---

## 3. Màn hình Annotation — Fix & Feedback Workbench (`/?role=Annotation`)

Màn hình **Annotation** được thiết kế tối giản, tập trung hoàn toàn vào việc **nhận danh sách lỗi cần sửa, đọc chính xác tọa độ trên CVAT, xem phán quyết của Lead và phản hồi xác nhận** — tách biệt khỏi thao tác chạy quét batch QC (đặt tại `/?role=QC`).

### 3.1 Khung điều hướng Rail trái & Đầu trang (Shared Annotation Frame)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Thanh điều hướng 2 tab** | `#role-rail-nav` (`[data-role-tab]`) | `GET /api/cases`, trạng thái `/api/cvat/test` | Gồm 2 tab gọn nhẹ: **(1) Ca cần sửa & Phản hồi** (`inbox`, kèm số ca mở) và **(2) Kết nối CVAT** (`cvat`, kèm huy hiệu `OK` / `OFF` / `--`). |
| **Khối tóm tắt `Fix Queue`** | `#role-rail-summary` (`#role-rail-word`, `#role-rail-kv`) | Tổng hợp từ `GET /api/cases` | Hiển thị khẩu hiệu `Fix Queue` kèm phụ đề `N OPEN · READ-ONLY` và 3 chỉ số: **Lỗi tự sửa (`SELF_FIX`)**, **Chờ Lead / Model**, **Đã chốt**. |
| **Role Masthead** | `#role-masthead-title`, `#role-masthead-stamp`, `#btn-role-seed`, `#btn-role-refresh` | `GET /api/cases`, `POST /api/cases` | Tiêu đề **Bàn Sửa Nhãn & Phản Hồi (Annotation)**, tem trạng thái (`CVAT ONLINE` / `N OPEN` / `READY`), nút **`Tải ca mẫu demo`** và **`Làm mới`**. |
| **Dải 4 ô KPI sửa nhãn** | `#role-kpi-band` | `GET /api/cases`, trạng thái CVAT | Gồm 4 buồng số liệu: **(1) Lỗi tự sửa (`SELF_FIX`)**, **(2) Chờ Lead / Model (`ESCALATED`)**, **(3) Đã chốt / Sẵn sàng (`%`)**, **(4) Máy chủ CVAT (`IDLE` / `ONLINE` / `OFFLINE`)**. |

### 3.2 Tab 1 — Ca cần sửa & Phản hồi (`#role-tab-inbox`)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Hàng đợi ca & Bộ lọc `Fix`** | `#role-case-search`, `#role-filter-pills`, `#role-case-queue` | `GET /api/cases` | Tương tự hàng đợi Master–Detail của Lead, nhưng nút lọc thứ 4 được đổi thành **`Fix`** (lọc riêng các ca thuộc luồng `SELF_FIX` cần Annotator sửa trực tiếp trên CVAT). |
| **Luồng trao đổi & Ô phản hồi** | `#role-case-question`, `#role-thread-list`, `#role-reply-form` | `GET/POST /api/cases/{id}/messages` (`role: "Annotator"`) | Annotator đọc câu hỏi / chỉ dẫn từ QC & Lead và gửi tin nhắn xác nhận sau khi đã sửa xong nhãn trên CVAT (ví dụ: *"Đã cập nhật lại nhãn trên CVAT, nhờ QC quét lại."*). |
| **Khung Tiền lệ tương tự** | `#role-prec-inline-list` (Cột phải trên) | `GET /api/precedents` | Giúp Annotator tự tra cứu cách xử lý chuẩn đã được Lead chốt ở các ca trước đó để sửa đúng ngay lần đầu. |
| **Thẻ Tọa độ sửa nhanh trên CVAT** | `#role-ann-action-panel`, `#role-ann-coords-card`, `#btn-role-ann-copy`, `#btn-role-ann-open-cvat` (Cột phải dưới) | Bản ghi ca đang chọn | Thay thế hoàn toàn bảng chốt phán quyết Lead (ẩn trên Annotation). Hiển thị rõ 4 tọa độ định vị trên CVAT (**Frame**, **Annotation ID**, **Class**, **Rule**), tự động gắn thêm mục **Phán quyết Lead** nếu ca đã được chốt, kèm nút chính **`Sao chép CVAT Issue Payload`** và nút **`Kiểm tra kết nối CVAT`**. |

### 3.3 Tab 2 — Kết nối CVAT (`#role-tab-cvat`)

| Thành phần | Mã DOM / Vị trí | Dữ liệu / API gắn kết | Định nghĩa & Cách sử dụng |
| :--- | :--- | :--- | :--- |
| **Biểu mẫu kiểm tra máy chủ CVAT** | `#role-cvat-form` (`#role-cvat-url`, `#role-cvat-token`, `#btn-role-cvat-test`, `#role-cvat-badge`, `#role-cvat-status`) | `POST /api/cvat/test` (header `X-CVAT-Token` nếu có) | Nhập URL máy chủ CVAT cục bộ (mặc định `http://localhost:8080`) và API Token (tùy chọn), bấm **`Kiểm tra kết nối CVAT`** để xác nhận trạng thái `ONLINE` / `OFFLINE` và phiên bản CVAT; đồng thời cập nhật KPI trên Masthead và Rail. |
| **Bảng Quy trình Read-Only Cohort 5A** | Cột phải Tab 2 (`RULE #6`) | Tài liệu hướng dẫn tĩnh | Tóm tắt 4 bước sửa nhãn an toàn theo Quy tắc #6 của Cohort 5A, nhấn mạnh Auto-QC chỉ đọc và không bao giờ ghi đè file nhãn gốc hay đẩy ngược dữ liệu lên CVAT. |

---

## 4. Luồng Thao tác Cơ bản từ Đầu đến Cuối (Start-to-Finish Flow)

### 4.1 Sơ đồ Luồng Vận hành Liên vai trò

```mermaid
flowchart LR
  A["1. Landing Page (/)"] -->|"Chọn QC"| B["2. QC Desk (/?role=QC): Tải Preset / Upload & Quét"]
  B --> C["3. Xem Gate, Chronometer Dial, Quick-Peek & Soi lỗi"]
  C -->|"Lỗi rõ ràng"| G["6. Sửa nhãn thủ công trên CVAT (Read-Only)"]
  C -->|"Cần phản hồi / Ca khó"| D["4. Mở ca khó (POST /api/cases): SELF_FIX / ASK_LEAD / ASK_MODELING"]
  D -->|"ASK_LEAD / ASK_MODELING"| E["5a. Lead Desk (/?role=Lead): Xem tiền lệ + Chốt phán quyết"]
  E -->|"Lưu vào Sổ tiền lệ (RULED)"| F["5b. Annotation Desk (/?role=Annotation): Đọc tọa độ + Copy CVAT Issue + Phản hồi"]
  D -->|"SELF_FIX"| F
  F --> G
  G --> H["7. QC Quét lại -> Đạt cổng RELEASE (exit 0) -> Xuất CSV/JSON"]
```

### 4.2 Các bước vận hành chuẩn từ lúc bắt đầu đến khi kết thúc

1. **Bước 1 — Mở ứng dụng & Chọn vai trò (`/`):**
   - Khởi chạy server cục bộ (`.venv/bin/python scripts/run_demo.py --no-browser --port 8000`) và truy cập `http://127.0.0.1:8000/`.
   - Trên Landing Page, chọn đúng bàn làm việc: **QC (`/?role=QC`)**, **Annotation (`/?role=Annotation`)** hoặc **Lead (`/?role=Lead`)**.
2. **Bước 2 — Chạy kiểm tra Auto-QC (`/?role=QC`):**
   - Bấm **`Bộ dữ liệu & Presets`** để mở ngăn kéo cấu hình, chọn Preset (xem trước profile/định dạng ngay trong ngăn kéo) hoặc tải file CVAT XML / BDD100K lên, rồi bấm **`Tải Preset`**.
   - Theo dõi thanh tiến trình trực tiếp (có nút **`Hủy`**) cho tới khi Overview hiển thị đầy đủ **Release Gate** (`REWORK` / `HOLD` / `RELEASE`), **Chronometer Dial**, **Analysis & Diagnostics** và **Frame QC Strip**.
3. **Bước 3 — Soi lỗi, Duyệt cảnh báo & Mở ca khó (`/?role=QC`):**
   - Bấm bất kỳ frame nào trong **Frame QC Strip** để mở cửa sổ nổi **Frame Quick-Peek** (lọc, sắp xếp 5 chế độ, xem ảnh overlay từng phát hiện) hoặc bấm **`Mở trong Soi lỗi`** để vào **Inspect Workbench** (`1280×720`, Copy CVAT Issue).
   - Tại tab **Duyệt & Ca khó**, xác nhận (`Acknowledge`) các `WARNING` hợp lệ hoặc mở ca khó (`POST /api/cases`) gắn đúng luồng: `SELF_FIX` (Annotator tự sửa), `ASK_LEAD` (hỏi Lead) hoặc `ASK_MODELING` (hỏi Modeling).
4. **Bước 4 — Phán quyết ca khó & Tích lũy Tiền lệ (`/?role=Lead`):**
   - Lead mở `http://127.0.0.1:8000/?role=Lead` *(nếu muốn demo nhanh khi chưa có ca nào, bấm **`Tải ca mẫu demo`** trên Masthead)*.
   - Chọn từng ca đang mở ở cột trái → đọc câu hỏi gốc & luồng trao đổi → kiểm tra **Tiền lệ tương tự** tự động tải ở cột phải → gửi tin nhắn làm rõ nếu cần.
   - Chọn quyết định **`VALID`** / **`INVALID`** / **`NEEDS_CHANGE`**, nhập giải thích theo guideline và bấm **`Chốt phán quyết`**. Ca lập tức chuyển sang **`RULED`**, cập nhật KPI và xuất hiện trong **Tab 2: Sổ tiền lệ**.
   - Lead có thể kiểm tra **Tab 3: Guideline & Chỉ số** để theo dõi `Self-Fix Rate` hoặc xem trước file guideline `.docx`/`.pdf`/`.md`.
5. **Bước 5 — Nhận tọa độ lỗi & Sửa nhãn trên CVAT (`/?role=Annotation`):**
   - Annotator mở `http://127.0.0.1:8000/?role=Annotation`, lọc theo **`Fix`** (`SELF_FIX`) hoặc **`Chốt`** (`RULED`).
   - Đọc tọa độ chính xác (`frame_id`, `annotation_id`, `class_name`, `error_type`) và nội dung phán quyết Lead trong **Thẻ Tọa độ sửa nhanh trên CVAT**, bấm **`Sao chép CVAT Issue Payload`**.
   - (Tùy chọn) Mở **Tab 2: Kết nối CVAT** để kiểm tra máy chủ CVAT cục bộ đang `ONLINE`.
   - Sửa trực tiếp nhãn lỗi trên CVAT theo đúng hướng dẫn (Read-Only tuyệt đối), sau đó gửi tin nhắn xác nhận trên luồng trao đổi của ca.
6. **Bước 6 — Quét lại & Chốt cổng `RELEASE` (`/?role=QC`):**
   - Quay lại `/?role=QC`, chạy quét lại lô nhãn sau khi đã sửa trên CVAT.
   - Khi `0 ERROR` và tỷ lệ frame có `WARNING` chưa duyệt `< 10%`, hệ thống chuyển sang cổng **`RELEASE`** (exit code `0`) — sẵn sàng xuất `errors.csv` / `errors.json` và bấm *Finish the job* trên CVAT.

---

## 5. Kết quả Kiểm chứng Kỹ thuật

- **Kiểm tra cú pháp JS (`node --check app/web/role-workspaces.js`):** Đạt (`0` lỗi).
- **Kiểm thử tự động (`pytest tests/test_orca_ui_assets.py tests/test_landing_page.py`):** **11/11 passed**.
- **Kiểm thử E2E trực tiếp trên Chromium CDP:**
  - `/?role=QC`: Không tải `role-workspaces.js`, `#view-role-desk` ẩn hoàn toàn, `0px` tràn ngang, `0` lỗi console.
  - `/?role=Lead`: Nạp ca mẫu, gửi phản hồi (`POST /messages`), chốt phán quyết (`POST /ruling`), tự động đồng bộ KPI + Sổ tiền lệ, `0px` tràn ngang, **`0` cảnh báo `impeccable detect`**.
  - `/?role=Annotation`: Hiển thị đúng hàng đợi + thẻ tọa độ CVAT (ẩn khung phán quyết Lead), gửi phản hồi, chuyển tab **Kết nối CVAT**, `0px` tràn ngang trên cả Desktop (`1440×900`) và Mobile (`390×844`).
