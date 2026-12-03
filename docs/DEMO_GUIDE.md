# Hướng dẫn Sử dụng Web Demo Auto-QC & Cách Đọc Kết quả (T022 · N2-04A)

Tài liệu này hướng dẫn thành viên nhóm **T022** sử dụng giao diện Web **Streamlit Auto-QC** (chỉ đọc 100%, không chỉnh sửa ảnh/nhãn gốc và không upload ngược lên CVAT) để tự kiểm tra dữ liệu trước khi bấm *Finish the job* trên CVAT `cohort-5a`.

---

## 1. Khởi chạy Web UI cục bộ

Mở PowerShell tại thư mục gốc của dự án và chạy:

```powershell
streamlit run app/streamlit_app.py
```

Mặc định ứng dụng mở tại: `http://localhost:8501`

---

## 2. Cách thao tác trên Thanh bên (Sidebar)

1. **Profile dữ liệu:**
   - `cvat_bbox_polygon_polyline` (**Profile A** — luồng chủ lực gồm 20 class: 10 BBox, 2 Polygon `area/*`, 8 Polyline `lane/*`).
   - `cvat_semantic_seg` (**Profile B** — 19 class Semantic Segmentation, kiểm tra Color Map chuẩn, chồng lấn class theo `z_order` và hở pixel).
   - `bdd100k` (**Profile C** — 12 class BDD100K `det_20`, `poly2d` đường cong Bezier `'C'`, thuộc tính frame `weather`/`scene`/`timeofday`, và kiểm tra lệch Mask ↔ BBox `10K ins_seg`).
2. **Định dạng đầu vào (`cvat_xml` | `bdd100k`):**
   - Chọn `cvat_xml` cho Profile A / Profile B (tải lên `.xml` hoặc để trống để dùng bộ mẫu demo `tests/fixtures/demo_sample/annotations.xml`).
   - Chọn `bdd100k` cho Profile C (tải lên file `.json` nhãn BDD100K; có thể nhập thêm **Thư mục mask `10K ins_seg` PNG** nếu kiểm tra đối chiếu Mask ↔ BBox).
3. **Thư mục ảnh cục bộ (tùy chọn):**
   - Nhập đường dẫn thư mục chứa ảnh `.jpg`/`.png` tương ứng với file nhãn (ví dụ: `D:\VINUNI\Level 2\Lec d10\data\v1_raw_cvat\images`).
   - *Lưu ý:* Nếu bạn upload file XML/JSON của bộ dữ liệu khác, hãy cập nhật hoặc xóa đường dẫn mặc định `tests/fixtures/demo_sample/images` để tránh báo nhầm `Image file not found`.
   - Hệ thống chỉ đọc kích thước ảnh và vẽ overlay lên bản sao trên RAM, **tuyệt đối không ghi đè file ảnh gốc**.
4. **Điều chỉnh ngưỡng & Chạy QC:**
   - Có thể kéo các thanh trượt (`Dung sai tràn viền`, `Kích thước BBox tối thiểu`, `Ngưỡng IoU trùng lặp`, `Ngưỡng HOLD`) rồi bấm nút **Chạy QC** để chạy lại kiểm tra với ngưỡng mới.

---

## 3. Cách đọc kết quả trên Giao diện

### 3.1 Thanh quyết định Cổng (Gate Banner trên cùng)

| Trạng thái Cổng | Màu sắc | Ý nghĩa & Hành động cần làm |
| :--- | :---: | :--- |
| **`REWORK`** | Đỏ | Còn ít nhất `1` lỗi **`ERROR`** bắt buộc. Phải quay lại CVAT sửa dứt điểm các lỗi này trước khi nộp job. |
| **`HOLD`** | Vàng cam | `0` lỗi `ERROR`, nhưng tỷ lệ frame có **`WARNING`** chưa duyệt `>= warn_ratio_hold` (mặc định `10%`). Cần kiểm tra từng `WARNING`: nếu sai thì sửa trên CVAT, nếu đúng hợp lệ thì bấm **"Đã xem, giữ nguyên"** kèm lý do để chuyển cổng sang `RELEASE`. |
| **`RELEASE`** | Xanh lá | `0` lỗi `ERROR` và tỷ lệ `WARNING` chưa duyệt dưới ngưỡng. Job đạt chuẩn cấu trúc & hình học, sẵn sàng nộp trên CVAT. |

### 3.2 Dải 5 chỉ số tổng quan (KPI Strip)
- **Tổng Frame:** Số lượng khung hình đọc được từ file XML.
- **Tổng Annotation:** Tổng số nhãn (`box`, `polygon`, `polyline`, `mask`) trong toàn bộ lô.
- **ERROR (Chặn):** Số lỗi chắc chắn vi phạm quy tắc/hình học (sai tên class, sai loại shape, sai kích thước ảnh, box đảo/ngoài biên, polygon tự cắt, nhiễu click chuột...).
- **WARNING Chưa duyệt:** Số cảnh báo cần mắt người xác nhận (VD: box chạm mép ảnh nhưng `truncated=false`, box hơi nhỏ, lệch sub-pixel `<= 1 px`).
- **Thời gian QC:** Tổng thời gian chạy bộ kiểm tra (tính bằng giây).

### 3.3 Tab 1 — `Kiểm định & Overlay`
- **Bộ lọc nhanh:** Lọc theo `Mức độ` (`ERROR` / `WARNING`), `Nhóm tiêu chí` (`Taxonomy`, `Geometry`, `Attributes`, `Instance_Overlap`), `Mã lỗi`, hoặc tìm theo `Frame ID` / `Annotation ID`.
- **Thẻ chi tiết lỗi (bên trái):**
  - Hiển thị `annotation_id`, `qc_category`, điều khoản guideline (`guideline_ref`), gợi ý nhóm Issue trên CVAT (`cvat_issue_type`: `UNCERTAIN_SCOPE`, `UNCERTAIN_BOUNDARY`, `ATTRIBUTE_CHECK`, `LOW_VISIBILITY`), và mô tả kèm thông số đo được.
- **Duyệt `WARNING` (lối ra cho `HOLD`):**
  - Khi chọn một dòng `WARNING`, nhập lý do (VD: *"Xe bị che một phần, hợp lệ"*) rồi bấm **"Đã xem, giữ nguyên"**. Trạng thái được lưu tách biệt tại `reports/reviewed_warnings.json` mà không đụng vào dữ liệu gốc.
- **Sao chép nội dung Issue sang CVAT:**
  - Chọn chế độ **Lỗi đang chọn** hoặc **Cả frame**, sau đó copy đoạn text trong khung mã để dán thẳng vào **Open an issue** trên CVAT.
- **Tải báo cáo:**
  - **Tải errors.csv:** Bảng phẳng chuẩn UTF-8-SIG (mở trực tiếp bằng Excel không lỗi font tiếng Việt).
  - **Tải errors.json:** File JSON chuẩn hóa kèm `config_sha256`, `summary` và danh sách chi tiết `errors`.
- **Trình xem ảnh & Overlay (bên phải):**
  - **Khung Đỏ / Vàng cam:** Nhãn đang bị báo lỗi.
  - **Lớp phủ Mask bán trong suốt (40%):** Tô màu theo bảng màu chuẩn 19 class (`Profile B`) hoặc khung `mask_bbox` màu Cyan (`Profile C`) để đối chiếu độ lệch Mask ↔ BBox.
  - **Dấu chữ thập `+` màu Đỏ:** Tọa độ điểm tự giao cắt (`location["point"]`) trên Polygon lỗi.
  - **Viền Xanh lá (`Xem trước bản sửa`):** Kết quả sửa thử hình học bằng `shapely.make_valid` để đối chiếu trực quan.
  - **`Hiện tất cả nhãn`:** Bật/tắt các nhãn bình thường xung quanh (màu xám nhạt) để dễ quan sát ngữ cảnh.
  - **`Phóng to vùng lỗi`:** Cắt cận cảnh xung quanh đối tượng lỗi để kiểm tra chi tiết.

### 3.4 Tab 2 — `Biểu đồ phân bố lỗi`
- Hiển thị biểu đồ cột số lượng lỗi theo **Mã lỗi (`error_type`)** và **Tên lớp (`class_name`)**, giúp Reviewer và Annotator nhận diện ngay nhóm lỗi lặp lại có hệ thống.

### 3.5 Tab 3 — `Thống kê nhất quán (Consistency)`
- Tổng hợp theo từng `class_name`: **Số lượng nhãn**, **Diện tích trung vị (`px²`)**, **Tỷ lệ `occluded`**, và **Tỷ lệ `truncated`** để phát hiện bất thường giữa các job.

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
