# Ghi chép Thay đổi Giao diện (UI Changelog) — T022 Auto-QC

Tài liệu này ghi nhận toàn bộ quá trình tiến hóa và các thay đổi cụ thể của giao diện Web (`app/web/`) từ bản ORCA Web IDE ban đầu đến phiên bản **Cartographic Survey Plate** hiện tại trên nhánh `khaimq`.

---

## 1. Dòng thời gian các mốc thay đổi UI

| Mốc | Commit | Tên phiên bản / Nội dung chính | Phạm vi ảnh hưởng |
| :---: | :---: | :--- | :--- |
| **v1** | `ebde6fd` → `529749c` | **ORCA Web IDE**: Giao diện IDE nền tối OLED, pan/zoom viewport, Problems pane, 1-click Demo Preset, sửa lỗi khóa cuộn CSS Grid (`minmax(0, 1fr)`). | `app/web/`, `app/orca_server.py` |
| **v2** | `ac3317f` → `4abe249` | **Apple-inspired Redesign**: Thiết kế lại sang giao diện sáng tối giản (`--apple-*`), gộp Analysis & Decision thành một view xếp chồng, sửa layout 2 dòng của Findings & Inspector dock. | `app/web/` (`433` HTML / `1.355` CSS / `1.208` JS) |
| **v3** | `c6c4172`, `76f302f` | **Cartographic Survey Plate Redesign**: Đại tu toàn diện hệ thống thiết kế, thêm đa ngôn ngữ (VN/EN), Spatial Map, Frame Loupe, Bulk Sign-off, Clickable Drilldown và tài liệu hóa `DESIGN.md` & `PRODUCT.md`. | `app/web/` (`646` HTML / `2.934` CSS / `2.875` JS), `DESIGN.md`, `PRODUCT.md` |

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
