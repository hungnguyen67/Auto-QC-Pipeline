# Kế hoạch Triển khai Kết nối CVAT Local (Read-Only Pull & Deep-Link)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tích hợp kết nối trực tiếp tới máy chủ CVAT chạy cục bộ (`http://localhost:8080` / `http://127.0.0.1:8080`) để kéo dữ liệu nhãn (`CVAT for images 1.1` XML) + ảnh frame về chạy Auto-QC tự động và mở thẳng đúng frame lỗi trên giao diện CVAT chỉ với 1 cú nhấp chuột, đảm bảo tuân thủ tuyệt đối nguyên tắc **Read-Only** (Quy tắc #6 của `cohort-5a`).

**Architecture:** Bổ sung module `src/qc_engine/integrations/cvat_client.py` sử dụng `httpx` (đã có sẵn trong `requirements.txt`) để giao tiếp với CVAT REST API v2 ở chế độ chỉ đọc (`GET`), kiểm soát chống SSRF qua danh sách host cho phép (`CVAT_ALLOWED_HOSTS`), xử lý cơ chế bất đồng bộ `202 Accepted -> 201/200` khi CVAT chuẩn bị gói xuất XML, và ánh xạ tên ảnh sang chỉ số frame (`frame_number`) để sinh URL Deep-Link. Mở rộng `app/orca_server.py` với 2 endpoint `/api/cvat/test` và `/api/cvat/pull`, đồng thời thêm khối nhập thông tin kết nối CVAT Local trong ngăn kéo cấu hình (`#sidebar`) và nút **"Mở Frame trên CVAT"** ngay trên thẻ chi tiết lỗi của Web App (`app/web/`).

**Tech Stack:** Python `>= 3.10`, `httpx >= 0.27`, FastAPI, Vanilla HTML5/CSS/ES6 (`app/web/`), `pytest`.

**Spec:** `PRODUCT.md` (Capabilities and Constraints — Strict Read-Only invariance), `PROJECT_REQUIREMENTS.md` (Mục 2.4 Tích hợp với Quy trình vận hành CVAT Cohort 5A — Quy tắc bắt buộc #6), `DESIGN.md`.

## Global Constraints

- **Bất biến Read-Only tuyệt đối (Quy tắc #6 `cohort-5a`):** Hệ thống **chỉ được phép gửi request `GET`** tới CVAT REST API (`/api/server/about`, `/api/jobs/{job_id}`, `/api/jobs/{job_id}/dataset`, `/api/jobs/{job_id}/data/meta`, `/api/jobs/{job_id}/data`). Tuyệt đối không cài đặt hoặc gọi bất kỳ phương thức `POST`/`PUT`/`PATCH`/`DELETE` nào ghi đè annotation hay tạo issue tự động lên máy chủ CVAT.
- **Chống SSRF (Host Allowlist):** Chỉ cho phép kết nối tới các host nằm trong biến môi trường `CVAT_ALLOWED_HOSTS` (mặc định: `127.0.0.1,localhost,host.docker.internal`). Mọi URL trỏ ra internet công cộng hoặc IP nội bộ ngoài danh sách phải bị chặn với mã lỗi HTTP `403`.
- **Bảo mật thông tin xác thực:** Token CVAT (`Authorization: Token <token>`) chỉ nhận qua header `X-CVAT-Token` hoặc biến môi trường `CVAT_LOCAL_TOKEN`; không bao giờ lưu xuống file JSON/log hay trả ngược trong response API.
- **Chế độ Cloud an toàn:** Khi biến môi trường `ORCA_UPLOAD_ONLY=1` bật (ví dụ trên Render), các endpoint `/api/cvat/*` phải trả về HTTP `403` với thông báo rõ ràng rằng kết nối CVAT Local chỉ khả dụng khi chạy cục bộ.
- **Không thêm thư viện ngoài:** Tận dụng `httpx>=0.27` đã khai báo sẵn trong `requirements.txt`; không thêm icon emoji vào HTML/CSS/JS.

## Review Focus

- **CVAT trả `202 Accepted` khi xuất dataset lần đầu:** Endpoint `/api/jobs/{id}/dataset?...` trên CVAT v2 trả mã `202` trong lúc đóng gói nền trước khi trả `201`/`200` kèm payload ZIP/XML; client phải lặp chờ có giới hạn (`max_polls`, `poll_interval_s`) và ném lỗi `CVATExportTimeoutError` rõ ràng nếu quá hạn thay vì đọc body rỗng làm hỏng XML parser.
- **Gói tải về từ CVAT là file `.zip` thay vì `.xml` trần:** CVAT v2 thường đóng gói `annotations.xml` bên trong một file ZIP khi tải dataset; hàm giải nén trong bộ nhớ phải kiểm tra chữ ký ZIP, chỉ đọc đúng entry `annotations.xml` và chặn ZIP bomb (giới hạn kích thước giải nén tối đa `50 MB`).
- **Lệch chỉ số `frame_number` trên Job chia nhỏ (Multi-Job Task):** Một Task trên CVAT có nhiều Job thì Job thứ 2 có thể bắt đầu từ `start_frame = 100`; URL mở CVAT phải tính đúng chỉ số frame toàn cục từ `data/meta` (`start_frame + local_idx`) để nhảy đúng ảnh trên trình duyệt.
- **Chặn chuyển hướng HTTP (Redirect SSRF Bypass):** Một máy chủ cục bộ độc hại có thể trả `302 Redirect` sang địa chỉ ngoài allowlist; `httpx.Client` bắt buộc tắt `follow_redirects=False`.
- **CVAT Local đang tắt hoặc sai Token:** Khi `http://localhost:8080` không phản hồi (`httpx.ConnectError`) hoặc trả `401/403`, `/api/cvat/test` và `/api/cvat/pull` phải trả HTTP `502` / `401` kèm thông báo tiếng Việt/Anh dễ hiểu thay vì `500 Internal Server Error`.

---

### Task 1: Xây dựng Bộ kết nối CVAT Local Read-Only (`src/qc_engine/integrations/cvat_client.py`)

**Files:**
- Create: `src/qc_engine/integrations/__init__.py`
- Create: `src/qc_engine/integrations/cvat_client.py`
- Test: `tests/test_cvat_client.py`

**Interfaces:**
- Consumes: `httpx.Client` (`httpx>=0.27`), biến môi trường `CVAT_ALLOWED_HOSTS`.
- Produces:
  - Exceptions: `CVATClientError`, `CVATForbiddenHostError`, `CVATAuthError`, `CVATExportTimeoutError`.
  - `@dataclass(frozen=True) class CVATJobMeta`: `job_id: int`, `task_id: int`, `stage: str`, `state: str`, `start_frame: int`, `stop_frame: int`, `frame_index_by_name: dict[str, int]`.
  - `validate_cvat_base_url(base_url: str, allowed_hosts: Optional[set[str]] = None) -> str` (chuẩn hóa scheme `http`/`https`, bỏ dấu `/` cuối, kiểm tra hostname thuộc `allowed_hosts`).
  - `build_cvat_frame_url(base_url: str, task_id: int, job_id: int, frame_number: int) -> str` -> `f"{base_url}/tasks/{task_id}/jobs/{job_id}?frame={frame_number}"`.
  - `class CVATLocalClient`:
    - `__init__(self, base_url: str, token: Optional[str] = None, timeout_s: float = 15.0, transport: Optional[httpx.BaseTransport] = None)`
    - `check_connection(self) -> dict[str, str]` (gọi `GET /api/server/about`, trả `{"name": ..., "version": ...}`)
    - `fetch_job_meta(self, job_id: int) -> CVATJobMeta` (gọi `GET /api/jobs/{job_id}` và `GET /api/jobs/{job_id}/data/meta`)
    - `export_job_cvat_xml(self, job_id: int, max_polls: int = 20, poll_interval_s: float = 0.5, max_xml_bytes: int = 50 * 1024 * 1024) -> bytes` (gọi `GET /api/jobs/{job_id}/dataset?format=CVAT%20for%20images%201.1&action=download`, lặp khi gặp `202`, tự bóc `annotations.xml` nếu payload là ZIP)
    - `fetch_frame_image(self, job_id: int, frame_number: int) -> bytes` (gọi `GET /api/jobs/{job_id}/data?type=frame&quality=compressed&number={frame_number}`)

- [ ] **Step 1: Viết bộ unit test thất bại trong `tests/test_cvat_client.py` với `httpx.MockTransport`**

Kiểm tra đủ 6 kịch bản (bao gồm toàn bộ mục trong `Review Focus`):
1. `test_validate_cvat_base_url_blocks_non_local_hosts`: `"http://localhost:8080/"` hợp lệ -> `"http://localhost:8080"`; `"https://app.cvat.ai"` hoặc `"http://169.254.169.254"` ném `CVATForbiddenHostError`.
2. `test_client_disallows_redirects_and_sends_token_header`: mock trả `302` -> ném `CVATClientError`; kiểm tra header `Authorization == "Token secret123"` và `request.method == "GET"`.
3. `test_export_job_cvat_xml_polls_202_and_unpacks_zip`: lần gọi 1 & 2 trả `202`, lần gọi 3 trả `200` kèm bytes `.zip` chứa `annotations.xml` -> trả đúng nội dung XML gốc.
4. `test_export_job_cvat_xml_raises_timeout_and_zip_bomb_guard`: vượt `max_polls=2` ném `CVATExportTimeoutError`; file `annotations.xml` vượt `max_xml_bytes` ném `CVATClientError`.
5. `test_fetch_job_meta_computes_global_frame_numbers_with_start_frame`: `start_frame=100`, `frames=[{"name": "A01.jpg"}, {"name": "A02.jpg"}]` -> `frame_index_by_name == {"A01.jpg": 100, "A02.jpg": 101}` và `build_cvat_frame_url(...) == "http://localhost:8080/tasks/7/jobs/12?frame=101"`.
6. `test_auth_401_raises_cvat_auth_error`: mock trả `401` -> ném `CVATAuthError`.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_cvat_client.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError: No module named 'qc_engine.integrations'`).

- [ ] **Step 3: Triển khai `src/qc_engine/integrations/cvat_client.py` và `__init__.py`**

Sử dụng `urllib.parse.urlsplit` để xác thực scheme/hostname, `httpx.Client(follow_redirects=False, timeout=timeout_s)` chỉ gọi `.get(...)`, và `zipfile.ZipFile(io.BytesIO(raw_bytes))` kiểm tra `ZipInfo.file_size <= max_xml_bytes` trước khi `.read("annotations.xml")`.

- [ ] **Step 4: Chạy lại test để xác nhận PASS**

Chạy: `pytest tests/test_cvat_client.py -v`
Kỳ vọng: PASS (6/6 test).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/integrations/__init__.py src/qc_engine/integrations/cvat_client.py tests/test_cvat_client.py
git commit -m "feat(cvat): add read-only local CVAT v2 client with SSRF and ZIP guards"
```

---

### Task 2: Mở rộng API Máy chủ FastAPI cho CVAT Local (`app/orca_server.py`)

**Files:**
- Modify: `app/orca_server.py`
- Test: `tests/test_orca_cvat_api.py`

**Interfaces:**
- Consumes: `CVATLocalClient`, `CVATJobMeta`, `build_cvat_frame_url`, và các lỗi từ Task 1.
- Produces:
  - Pydantic request models trong `app/orca_server.py`:
    - `CVATConnectionRequest(base_url: str = "http://localhost:8080")`
    - `CVATPullRunRequest(base_url: str = "http://localhost:8080", job_id: int, profile: str = "cvat_bbox_polygon_polyline", fetch_images: bool = True, tolerance_px: float = 1.0, min_width_px: float = 8.0, iou_error_threshold: float = 0.90, warn_ratio_hold_pct: float = 10.0)`
  - `POST /api/cvat/test` (nhận `CVATConnectionRequest` + header tùy chọn `X-CVAT-Token`): trả `{"ok": True, "cvat_version": str, "base_url": str}`.
  - `POST /api/cvat/pull` (nhận `CVATPullRunRequest` + header tùy chọn `X-CVAT-Token`): kéo XML + ảnh frame (lưu ảnh tạm theo phiên trong `tempfile.TemporaryDirectory` gắn vòng đời `_SESSION_CACHE` để render overlay, không ghi vào thư mục dữ liệu gốc), chạy `run_qc`, trả payload giống hệt `POST /api/run` cộng thêm trường `cvat_context: {"base_url": str, "task_id": int, "job_id": int, "frame_urls": dict[str, str]}`.

- [ ] **Step 1: Viết bộ test API thất bại trong `tests/test_orca_cvat_api.py`**

Kiểm tra 5 kịch bản bằng `fastapi.testclient.TestClient` + monkeypatch `CVATLocalClient`:
1. `test_cvat_endpoints_blocked_in_upload_only_mode`: đặt `ORCA_UPLOAD_ONLY=1` -> cả `/api/cvat/test` và `/api/cvat/pull` trả `403`.
2. `test_cvat_test_rejects_external_url_with_403`: gửi `base_url="https://cvat.org"` -> trả `403`.
3. `test_cvat_test_maps_unreachable_and_401_cleanly`: mock `httpx.ConnectError` -> trả `502`; mock `CVATAuthError` -> trả `401`; không rò rỉ giá trị `X-CVAT-Token` trong body JSON.
4. `test_cvat_pull_runs_qc_and_returns_frame_deep_links`: dùng XML mẫu từ `tests/fixtures/demo_sample/annotations.xml`, kiểm tra response `200`, có `session_id`, `gate_decision`, `cvat_context.frame_urls` khớp từng `frame_id`, và gọi tiếp `GET /api/overlay/{session_id}?error_index=0` trả ảnh PNG `200`.
5. `test_session_eviction_cleans_temp_cvat_frame_dir`: khi phiên bị đẩy khỏi `_SESSION_CACHE` (`MAX_CACHED_SESSIONS`), thư mục tạm chứa frame tải từ CVAT được dọn sạch.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_orca_cvat_api.py -v`
Kỳ vọng: FAIL (`404 Not Found` cho `/api/cvat/test` và `/api/cvat/pull`).

- [ ] **Step 3: Cài đặt `/api/cvat/test`, `/api/cvat/pull` và quản lý thư mục ảnh tạm theo phiên trong `app/orca_server.py`**

Mở rộng `CachedSession` với `temp_dir: Optional[tempfile.TemporaryDirectory[str]] = None` (gọi `.cleanup()` khi xóa phiên cũ khỏi `_SESSION_CACHE`), đọc token ưu tiên từ `X-CVAT-Token` rồi mới tới `os.environ.get("CVAT_LOCAL_TOKEN", "")`.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_orca_cvat_api.py tests/test_orca_server.py -v`
Kỳ vọng: PASS toàn bộ.

- [ ] **Step 5: Commit**

```bash
git add app/orca_server.py tests/test_orca_cvat_api.py
git commit -m "feat(api): add /api/cvat/test and /api/cvat/pull read-only endpoints"
```

---

### Task 3: Giao diện Kết nối CVAT Local & Nút Deep-Link Mở Frame trên Web App (`app/web/`)

**Files:**
- Modify: `app/web/index.html`
- Modify: `app/web/app.js`
- Modify: `app/web/styles.css`
- Modify: `tests/test_orca_ui_assets.py`

**Interfaces:**
- Consumes: `POST /api/cvat/test`, `POST /api/cvat/pull` (trả `cvat_context.frame_urls`), hệ thống thiết kế trong `DESIGN.md`.
- Produces:
  - Các phần tử DOM mới trong `#sidebar` (`app/web/index.html`): `#input-cvat-url` (mặc định `http://localhost:8080`), `#input-cvat-job-id`, `#input-cvat-token` (`type="password"`, `autocomplete="off"`), `#btn-cvat-test`, `#btn-cvat-pull`, `#cvat-conn-status`.
  - Nút hành động `#btn-open-cvat-frame` (`<a target="_blank" rel="noopener noreferrer">`) trong `#inspector-content`: chỉ hiện khi `state.cvatContext?.frame_urls?.[activeFrameId]` tồn tại, nhấp vào mở đúng tab CVAT tại `?frame=<n>`.

- [ ] **Step 1: Bổ sung kiểm tra landmark CVAT trong `tests/test_orca_ui_assets.py`**

Thêm kiểm thử `test_cvat_local_landmarks_and_bindings_present` xác nhận `input-cvat-url`, `input-cvat-job-id`, `input-cvat-token`, `btn-cvat-test`, `btn-cvat-pull`, `btn-open-cvat-frame` có trong `index.html`, `/api/cvat/test` + `/api/cvat/pull` + `X-CVAT-Token` có trong `app.js`, và toàn bộ `index.html`, `styles.css`, `app.js` vẫn không chứa ký tự emoji.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_orca_ui_assets.py -v`
Kỳ vọng: FAIL (thiếu các ID CVAT mới).

- [ ] **Step 3: Cập nhật `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`**

Đặt nhóm `"CVAT Local (Read-Only)"` gọn trong `#sidebar`, hỗ trợ song ngữ VI/EN đồng bộ với từ điển `I18N` hiện có trong `app.js`, gửi token qua header `X-CVAT-Token` (chỉ giữ trong RAM phiên trình duyệt, không lưu `localStorage`), và cập nhật `href` của `#btn-open-cvat-frame` mỗi khi đổi lỗi hoặc đổi frame.

- [ ] **Step 4: Chạy toàn bộ bộ test dự án để xác nhận PASS**

Chạy: `pytest -q`
Kỳ vọng: Toàn bộ test cũ và mới đều PASS, 0 lỗi, 0 emoji.

- [ ] **Step 5: Commit**

```bash
git add app/web/index.html app/web/app.js app/web/styles.css tests/test_orca_ui_assets.py
git commit -m "feat(ui): add local CVAT pull controls and 1-click frame deep-link"
```
