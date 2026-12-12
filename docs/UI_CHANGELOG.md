# Ghi chép Thay đổi Giao diện (UI Changelog) — T022 Auto-QC

Tài liệu này ghi nhận toàn bộ quá trình tiến hóa và các thay đổi cụ thể của giao diện Web (`app/web/`) từ bản ORCA Web IDE ban đầu đến phiên bản **Cartographic Survey Plate** hiện tại trên nhánh `khaimq`.

---

## 1. Dòng thời gian các mốc thay đổi UI

| Mốc | Commit | Tên phiên bản / Nội dung chính | Phạm vi ảnh hưởng |
| :---: | :---: | :--- | :--- |
| **v1** | `ebde6fd` → `529749c` | **ORCA Web IDE**: Giao diện IDE nền tối OLED, pan/zoom viewport, Problems pane, 1-click Demo Preset, sửa lỗi khóa cuộn CSS Grid (`minmax(0, 1fr)`). | `app/web/`, `app/orca_server.py` |
| **v2** | `ac3317f` → `4abe249` | **Apple-inspired Redesign**: Thiết kế lại sang giao diện sáng tối giản (`--apple-*`), gộp Analysis & Decision thành một view xếp chồng, sửa layout 2 dòng của Findings & Inspector dock. | `app/web/` (`433` HTML / `1.355` CSS / `1.208` JS) |
| **v3** | `c6c4172`, `76f302f` | **Cartographic Survey Plate Redesign**: Đại tu toàn diện hệ thống thiết kế, thêm đa ngôn ngữ (VN/EN), Spatial Map, Frame Loupe, Bulk Sign-off, Clickable Drilldown và tài liệu hóa `DESIGN.md` & `PRODUCT.md`. | `app/web/` (`646` HTML / `2.934` CSS / `2.875` JS), `DESIGN.md`, `PRODUCT.md` |
| **v4** | `d22efac` (PR #5) | **Observatory Coordinate Atlas & Split-Stage Landing**: Chuyển sang hệ thẩm mỹ Night Sky `#0A1021` + Daylight Observatory Vellum (`[data-theme="light"]`), thanh Left Command Rail cố định với phán quyết Gate in nghiêng `EB Garamond`, và Landing Page tương tác Split-Stage. | `app/web/landing.*`, `app/web/index.html`, `app/web/styles.css`, `DESIGN.md` |
| **v5** | `ee9aef3` (`khaimq`, 2026-12-11) | **Chronometer Health Band, Frame Quick-Peek Modal & Hardened QC Flow**: Tái cấu trúc QC Overview (Chronometer Dial 360° + 4 KPI có spark meter trên đầu, Frame QC Strip dạng màn hình cuộn gọn kèm ngưỡng Hold, gom Bộ dữ liệu & Presets lên nhóm đầu ngăn kéo), thêm cửa sổ nổi **Frame Quick-Peek** (lọc + sắp xếp 5 chế độ + soi ảnh overlay từng phát hiện), đặt Landing Page làm trang mặc định `/` và gia cố toàn bộ luồng Load Preset — đạt **19/20** trên cả Overview và Load Preset Flow Audit. | `app/web/index.html`, `app/web/styles.css`, `app/web/app.js`, `DESIGN.md`, `PRODUCT.md` |
| **v6** | `4d5d3b3` (`khaimq`, 2026-12-12) | **Dedicated Lead & Annotation Observatory Desks**: Xây dựng 2 không gian làm việc chuyên biệt theo mẫu **Observatory Master–Detail Desk** cho **Lead (`/?role=Lead`)** (3 tab: Adjudication Inbox, Precedents Rulebook, Guidelines & Metrics) và **Annotation (`/?role=Annotation`)** (2 tab: Fix & Feedback Inbox + CVAT Fix Coordinates, CVAT Connection), lazy-load qua `app/web/role-workspaces.js` (0 KB tăng thêm trên `/?role=QC`), tích hợp nút 1-click **Tải ca mẫu demo** và đồng bộ Dark/Light + VI/EN. | `app/web/index.html`, `app/web/styles.css`, `app/web/role-workspaces.js`, `DESIGN.md`, `PRODUCT.md`, `docs/UI_CHANGELOG.md` |
| **v7** | `8e8df54` (`khaimq`, 2026-12-12) | **Read-Only In-App Hermes Copilot (Option A)**: Tích hợp nút hành động 1-click **Gợi ý phán quyết (Hermes)** trên Lead và **Hướng dẫn sửa CVAT (Hermes)** trên Annotation qua 3 API Read-Only mới (`/api/hermes/status`, `/api/hermes/draft-ruling`, `/api/hermes/coach-fix`), tự động kết nối OpenAI-compatible LLM (Groq `qwen/qwen3.8-27b`, OpenRouter, LocalAI) qua env vars / `~/.hermes/config.yaml` kèm fallback tất định theo guideline & tiền lệ (`HERMES · LOCAL`), và cấu hình sẵn biến môi trường trên `render.yaml`. | `src/qc_engine/hermes_copilot.py`, `app/orca_server.py`, `app/web/index.html`, `app/web/role-workspaces.js`, `app/web/styles.css`, `render.yaml` |

---

## 2. Chi tiết thay đổi trong đợt Redesign mới nhất (`4abe249` → `c6c4172` & `76f302f`)

**Quy mô thay đổi mã nguồn:** `3 files changed, +4.610 / -1.151 lines` (`app/web/index.html`, `app/web/styles.css`, `app/web/app.js`), kèm tài liệu hóa chuẩn hóa tại `DESIGN.md` và `PRODUCT.md` (`+346 lines`).

### 2.1 Hệ thống Thiết kế & Thị giác (`styles.css`, `DESIGN.md`)
- **Định hướng thẩm mỹ mới ("The Cartographic Survey Plate"):** Chuyển từ bộ biến `--apple-*` (`75` biến, nền `#F5F5F7`, xanh `#0071E3`) sang hệ token `--survey-*` (`115` biến) mô phỏng bản đồ trắc địa:
  - Nền giấy khoáng ấm `#F4F3EE`, tấm dữ liệu phẳng `#FFFFFF` phân tách bằng đường kẻ hairline 1px `#D6D3CA` (*Flat-Plate Rule* — bỏ toàn bộ drop-shadow ở trạng thái nghỉ, chỉ giữ shadow cho drawer/dialog/toast).
  - Thanh lệnh trên cùng (`52px`) cố định màu xanh slate đậm `#1E3A5F` kết hợp thanh marginalia chân trang `32px` hiển thị thông số kỹ thuật (`profile`, `sha`, `x, y`, `pos / total`).
- **Quy tắc tiết chế màu tín hiệu (*Signal Restraint Rule*):** Bộ 3 màu ngữ nghĩa độ tương phản WCAG AA chỉ dùng cho Gate, mức độ lỗi và biểu đồ:
  - Đỏ Vermilion (`#B42318`): `ERROR` / `REWORK`.
  - Hổ phách (`#B45309`): `WARNING` / `HOLD` / cảnh báo ngưỡng chưa chạy lại.
  - Xanh rừng (`#15803D`): `RELEASE` / `ACK`.
- **Chế độ Sáng mặc định + OLED Dark Mode:** Bổ sung chuyển đổi Light/Dark (`applyTheme`, `initTheme`, `[data-theme="dark"]`) đồng bộ với token `--orca-*`, đồng thời giữ **sân khấu soi ảnh `1280 × 720` luôn tối (`#10151F`)** ở cả 2 chế độ (*Dark Stage Invariant*) để khung BBox/Polygon/Mask không bị chìm màu.
- **Typography kỹ thuật (*Tabular Data Rule*):** Chuyển sang `IBM Plex Sans` cho nhãn/nội dung (hỗ trợ tốt dấu tiếng Việt) và `JetBrains Mono` (`tabular-nums`) cho mọi số đếm, tọa độ, mã lỗi và mã SHA.
- **Responsive Layout:** Tinh chỉnh các điểm gãy tại `≤1024px` (Telemetry ledger `4 → 2×2`, Inspect split-pane xếp dọc, Analysis `2 → 1` cột) và `≤768px` (Preset `2×2 → 1` cột, thanh điều hướng 2 hàng).

### 2.2 Cấu trúc Màn hình & Điều hướng (`index.html`)
- **Cập nhật tiêu đề & cấu trúc shell:** `Auto-QC — T022 Pre-Submission Quality Control`, khóa khung toàn màn hình (`100vw × 100vh`) gồm Top Command Bar (`52px`) + Main Workspace + Marginalia Footer (`32px`).
- **Tổ chức lại luồng làm việc:**
  - **Dataset Overview (`view-overview`):** Đưa **Gate Verdict Plate** + 4 chỉ số Telemetry (`Frames`, `Annotations`, `Blocking Errors`, `Open Warnings`) lên đầu, kèm lưới **2×2 Preset Survey Ledger** có vòng chọn trong (`inset 1.5px`) nổi bật gói đang chạy.
  - **Analysis & Consistency (`tab-analytics`, `tab-consistency`, `view-analytics`, `view-consistency`):** Gộp phân tích theo Rule/Class, quyết định Release Gate và bảng so sánh nhất quán.
  - **Inspect Workbench (`view-workbench`):** Chia 2 cột `1.45fr` (sân khấu ảnh + thanh công cụ media) và `340–460px` (cột triage chia dọc `54%` danh sách lỗi / `46%` Inspector dock).
  - **Slide-over Settings Drawer (`360px`) & Help Dialog:** Gom cấu hình Profile, nguồn dữ liệu và thanh trượt ngưỡng vào ngăn kéo trượt bên phải.

### 2.3 Tính năng tương tác mới (`app.js`: tăng từ 35 lên 58 hàm)
- **Đa ngôn ngữ (i18n):** Thêm `t()`, `applyLanguage()`, `initLanguage()` hỗ trợ chuyển đổi ngôn ngữ giao diện trực tiếp.
- **Spatial Map Canvas (Bản đồ phân bố lỗi không gian):** Thêm `initSpatialCanvas()`, `renderSpatialMap()`, `updateSpatialHudAndCrossLit()` cho phép quan sát mật độ/vị trí lỗi trên không gian ảnh `1280 × 720` kèm HUD tọa độ và liên kết sáng chéo.
- **Frame Loupe (Kính lúp soi chi tiết):** Thêm `scheduleFrameLoupe()`, `showFrameLoupe()`, `hideFrameLoupe()`, `getFrameDims()` phóng cận cảnh vùng con trỏ trên khung hình.
- **Clickable Queue Drilldown:** Thêm `jumpToInspectWithFilter()` — bấm trực tiếp vào thanh biểu đồ `By Rule` hoặc `By Class` để nhảy ngay sang màn hình Inspect với bộ lọc tương ứng.
- **Duyệt cảnh báo hàng loạt (Bulk Warning Sign-off):** Bổ sung `acknowledgeAllOpenWarnings()` và `unacknowledgeAllWarnings()` bên cạnh thao tác duyệt/hoàn tác từng cảnh báo đơn lẻ.
- **Phản hồi trạng thái vận hành & Accessibility:**
  - `setSettingsDirty()`: Hiển thị dấu hiệu khi người dùng thay đổi ngưỡng nhưng chưa bấm chạy lại QC.
  - `setRunningUi()`: Đồng bộ trạng thái đang quét trên các nút và thanh trạng thái.
  - `highlightActivePresetCard()`, `humanProfile()`, `displayRelativePath()`: Hiển thị tên profile dễ đọc, rút gọn đường dẫn tương đối và đánh dấu preset đang hoạt động.
  - `withViewTransition()` & `prefersReducedMotion()`: Chuyển view mượt mà và tôn trọng thiết lập giảm chuyển động của hệ điều hành (`0.01ms`).

### 2.4 Tài liệu hóa sản phẩm & thiết kế (`PRODUCT.md`, `DESIGN.md`)
- **`PRODUCT.md`:** Chốt đối tượng người dùng chính (Annotator trước *Finish the job*), bối cảnh desktop-first `1280 × 720`, nguyên tắc bất biến **Read-Only 100%** và cơ chế 3 trạng thái Gate.
- **`DESIGN.md`:** Ghi nhận đầy đủ bảng token màu, thang chữ, quy tắc layout, hình khối (`4px`/`6px`), độ nổi (*Flat-Plate Rule*) và trạng thái component làm nguồn chuẩn cho các lần chỉnh sửa sau.

---

## 3. Chi tiết nâng cấp v5 — Chronometer Health Band, Frame Quick-Peek & Gia cố Luồng QC (`khaimq`, 2026-12-11)

### 3.1 Tái cấu trúc QC Overview & Biểu đồ Chronometer Dial
- **Full-Width Chronometer Health Band (`.atlas-health-band`):** Đưa biểu đồ tròn sức khỏe lô ảnh và 4 chỉ số thống kê lên dải ngang toàn chiều rộng ngay dưới Masthead và phía trên `Analysis & Diagnostics` + `Frame QC Strip`.
  - Nâng cấp Donut lên **Observatory Chronometer Dial (`104×104`, `r=40`, `C=251.33`)** với vòng chia độ 360° màu đồng/hổ phách, vạch 4 hướng chính, lòng đồng hồ lõm Obsidian và viên chú giải bấm lọc trực tiếp.
  - Nâng cấp 4 ô KPI (`Tổng Frame`, `Tổng Nhãn`, `Lỗi chặn`, `Cảnh báo mở`) với chỉ số phụ trực tiếp (`% ĐẠT`, `nhãn/FR`, `% FR`) và thanh spark meter chia vạch 20% chuyển động bằng `scaleX(...)`.
- **Recessed Frame QC Screen (`.frame-strip-screen`) & Ngưỡng Hold:** Đóng khung `#frame-qc-strip` trong màn hình cuộn có chiều cao thích ứng (`max-height: clamp(200px, calc(100vh - 465px), 390px)`) giữ nguyên cả danh sách frame lẫn thanh **Warning Hold Threshold** trong một khung nhìn; dùng viền đồng nhất 1px + icon SVG (xóa cảnh báo `side-tab` trên 300 frame) và roving `tabindex` điều hướng bằng phím mũi tên.
- **Bộ dữ liệu & Presets trong Ngăn kéo Cấu hình (`#sidebar`):** Gỡ nút trùng khỏi thanh Rail trái, giữ nút **`Bộ dữ liệu & Presets`** nổi bật trên Masthead, đặt `#dataset-source-accordion` mở sẵn ở nhóm đầu của `#sidebar` và cho phép bấm ra ngoài backdrop để đóng ngăn kéo.

### 3.2 Cửa sổ nổi xem nhanh Frame (**Floating Frame Quick-Peek Modal**, `#frame-peek-dialog`)
- Bấm vào bất kỳ frame nào trong `#frame-qc-strip` mở cửa sổ nổi `<dialog>` 2 cột thay vì chuyển thẳng sang Inspect:
  - **Cột trái (Danh sách Frame):** Ô tìm kiếm tức thì, 4 bộ lọc trạng thái kèm số đếm (`Tất cả`, `Lỗi`, `Cảnh báo`, `Đạt`), bộ **Sắp xếp 5 chế độ** (`Thứ tự gốc`, `Nhiều lỗi chặn nhất`, `Nhiều phát hiện nhất`, `Nhiều cảnh báo mở nhất`, `Tên frame A → Z`) và danh sách cuộn tối ưu `content-visibility: auto`.
  - **Cột phải (Xem trước & Thống kê chi tiết):** Ảnh overlay trực tiếp `/api/overlay/{session_id}` có nút bật/tắt `Tất cả nhãn` & `Phóng vùng lỗi`, 4 KPI riêng của frame, bảng `Quy tắc & Nhóm nhãn` và danh sách `Phát hiện trong frame` (bấm 1 phát hiện để làm nổi bật ngay trên ảnh; bấm **`Mở trong Soi lỗi`** hoặc nhấn `Enter` để nhảy thẳng vào Inspect; `Esc` hoặc bấm nền ngoài để đóng).

### 3.3 Gia cố Luồng Load Preset & Kiểm toán Toàn diện QC (19/20)
- **Luồng vận hành Load Preset chuẩn WCAG 3.2.2:** Gỡ tự động chạy khi đổi `<select id="select-preset">`, hiển thị xem trước metadata (`#preset-preview-meta`), khóa `#btn-run-preset` khi chưa chọn hoặc đang chạy, và phân tách rõ nút chính `Tải Preset` với nút phụ `Đóng` / `Áp dụng & Chạy lại` ở chân ngăn kéo.
- **Trạng thái quét trực tiếp & Hủy quét:** Thêm thanh `#scan-progress-bar` ngay dưới Masthead (`aria-busy="true"` trên `#main-workspace`, đồng hồ đếm giây và nút **`Hủy`** `#btn-cancel-qc-inline` luôn hiển thị), kèm polling backoff lũy tiến (`350ms → 600ms → 900ms → 1200ms`) và khôi phục focus chuẩn về `#btn-open-datasets`.
- **Hiệu năng & Token hóa 100%:** Lazy-import `landing.js` & `landing-overdrive.js` chỉ khi ở trang landing (tiết kiệm ~100 KB trên `/?role=QC`), loại bỏ `will-change` tĩnh, chuyển toàn bộ 33 mã màu hex rời rạc vào `:root` / `[data-theme="light"]`, khắc phục hoàn toàn độ tương phản Light Mode trên `.dataset-mode-switch` (`1.0:1 → ≥ 7:1`), placeholder `#input-search` và `.gate-context-note`.

---

## 4. Chi tiết nâng cấp v6 — Không gian làm việc chuyên biệt cho Lead & Annotation (`khaimq`, 2026-12-12)

### 4.1 Kiến trúc phân tách vai trò (`index.html`, `role-workspaces.js`, `styles.css`)
- **Cô lập hoàn toàn khỏi luồng QC:** Thêm `#role-rail-nav`, `#role-rail-summary` và `#view-role-desk` chỉ hiển thị khi `data-role` là `Lead` hoặc `Annotation`. Toàn bộ `role-workspaces.js` được tải động (`import("/static/role-workspaces.js?v=1")`) chỉ trên 2 vai trò này — không phát sinh request hay thay đổi nào trên `/?role=QC` hoặc `/`.
- **100% Tokenized & Đa nền tảng:** Toàn bộ CSS mới dùng biến token `:root` / `[data-theme="light"]` (`0` raw hex, `0` lỗi `impeccable detect` trên Lead, `0px` tràn ngang trên `1440×900`, `1024×768`, `390×844`, nút chạm tối thiểu `44px` trên thiết bị cảm ứng) và giữ nguyên thanh chân trang `.survey-footer`.

### 4.2 Định nghĩa & Cách dùng từng thành phần — Màn hình Lead (`/?role=Lead`)
1. **Thanh điều hướng Rail trái 3 tab (`#role-rail-nav`) & Khối tóm tắt `Adjudicate` (`#role-rail-summary`):** Chuyển nhanh giữa 3 phân hệ chính kèm số lượng ca mở / tiền lệ trực tiếp và chỉ số `Ca đang mở`, `Đã chốt phán quyết`, `Tỷ lệ tự sửa`.
2. **Role Masthead (`#role-masthead-title`, `#role-masthead-stamp`, `#btn-role-seed`, `#btn-role-refresh`):** Hiển thị trạng thái hộp thư (`N OPEN` / `ALL CLEAR`), nút **`Tải ca mẫu demo`** nạp sẵn 3 ca mở (`ASK_LEAD`, `ASK_MODELING`, `SELF_FIX`) + 1 tiền lệ đã chốt qua API thật để trình diễn ngay khi DB trống, và nút **`Làm mới`**.
3. **Dải 4 chỉ số KPI gia công (`#role-kpi-band`):** Hiển thị `Ca đang mở` (phân rã `LEAD · MOD`), `Đã chốt phán quyết (%)`, `Tỷ lệ tự sửa (PRE-ESCALATION)` và `Guideline áp dụng` kèm thanh spark meter.
4. **Tab 1 — Hộp thư phán quyết (`#role-tab-inbox`, Master–Detail):**
   - **Cột trái (`#role-case-queue`, `356px`):** Ô tìm kiếm theo `case_id`/`frame_id`/`error_type`/`class_name`, 4 bộ lọc nhanh (`Tất cả`, `Mở`, `Chốt`, `Lead`) và danh sách hỗ trợ phím mũi tên `↑`/`↓`.
   - **Cột phải — Trao đổi ca khó (`#role-thread-list`, `#role-reply-form`):** Hiển thị câu hỏi gốc, lịch sử trao đổi theo thời gian (`GET/POST /api/cases/{id}/messages`, tin nhắn của Lead nổi bật bằng viền hổ phách) và ô gửi phản hồi nhanh.
   - **Cột phải — Tiền lệ tương tự (`#role-prec-inline-list`):** Tự động gọi `GET /api/precedents?error_type=&class_name=&limit=3` mỗi khi chọn ca để Lead đối chiếu phán quyết trước đó ngay tại chỗ.
   - **Cột phải — Chốt phán quyết Lead (`#role-lead-ruling-panel`):** Chọn 1 trong 3 quyết định (`VALID`, `INVALID`, `NEEDS_CHANGE`), nhập giải thích theo guideline và gửi `POST /api/cases/{id}/ruling`. Ca đã chốt chuyển ngay sang thẻ `#role-ruled-banner` và được ghi nhận vào Sổ tiền lệ.
5. **Tab 2 — Sổ tiền lệ (`#role-tab-precedents`):** Lưới thẻ các ca đã chốt, hỗ trợ tìm kiếm toàn văn và lọc theo quyết định (`Tất cả`, `VALID`, `INVALID`, `NEEDS_CHANGE`).
6. **Tab 3 — Guideline & Chỉ số (`#role-tab-guidelines`):** Cột trái hiển thị 5 chỉ số quy trình trực tiếp từ `GET /api/process-metrics`; cột phải cung cấp nút tải mẫu form tiếng Việt (`/api/guideline/template`) và tải lên file `.docx`/`.pdf`/`.md` để xem trước cấu hình ngưỡng (`/api/guideline/preview`).

### 4.3 Định nghĩa & Cách dùng từng thành phần — Màn hình Annotation (`/?role=Annotation`)
1. **Thanh điều hướng Rail trái 2 tab (`#role-rail-nav`) & Khối `Fix Queue` (`#role-rail-summary`):** Tập trung vào 2 tab **Ca cần sửa & Phản hồi** (`inbox`) và **Kết nối CVAT** (`cvat`), giữ tác vụ chạy quét batch QC tách biệt tại `/?role=QC`.
2. **Dải 4 chỉ số KPI sửa nhãn (`#role-kpi-band`):** Theo dõi `Lỗi tự sửa (SELF_FIX)`, `Chờ Lead / Model`, `Đã chốt / Sẵn sàng` và trạng thái `Máy chủ CVAT` (`IDLE` / `ONLINE` / `OFFLINE`).
3. **Tab 1 — Ca cần sửa & Phản hồi (`#role-tab-inbox`):**
   - Dùng chung bố cục Master–Detail với bộ lọc `Fix` (`SELF_FIX`), luồng trao đổi (`role: "Annotator"`) và danh sách **Tiền lệ tương tự**.
   - **Thẻ Tọa độ sửa nhanh trên CVAT (`#role-ann-action-panel`, `#role-ann-coords-card`):** Thay thế bảng phán quyết Lead (được ẩn trên vai trò Annotation), hiển thị trực tiếp `frame_id`, `annotation_id`, `class_name`, `error_type` cùng nội dung phán quyết của Lead (nếu đã chốt), nút 1-click **`Sao chép CVAT Issue Payload`** và nút chuyển nhanh sang tab **Kết nối CVAT**.
4. **Tab 2 — Kết nối CVAT (`#role-tab-cvat`):** Biểu mẫu kiểm tra kết nối máy chủ CVAT cục bộ (`POST /api/cvat/test` với URL & API Token tùy chọn, cập nhật badge `ONLINE`/`OFFLINE`) đặt cạnh hướng dẫn 4 bước **Quy trình sửa nhãn Read-Only (Cohort 5A — Rule #6)**.

### 4.4 Luồng thao tác cơ bản từ đầu đến cuối (Basic Flow)
1. **Bắt đầu (`/`):** Người dùng mở Landing Page và chọn vai trò tương ứng (`QC`, `Annotation`, hoặc `Lead`).
2. **Quét & Phát hiện (`/?role=QC`):** QC mở `Bộ dữ liệu & Presets`, chọn preset hoặc tải file nhãn lên, bấm `Tải Preset` → xem **Gate Verdict**, **Chronometer Dial**, **Frame Quick-Peek** và **Inspect Workbench** → duyệt `WARNING` hợp lệ hoặc mở ca khó (`POST /api/cases`) phân luồng `SELF_FIX` / `ASK_LEAD` / `ASK_MODELING`.
3. **Phán quyết (`/?role=Lead`):** Lead mở **Hộp thư phán quyết** (hoặc bấm `Tải ca mẫu demo` khi demo), đối chiếu **Tiền lệ tương tự**, trao đổi trên luồng tin nhắn và chốt `VALID` / `INVALID` / `NEEDS_CHANGE` → hệ thống cập nhật trạng thái `RULED`, tính lại KPI và lưu vào **Sổ tiền lệ**.
4. **Sửa nhãn & Đóng vòng (`/?role=Annotation` → CVAT → `/?role=QC`):** Annotator mở **Ca cần sửa & Phản hồi**, đọc tọa độ lỗi + phán quyết Lead, bấm `Sao chép CVAT Issue Payload` hoặc **`Hướng dẫn sửa CVAT (Hermes)`** để nhận từng bước sửa chuẩn Read-Only, kiểm tra kết nối CVAT nếu cần, sửa nhãn thủ công trên CVAT, phản hồi xác nhận để QC quét lại cho đến khi đạt cổng **`RELEASE`** và xuất CSV/JSON.

---

## 5. Chi tiết nâng cấp v7 — Tích hợp Hermes In-App Copilot Read-Only (`8e8df54`, 2026-12-12)

- **Lõi trợ lý (`src/qc_engine/hermes_copilot.py`):** Tự động đọc cấu hình LLM từ biến môi trường (`HERMES_LLM_BASE_URL`, `HERMES_MODEL`, `HERMES_API_KEY`) hoặc `~/.hermes/config.yaml`. Khi kết nối LLM trực tiếp (đã kiểm chứng trên Groq `qwen/qwen3.8-27b`), nhãn trạng thái hiển thị màu xanh `HERMES · <model>`; khi offline hoặc thiếu key, tự động chuyển mượt sang bộ tổng hợp tất định theo guideline & tiền lệ (`HERMES · LOCAL`).
- **3 API Read-Only mới (`app/orca_server.py`):**
  - `GET /api/hermes/status`: Trả về trạng thái kết nối và tên model đang hoạt động (không lộ API key).
  - `POST /api/hermes/draft-ruling`: Đọc câu hỏi, luồng trao đổi và tối đa 3 tiền lệ khớp để gợi ý quyết định (`VALID`/`INVALID`/`NEEDS_CHANGE`) + giải thích điền sẵn vào form Lead (Lead luôn kiểm duyệt trước khi chốt).
  - `POST /api/hermes/coach-fix`: Sinh 3–4 bước hướng dẫn sửa nhãn thủ công trên CVAT (tuân thủ Read-Only Cohort 5A) kèm mẫu ghi chú CVAT Issue chuẩn để sao chép 1 chạm.
- **Triển khai Render (`render.yaml`):** Cấu hình sẵn `HERMES_LLM_BASE_URL=https://api.groq.com/openai/v1`, `HERMES_MODEL=qwen/qwen3.8-27b` và `HERMES_API_KEY` (`sync: false`, nhập bí mật trực tiếp trên Render Dashboard).
- **Hoàn thiện Kiểm toán & Tinh chỉnh UI (`b07bde2` → mới nhất):**
  - Sửa gửi `X-CVAT-Token` đúng chuẩn HTTP header trên `/api/cvat/test`, đồng bộ số đếm `Tiền lệ đã tích lũy` ở Tab 3 Lead, hiển thị đúng tên người mở ca (`events[0].actor`), bảo toàn focus + `aria-activedescendant` khi duyệt hàng đợi bằng phím, đồng bộ 100% song ngữ `VI / EN` trên toàn bộ `#view-role-desk`, và đạt **`0` cảnh báo `impeccable detect`** trên cả Lead & Annotator.
  - Đổi toàn bộ nhãn hiển thị vai trò `"Annotation"` → **`"Annotator"`** (giữ tương thích ngược `/?role=Annotation` và hỗ trợ thêm alias `/?role=Annotator`).
  - Mở rộng ô nhập giải thích phán quyết Lead (`#role-ruling-answer`, `min-height: 200px`, flex-grow lấp đầy khoảng trống cột phải) và đóng khung cuộn gọn cho danh sách ngưỡng **QC Guideline theo lượt** (`.guideline-threshold-list`, `max-height: clamp(140px, 28vh, 220px)`, `overflow-wrap: anywhere`) để nút `Xác nhận dùng guideline` luôn nằm gọn trong khung ngăn kéo.
- **Inspect Frame-Scoped Findings & Annotator Local CVAT Jobs Hub (2026-12-12):**
  - **Inspect Workbench (`#view-workbench`):** Thêm nút chuyển phạm vi **`Frame này` / `Tất cả frame`** (`#findings-scope-toggle`, mặc định `Frame này`), ẩn cột `frame_id` trùng lặp khi ở chế độ `Frame này`, chuyển `#problems-list` và `#viewport-tabs` sang event delegation + `content-visibility: auto` + chọn tại chỗ giữ nguyên focus bàn phím & `aria-activedescendant`, nâng chiều cao danh sách lỗi trên mobile (`390×844`) lên `min-height: 220px`, và hoàn thiện song ngữ `VI / EN` (`0` cảnh báo `impeccable detect`).
  - **Annotator Local CVAT Jobs Hub (`#role-tab-cvat`, `POST /api/cvat/jobs`):** Mở rộng Tab 2 kết nối CVAT cục bộ (`http://127.0.0.1:8080`) thành bảng **Danh sách CVAT Jobs** cuộn gọn (`max-height: clamp(220px, calc(100vh - 490px), 440px)`), hỗ trợ lọc trạng thái (`min-height: 26px`, `aria-pressed`), lưu URL/profile vào `localStorage`, bấm **`Mở trên CVAT ↗`** hoặc **`Quét thử Auto-QC`** Read-Only (`/api/cvat/pull`, `fetch_images: false`) kèm dải Gate & link **`Mở frame ↗`** trực tiếp từng lỗi, hoàn thiện song ngữ `VI / EN` và đạt `0` cảnh báo detector.
