# Hướng dẫn Sử dụng ORCA Web IDE Auto-QC & Cách Đọc Kết quả (T022 · N2-04A)

Tài liệu này hướng dẫn thành viên nhóm **T022** sử dụng giao diện **ORCA Web IDE** (FastAPI + HTML5/ES6, chỉ đọc 100%, không chỉnh sửa ảnh/nhãn gốc và không upload ngược lên CVAT) để tự kiểm tra dữ liệu trước khi bấm *Finish the job* trên CVAT `cohort-5a`.

---

## 1. Khởi chạy ORCA Web IDE cục bộ

Mở PowerShell tại thư mục gốc của dự án và chạy:

```powershell
python scripts/run_demo.py
```

Launcher tự mở trình duyệt và tự khởi động lại server khi file Python trong `app/`, `src/` hoặc cấu hình trong `configs/` thay đổi. Không cần dừng/chạy lại dự án sau mỗi lần sửa code. Nếu cần tắt auto-reload, dùng `python scripts/run_demo.py --no-reload`.

Các file giao diện (`app/web/`) được phục vụ trực tiếp; tải lại trang trình duyệt để nhận thay đổi giao diện.

Mặc định giao diện ORCA Web IDE mở tại: `http://localhost:8000` (tự động nạp và chạy mẫu demo nếu có sẵn `tests/fixtures/demo_sample/annotations.xml`).

---

## 2. Bố cục ORCA Web IDE & Thanh cấu hình

Giao diện ORCA Web IDE được tổ chức theo bố cục bàn làm việc chuyên dụng gồm 6 khu vực:

1. **Top Command Bar:** Hiển thị **Gate Badge** (`RELEASE` / `HOLD` / `REWORK`), dải 5 chỉ số tổng quan (**FRAMES**, **ANNOTATIONS**, **ERRORS**, **WARNINGS**, **LATENCY**), nút **Run QC** (`Ctrl+Enter`) và nút tải báo cáo **CSV** / **JSON**.
2. **Activity Bar (ngoài cùng bên trái):** Chuyển đổi nhanh giữa 3 chế độ xem:
   - **Workbench:** Không gian kiểm định trực quan (Viewport + Problems Panel).
   - **Analytics:** Biểu đồ cột ngang phân bố lỗi theo **Error Type** và **Class**.
   - **Consistency:** Bảng thống kê nhất quán theo từng lớp (`Class`, `Count`, `Median Area (px2)`, `Occluded Rate`, `Truncated Rate`).
   - Nút **Toggle Sidebar** ở góc dưới dùng để thu gọn/mở rộng Explorer Sidebar.
3. **Explorer / Config Sidebar:**
   - **Profile dữ liệu (`QC Profile`):**
     - `cvat_bbox_polygon_polyline` (**Profile A** — luồng chủ lực gồm 20 class: 10 BBox, 2 Polygon `area/*`, 8 Polyline `lane/*`).
     - `cvat_semantic_seg` (**Profile B** — 19 class Semantic Segmentation, kiểm tra Color Map chuẩn, chồng lấn class theo `z_order` và hở pixel).
     - `bdd100k` (**Profile C** — 12 class BDD100K `det_20`, `poly2d` đường cong Bezier `'C'`, thuộc tính frame `weather`/`scene`/`timeofday`, và kiểm tra lệch Mask ↔ BBox `10K ins_seg`).
   - **Định dạng (`Dataset Format`: `cvat_xml` | `bdd100k`):**
     - Chọn `cvat_xml` cho Profile A / Profile B (upload `.xml` hoặc bấm **Use Demo Dataset** để dùng `tests/fixtures/demo_sample/annotations.xml`).
     - Chọn `bdd100k` cho Profile C (upload `.json`; ô **Instance Seg Directory** sẽ tự động hiển thị để nhập thư mục mask `10K ins_seg` PNG nếu cần).
   - **Images Directory:** Nhập đường dẫn thư mục chứa ảnh `.jpg`/`.png` tương ứng. Nếu bạn upload file nhãn của bộ dữ liệu khác mà vẫn để đường dẫn demo mặc định, hệ thống sẽ tự bỏ qua và hiển thị cảnh báo để tránh báo nhầm `Image file not found`.
   - **QC Guideline theo lượt:** Bấm **Tải form guideline DOCX tiếng Việt** để tải biểu mẫu trống, điền khối YAML rồi upload lại để xem trước profile, format và toàn bộ rules/gate; chỉ áp dụng sau khi bấm **Xác nhận dùng guideline**. Không hỗ trợ PDF scan/OCR hoặc guideline chỉ có văn xuôi. Xem [hướng dẫn và form Markdown trống](./GUIDELINE_TEMPLATE.md), [guideline mẫu Markdown đã điền](./GUIDELINE_UPLOAD_SAMPLE.md), hoặc tải [DOCX mẫu đã điền](./GUIDELINE_UPLOAD_SAMPLE_FILLED.docx). Cấu hình áp dụng cho lượt QC kế tiếp, không ghi đè cấu hình mặc định.
   - **Thresholds:** Điều chỉnh các thanh trượt (`Bounds Tolerance`, `Min Box Width`, `Duplicate IoU`, `Warn Hold Ratio (%)`) rồi bấm **Run QC** (`Ctrl+Enter`).
4. **Pan/Zoom Viewport (trung tâm phía trên):**
   - Thanh tab theo từng `frame_id` cho phép chuyển frame nhanh (kể cả khi `0` lỗi ở trạng thái `RELEASE`).
   - Các nút bật/tắt lớp phủ: **All Boxes** (`A`), **Crop** (`Z`), **Repair** (`R`), và **Fit** (vừa ảnh vào khung). Double-click ảnh hoặc nút **Fit** để xem ở `100%` kích thước gốc.
   - Cuộn chuột để phóng to/thu nhỏ và kéo chuột trái để di chuyển khung ảnh.
5. **Problems Panel (bên dưới Viewport):**
   - Lọc theo **Severity** (`ALL` / `ERROR` / `WARNING`), **Category**, hoặc tìm kiếm nhanh theo `frame_id`, `annotation_id`, `error_type`, `class_name`.
   - Khi có `0` lỗi (`RELEASE`), bảng hiển thị trạng thái sạch và vẫn cho phép xem từng frame trên Viewport.
6. **Inspector Drawer (bên phải) & Status Bar (dưới cùng):**
   - **Inspector Drawer:** Hiển thị chi tiết lỗi đang chọn (`error_type`, `guideline_ref`, `cvat_issue_type`, `metrics`), khung **Warning Review** (`Acknowledge` / `Unacknowledge` kèm lý do lưu tại `reports/reviewed_warnings.json`), và khung **Issue Payload** (`JSON` / `Markdown`) kèm nút **Copy** để dán vào *Open an issue* trên CVAT.
   - **Status Bar:** Hiển thị `profile`, `sha` cấu hình, tọa độ con trỏ ảnh (`x, y`), và vị trí dòng lỗi đang chọn (`n / total`).

---

## 3. Phím tắt & Quy trình đọc Cổng (Gate)

### 3.1 Phím tắt trên ORCA Web IDE

*(Phím tắt tự động tạm ngưng khi con trỏ đang nhập liệu trong ô input/select/textarea, trừ `Ctrl+Enter`)*:

- `↑` / `↓` (`ArrowUp` / `ArrowDown`): Di chuyển chọn dòng lỗi trước / sau trong **Problems Panel**.
- `Z`: Bật / tắt **Crop** (phóng to vùng lỗi).
- `R`: Bật / tắt **Repair** (xem trước bản sửa hình học).
- `A`: Bật / tắt **All Boxes** (hiển thị toàn bộ nhãn xung quanh).
- `Ctrl+Enter`: Chạy **Run QC**.

### 3.2 Thanh quyết định Cổng (Gate Badge)

| Trạng thái Cổng | Màu sắc | Ý nghĩa & Hành động cần làm |
| :--- | :---: | :--- |
| **`REWORK`** | Đỏ | Còn ít nhất `1` lỗi **`ERROR`** bắt buộc. Phải quay lại CVAT sửa dứt điểm các lỗi này trước khi nộp job. |
| **`HOLD`** | Vàng cam | `0` lỗi `ERROR`, nhưng tỷ lệ frame có **`WARNING`** chưa duyệt `>= warn_ratio_hold` (mặc định `10%`). Cần kiểm tra từng `WARNING`: nếu sai thì sửa trên CVAT, nếu đúng hợp lệ thì bấm **Acknowledge** kèm lý do để chuyển cổng sang `RELEASE`. |
| **`RELEASE`** | Xanh lá | `0` lỗi `ERROR` và tỷ lệ `WARNING` chưa duyệt dưới ngưỡng. Job đạt chuẩn cấu trúc & hình học, sẵn sàng nộp trên CVAT. |

---

## 4. Chạy nhanh qua dòng lệnh (CLI)

Nếu muốn chạy kiểm tra hàng loạt không cần mở giao diện Web:

**Profile A (`cvat_bbox_polygon_polyline` — CVAT XML 1.1):**

```powershell
$env:PYTHONPATH = "src"
python -m qc_engine.cli `
  --input "D:\VINUNI\Level 2\Lec d10\data\v1_raw_cvat\annotations.xml" `
  --images "D:\VINUNI\Level 2\Lec d10\data\v1_raw_cvat\images" `
  --format cvat_xml `
  --profile cvat_bbox_polygon_polyline `
  --config configs/qc_config.yaml `
  --out reports/lec_d10_test
```

**Profile B (`cvat_semantic_seg` — CVAT XML 1.1):**

```powershell
$env:PYTHONPATH = "src"
python -m qc_engine.cli `
  --input "<duong_dan_semseg.xml>" `
  --images "<thu_muc_anh>" `
  --format cvat_xml `
  --profile cvat_semantic_seg `
  --config configs/qc_config.yaml `
  --out reports/semseg_test
```

**Profile C (`bdd100k` — BDD100K JSON + tùy chọn `--ins-seg-dir`):**

```powershell
$env:PYTHONPATH = "src"
python -m qc_engine.cli `
  --input "<duong_dan_bdd100k.json>" `
  --images "<thu_muc_anh>" `
  --ins-seg-dir "<thu_muc_bitmask_rgba_png>" `
  --format bdd100k `
  --profile bdd100k `
  --config configs/qc_config.yaml `
  --out reports/bdd100k_test
```

Mã thoát (Exit Code):

- `0` → `RELEASE`
- `10` → `HOLD`
- `20` → `REWORK`
- `1` → `RUNTIME_ERROR` (sai đường dẫn hoặc tham số)
