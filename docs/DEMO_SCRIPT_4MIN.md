# Kịch bản Thuyết trình Demo Day — 4 Phút (`ORCA Web IDE`)

> **Mục tiêu:** Trình bày ngắn gọn, trực quan, đúng 4 phút giá trị của **T022 — AutoQC (ORCA Web IDE)**: kiểm tra chất lượng nhãn tự động trước khi giao nộp, giúp giảm vòng trả `rejected` trên CVAT mà vẫn giữ nguyên 100% tính toàn vẹn dữ liệu gốc (**Read-Only**).

---

## Chuẩn bị trước khi lên sân khấu (30 giây)

1. Mở terminal tại thư mục gốc dự án và chạy lệnh duy nhất:
   ```powershell
   python scripts/run_demo.py
   ```
   Lệnh này tự khởi động FastAPI + `uvicorn` tại `http://127.0.0.1:8000` và tự mở trình duyệt.
2. Kiểm tra dropdown **Demo Preset** đã sẵn sàng các gói:
   - `Profile A · Mentor Test (Urban)` (hoặc `Profile A · Built-in Demo Sample`)
   - `Profile B · Mentor Test (SemSeg)`
   - `Profile C · Mentor Test (BDD100K + ins_seg)`

---

## Kịch bản chi tiết từng mốc thời gian

### 1. `0:00 – 0:30` (30 giây) — Bối cảnh & Nỗi đau thực tế
- **Lời nói gợi ý:**
  > *"Trong dự án gán nhãn dữ liệu giao thông trên CVAT (`cohort-5a`), nhóm tụi em nhận thấy rất nhiều batch bị reviewer trả `rejected` không phải vì sai ngữ nghĩa, mà vì những lỗi kỹ thuật rất nhỏ: BBox tràn mép ảnh, polygon tự cắt dạng hình nơ (bowtie), thiếu thuộc tính `occluded`, hay mask và box không khớp nhau. Kiểm tra thủ công từng frame tốn hàng giờ và rất dễ sót. Vì vậy tụi em xây dựng **ORCA** — cổng kiểm tra chất lượng tự động (AutoQC) chạy cục bộ trước khi nộp bài."*
- **Điểm nhấn:** Nêu rõ vấn đề vòng trả `rejected` trên CVAT `cohort-5a` do lỗi hình học/schema.

---

### 2. `0:30 – 2:30` (2 phút) — Demo trực tiếp trên ORCA Web IDE

#### Bước 2.1: Profile A — CVAT Urban (`0:30 – 1:45`)
1. Trên **ORCA Web IDE** (`http://127.0.0.1:8000`), chọn **Demo Preset** → `Profile A · Mentor Test (Urban)` (hoặc `Profile A · Built-in Demo Sample`) rồi bấm **Load & Run Preset**.
2. Chỉ vào thanh **Gate Decision**: hệ thống trả về **`REWORK`** (ví dụ gói Mentor Profile A: `6 ERROR`, `2 WARNING`).
3. Chọn frame lỗi polygon tự cắt (`POLYGON_SELF_INTERSECTION`, ảnh `A03`):
   - Chỉ trực tiếp vào **dấu `+` đỏ** tại tọa độ tự cắt `(420, 510)` trên ảnh overlay.
   - Bật/chỉ vào **viền xanh lá (bản sửa xem trước)** tách polygon hình nơ thành 2 tam giác hợp lệ — giúp annotator thấy ngay cách sửa mà **file gốc vẫn Read-only 100%**.
4. Bấm nút **Copy** ở mục **Issue Payload** (`JSON` / `Markdown`) để cho thấy nội dung lỗi có sẵn `frame_id`, `annotation_id`, tọa độ để dán thẳng lên CVAT Issue.
5. Chuyển sang cơ chế duyệt cảnh báo: tick xác nhận các `WARNING` hợp lệ (ví dụ xe `car` có `occluded="1"` ở `A01`, hoặc `truncated` tại biên), giải thích khi không còn `ERROR` và `WARNING` đã được duyệt dưới ngưỡng `warn_ratio_hold`, Gate tự chuyển từ `HOLD`/`REWORK` sang **`RELEASE`**.

#### Bước 2.2: Profile B & Profile C — Chứng minh đa định dạng (`1:45 – 2:30`)
1. Chọn **Demo Preset** → **`Profile B · Mentor Test (SemSeg)`** (`cvat_semantic_seg`) → bấm **Load & Run Preset**:
   - Chỉ ra hệ thống phát hiện `SEMSEG_CLASS_OVERLAP` (chồng lấn `road` & `sidewalk` cùng `z_order`), `COLOR_MAP_MISMATCH`, và `SEMSEG_UNLABELED_GAPS` — đồng thời vẫn bỏ qua đúng ca âm khó `<mask>` RLE của `car` ở `z_order="1"` đè lên `road` ở `z_order="0"`.
2. Chọn **Demo Preset** → **`Profile C · Mentor Test (BDD100K + ins_seg)`** (`bdd100k` + `10K ins_seg`) → bấm **Load & Run Preset**:
   - Chỉ ra khả năng đối chiếu chéo file JSON BDD100K với ảnh mask PNG `10K ins_seg`: bắt lỗi `MASK_BBOX_MISALIGNED` (vẽ cả `bbox` đỏ và `mask_bbox` cyan) và áp dụng tiêu chí kép `FR-06` (bỏ qua nhiễu 1 px ở vật nhỏ `person` `20×20`, nhưng bắt lỗi lệch cạnh `> 12 px` ở vật lớn `truck`).

---

### 3. `2:30 – 3:30` (1 phút) — Số liệu đánh giá & Độ phủ lỗi thật
- **Lời nói gợi ý:**
  > *"Về hiệu quả kiểm thử: trên bộ dữ liệu đối chiếu độc lập gồm 3 Profile và các ca âm khó, ORCA đạt độ phủ (Recall) 100% các nhóm lỗi hình học/schema đã định nghĩa, kiểm soát cảnh báo giả (Precision cao) nhờ ngưỡng riêng theo class (ví dụ đèn giao thông nhỏ `6×10 px` vẫn hợp lệ) và kiểm tra `occluded`/`z_order`. Thời gian QC mỗi batch chỉ tính bằng **dưới 1 giây** thay vì rà soát thủ công hàng chục phút. Quan trọng nhất: kiến trúc **Read-only 100%** — hệ thống chỉ đọc, phân tích và xuất báo cáo `CSV`/`JSON` kèm overlay, tuyệt đối không tự ý ghi đè file nhãn gốc của annotator."*
- **4 ý cần chốt:**
  1. **Recall:** Bắt đủ các lỗi hình học, taxonomy, thuộc tính, SemSeg, và Mask–BBox.
  2. **Precision:** Giảm False Positive trên ca âm khó (`traffic light` nhỏ, `occluded="1"`, `z_order`, vật nhỏ `<= 1024 px²`).
  3. **Thời gian QC:** Dưới 1 giây / batch nhỏ, tích hợp Gate tự động (`RELEASE` / `HOLD` / `REWORK` + exit code `0/10/20`).
  4. **Read-only 100%:** Không sửa đổi dữ liệu gốc; mọi thao tác duyệt `WARNING` lưu tách biệt.

---

### 4. `3:30 – 4:00` (30 giây) — Giới hạn Rule-Based & Hướng phát triển sau MVP
- **Lời nói gợi ý:**
  > *"ORCA đi theo triết lý **'máy kiểm quy tắc, người kiểm ý nghĩa'** — tức là các lỗi hình học, cấu trúc, thuộc tính và độ khớp mask–box được máy chặn triệt để, còn việc gán nhãn đúng ngữ nghĩa (ví dụ nhận nhầm xe tải thành xe buýt) vẫn cần reviewer con người. Sau MVP, hướng phát triển tiếp theo của nhóm là: (1) tích hợp gọi API CVAT tự động đẩy Issue một chạm, (2) bổ sung kiểm tra tính nhất quán theo chuỗi video (temporal consistency), và (3) hỗ trợ thêm bộ rule cảnh báo ngữ nghĩa nhẹ bằng mô hình pre-check."*

---

## Chia sẻ an toàn cho Mentor đánh giá (Local / Tailscale)

Để Mentor trực tiếp trải nghiệm **ORCA Web IDE** mà vẫn đảm bảo an toàn hệ thống:

1. **Chạy cục bộ (khuyến nghị):** Mentor clone repo / nhận thư mục dự án và chạy:
   ```powershell
   python scripts/run_demo.py
   ```
   Server mặc định chỉ bind trên `127.0.0.1:8000` (chỉ truy cập nội bộ máy).
2. **Chia sẻ từ xa qua Tailscale (nếu Demo Online):**
   - Dùng `tailscale serve` trỏ tới `http://127.0.0.1:8000` để cấp link HTTPS riêng tư chỉ trong tailnet của Mentor & nhóm (không mở port public ra Internet).
   - **Cơ chế Sandbox đường dẫn (`403 Forbidden`):** API `/api/run` chỉ cho phép đọc thư mục nằm trong `ALLOWED_DATA_ROOTS` (`tests/fixtures/` và `private/`). Mọi đường dẫn ngoài vùng cho phép đều bị chặn với mã `403`.
   - Khi chia sẻ cho người ngoài upload file tự do, có thể bật biến môi trường `ORCA_UPLOAD_ONLY=1` để khóa hoàn toàn việc nhập đường dẫn thư mục phía server (chỉ nhận file upload + preset tích hợp).
