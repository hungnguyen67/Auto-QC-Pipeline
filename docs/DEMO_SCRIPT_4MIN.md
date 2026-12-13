# Kịch bản Thuyết trình Demo Day — 4 Phút (`T022 Auto-QC`)

> **Mục tiêu:** Trình bày trực quan, đúng 4 phút giá trị cốt lõi của **T022 Auto-QC** (*Observatory Coordinate Atlas*): kiểm định chất lượng nhãn tiền nộp **Rule-Based** cho **CVAT (`cohort-5a`)** và **BDD100K**, kết hợp quy trình **3 vai trò (QC — Lead — Annotator)**, **Hermes Copilot (Read-Only)** và kết nối **CVAT Jobs Hub**, giúp loại bỏ vòng trả `rejected` mà vẫn giữ **100% Read-Only** dữ liệu gốc.

---

## Chuẩn bị trước khi lên sân khấu (30 giây)

1. **Chọn môi trường demo:**
   - **Bản Deploy Public (khuyến nghị khi trình chiếu):** Mở **`https://t022-demo.duckdns.org/`** *(nếu chưa redeploy bản vá Landing ở PR #10, mở thẳng **`https://t022-demo.duckdns.org/?role`**)*.
   - **Hoặc chạy cục bộ:** Mở terminal tại thư mục gốc dự án và chạy:
     ```bash
     .venv/bin/python scripts/run_demo.py --no-browser --port 8000
     ```
2. Mở sẵn tab trình duyệt ở chế độ **Incognito / Ctrl+Shift+R** tại `https://t022-demo.duckdns.org/` (hoặc `http://127.0.0.1:8000/`).
3. Kiểm tra nhanh các yếu tố demo đã sẵn sàng:
   - **3 UAT Presets** trong ngăn kéo **Bộ dữ liệu & Presets**:
     - `Profile A · Mentor Test (Urban)` (hoặc `Profile A · Built-in Demo Sample`)
     - `Profile B · Mentor Test (SemSeg)`
     - `Profile C · Mentor Test (BDD100K + ins_seg)`
   - Trên `/?role=Lead`, nếu hộp thư ca khó đang trống, dùng nút 1 chạm **`Tải ca mẫu demo`** trước hoặc ngay trên sân khấu.
   - *(Tùy chọn)* Nếu demo **Hermes Live LLM** (`HERMES · qwen/qwen3.8-27b`), đảm bảo `~/.hermes/config.yaml` hoặc `HERMES_API_KEY` đã nạp; nếu không, hệ thống tự chạy fallback tất định (`HERMES · LOCAL`) không lỗi.

---

## Kịch bản chi tiết từng mốc thời gian

### 1. `0:00 – 0:30` (30 giây) — Bối cảnh, Nỗi đau & Landing Page tương tác
- **Thao tác màn hình:**
  1. Đứng tại **Landing Page (`https://t022-demo.duckdns.org/` hoặc `http://127.0.0.1:8000/`)** — kéo nhẹ hộp nhãn trên khung ảnh mẫu `hero-frame.jpg` (`G01_B001.jpg`) để thấy tem trạng thái `Rework` phản hồi trực tiếp.
  2. Bấm nút **`Vào ứng dụng` (`Enter App`)** để chuyển sang màn hình **Chọn vai trò (`/?role`)** gồm 3 bàn làm việc: **QC**, **Annotator**, **Lead** → chọn **QC (`/?role=QC`)**.
- **Lời nói gợi ý:**
  > *"Trong dự án gán nhãn giao thông trên CVAT (`cohort-5a`), rất nhiều batch bị trả `rejected` không phải vì sai ngữ nghĩa, mà vì những lỗi kỹ thuật nhỏ dễ sót bằng mắt: BBox tràn biên, polygon tự cắt dạng hình nơ (bowtie), thiếu `occluded`, hay mask–box lệch nhau. Nhóm tụi em xây dựng **T022 Auto-QC** — hệ thống pre-flight kiểm tra 100% tất định, Read-Only tuyệt đối trước khi Annotator bấm Finish the job."*

---

### 2. `0:30 – 2:15` (1 phút 45 giây) — Luồng QC (`/?role=QC`): Quét Preset, Quick-Peek & Soi lỗi

#### Bước 2.1: Nạp Preset & Tổng quan Chronometer (`0:30 – 1:15`)
1. Trên **QC Desk (`/?role=QC`)**, bấm **`Bộ dữ liệu & Presets`** trên Masthead để mở ngăn kéo cấu hình (`#sidebar`).
2. Chọn **`Profile A · Mentor Test (Urban)`** (hoặc `Profile C · BDD100K + ins_seg`) — chỉ vào phần **xem trước metadata inline** bên dưới select → bấm **`Tải Preset`**.
3. Chỉ vào **Observatory Chronometer Health Band** (vòng tròn tỷ lệ đạt 360° + 4 chỉ số KPI), **Release Gate (`REWORK` · EXIT 20)** ở thanh Rail trái và bảng **Phân tích theo Rule / Class**.

#### Bước 2.2: Frame Quick-Peek Modal & Inspect Workbench (`1:15 – 1:50`)
1. Bấm vào một frame lỗi trong **Frame QC Strip** → mở cửa sổ nổi **Frame Quick-Peek** (lọc trạng thái, sắp xếp 5 chế độ, xem ảnh overlay trực tiếp) → bấm **`Mở trong Soi lỗi`**.
2. Trong **Inspect Workbench (`1280×720`)**:
   - Chỉ vào bộ lọc mặc định **`Frame này`** (chỉ hiển thị đúng lỗi của frame đang soi; có thể bấm **`Tất cả frame`** bất cứ lúc nào).
   - Chọn lỗi `POLYGON_SELF_INTERSECTION`, bật **`Repair`** để xem trước đường tách polygon xanh lá trong khi **file gốc vẫn Read-Only 100%**.
   - Bấm **`Copy Issue (C)`** (`CVAT Text` / `JSON` / `Markdown`) để lấy ngay payload có `frame_id`, `annotation_id`, tọa độ dán lên CVAT.

#### Bước 2.3: Chứng minh đa định dạng Profile B & C (`1:50 – 2:15`)
- Mở lại **`Bộ dữ liệu & Presets`** chọn nhanh **`Profile B · Mentor Test (SemSeg)`** (bắt chồng lấn class `SEMSEG_CLASS_OVERLAP`, `COLOR_MAP_MISMATCH`, `SEMSEG_UNLABELED_GAPS` nhưng bỏ qua đúng ca `<mask>` RLE khác `z_order`) và/hoặc nhắc lại **`Profile C (BDD100K + 10K ins_seg)`** (bắt `MASK_BBOX_MISALIGNED` theo tiêu chí kép vật nhỏ vs vật lớn).

---

### 3. `2:15 – 3:30` (1 phút 15 giây) — Phối hợp Lead & Annotator + Hermes Copilot & CVAT Hub

#### Bước 3.1: Lead Adjudication Desk (`/?role=Lead`) (`2:15 – 2:55`)
1. Chuyển vai trò sang **Lead (`/?role=Lead`)** *(nếu hộp thư trống, bấm **`Tải ca mẫu demo`**)*.
2. Chọn một ca đang mở (ví dụ `C-bc8993ca · BBOX_TOO_SMALL`) — chỉ vào 3 cột: **Hàng đợi ca**, **Luồng trao đổi**, và **Tiền lệ tương tự** (`/api/precedents`).
3. Bấm **`Gợi ý phán quyết (Hermes)`** (huy hiệu `HERMES · qwen/qwen3.8-27b` hoặc `HERMES · LOCAL`) → Hermes tự đối chiếu câu hỏi + tiền lệ để đề xuất quyết định (`INVALID` / `NEEDS_CHANGE` / `VALID`) và điền sẵn giải thích theo guideline.
4. Lead rà soát, bấm **`Chốt phán quyết`** → ca chuyển sang **`RULED`**, tự lưu vào **Tab 2: Sổ tiền lệ (Precedents)** và cập nhật số liệu ở **Tab 3: Guideline & Chỉ số**.

#### Bước 3.2: Annotator Workbench & CVAT Jobs Hub (`/?role=Annotator`) (`2:55 – 3:30`)
1. Chuyển vai trò sang **Annotator (`/?role=Annotator`)**:
   - Ở **Tab 1 (`Ca cần sửa & Phản hồi`)**, chỉ vào **Thẻ Tọa độ sửa nhanh trên CVAT**, nút **`Sao chép CVAT Issue Payload`** và bấm **`Hướng dẫn sửa CVAT (Hermes)`** để nhận từng bước sửa thủ công chuẩn Read-Only Cohort 5A.
   - Chuyển sang **Tab 2 (`Kết nối CVAT`)**: nhập URL CVAT (`http://127.0.0.1:8080` hoặc `https://cvat.edufun.ai` + API Token), bấm **`Kết nối & Tải danh sách Jobs CVAT`** → hiển thị danh sách Jobs cuộn gọn với nút **`Quét thử Auto-QC`** (chạy pre-flight kiểm tra cổng `RELEASE/HOLD/REWORK`) và **`Mở trên CVAT ↗` / `Mở frame ↗`** để sửa trực tiếp trên CVAT.

---

### 4. `3:30 – 4:00` (30 giây) — Kết quả đánh giá, Read-Only & Tổng kết
- **Lời nói gợi ý:**
  > *"Tóm lại, **T022 Auto-QC** đạt độ phủ 100% các nhóm lỗi hình học, schema, SemSeg và Mask–BBox trên bộ UAT 3 Profile, kiểm soát False Positive bằng ngưỡng theo class và `occluded`/`z_order`, thời gian quét dưới 1 giây/batch. Quan trọng nhất là triết lý **'Máy kiểm quy tắc, người kiểm ý nghĩa'** và **Read-Only 100%** theo Rule #6 của Cohort 5A: Auto-QC phát hiện, **Hermes Copilot** hỗ trợ Lead chốt tiền lệ & hướng dẫn Annotator sửa đúng trên CVAT, rồi QC quét lại cho tới khi đạt cổng **`RELEASE` (exit 0)**."*
- **4 điểm nhấn chốt hạ:**
  1. **Deterministic & Fast:** Rule Engine tái lập 100%, dưới 1 giây, Gate 3 trạng thái (`REWORK` / `HOLD` / `RELEASE`).
  2. **End-to-End 3 Vai trò:** Tách bạch rõ **QC** (`/?role=QC`), **Lead** (`/?role=Lead`), và **Annotator** (`/?role=Annotator`).
  3. **Hermes In-App Copilot (Read-Only):** Hỗ trợ soạn phán quyết Lead & hướng dẫn sửa CVAT (Groq LLM + fallback tất định).
  4. **Strict Read-Only & CVAT Hub:** Liệt kê Job + Pre-Flight Check + Deep-link frame trên CVAT, không bao giờ ghi đè file gốc hay đẩy ngược dữ liệu lên CVAT.

---

## Chia sẻ & Triển khai An toàn (DuckDNS / Render / Local / Tailscale)

1. **Bản Demo Public (`https://t022-demo.duckdns.org/`):**
   - Đã bật sẵn **Hermes Live LLM** (`qwen/qwen3.8-27b` qua Groq), đầy đủ **3 bàn làm việc (QC / Lead / Annotator)** và **CVAT Jobs Hub**.
2. **Chạy cục bộ (khi muốn demo offline/riêng tư):**
   ```bash
   .venv/bin/python scripts/run_demo.py --no-browser --port 8000
   ```
   Mặc định bind `127.0.0.1:8000`; CVAT cho phép cục bộ (`127.0.0.1`, `localhost`) và `https://cvat.edufun.ai`.
3. **Triển khai Cloud trên Render (`render.yaml`):**
   - Bật sẵn `ORCA_UPLOAD_ONLY=1` (khóa đọc đường dẫn server), `ORCA_ALLOW_CVAT=1`, `CVAT_ALLOW_PUBLIC_HTTPS=1` (cho phép kết nối tới CVAT HTTPS công khai như `https://cvat.edufun.ai`), và `HERMES_LLM_BASE_URL` / `HERMES_MODEL=qwen/qwen3.8-27b` (chỉ cần nhập `HERMES_API_KEY` trong Render Dashboard → Environment).
4. **Chia sẻ nội bộ qua Tailscale (tùy chọn):**
   - Dùng `tailscale serve` trỏ tới `http://127.0.0.1:8000` để cấp HTTPS riêng tư cho Mentor. API `/api/run` luôn sandbox đường dẫn trong `ALLOWED_DATA_ROOTS` (`tests/fixtures/` và `private/`), chặn ngoài vùng với mã `403`.
