# Kế hoạch Tích hợp NousResearch Hermes Agent với Hệ thống T022 Auto-QC

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kết nối nền tảng **Hermes Agent** (`NousResearch/hermes-agent`) với lõi kiểm định tất định `src/qc_engine/` thông qua một **MCP Server chuẩn `stdio`** và gói kỹ năng **`SKILL.md` (`t022-autoqc`)**, giúp Annotator và Reviewer có trợ lý hội thoại tự động chạy QC, giải thích nguyên nhân lỗi theo đúng Guideline Cohort 5A / BDD100K, soạn nội dung mở CVAT Issue và ghi nhớ các mẫu lỗi lặp lại giữa các ca gán nhãn.

**Architecture:** Giữ nguyên triết lý cốt lõi của T022 (*"Máy kiểm quy tắc, người kiểm ý nghĩa"*): mọi phép tính hình học, IoU, Polygon tự cắt và quyết định cổng `REWORK`/`HOLD`/`RELEASE` vẫn do `qc_engine` thực thi tất định 100%; **Hermes Agent** đóng vai trò tầng điều phối hội thoại, giải thích ngữ cảnh và bộ nhớ dài hạn (`~/.hermes/`). Dự án bổ sung một máy chủ MCP giao thức JSON-RPC 2.0 qua `stdio` (`src/qc_engine/mcp_server.py`, không cần cài thêm thư viện ngoài), một gói kỹ năng chuẩn mở `integrations/hermes/t022-autoqc/SKILL.md` (tải theo ngữ cảnh khi gọi `/t022-autoqc` trong `hermes chat`), cùng script cài đặt an toàn `scripts/setup_hermes_agent.py` tự động đăng ký `mcp_servers.t022_autoqc` vào `~/.hermes/config.yaml`.

**Tech Stack:** Python `>= 3.10`, JSON-RPC 2.0 (`stdio` MCP Protocol), PyYAML (`configs/qc_config.yaml` & `~/.hermes/config.yaml`), NousResearch Hermes Agent (`hermes` CLI, MCP Client, Open Skills `SKILL.md`), `pytest`.

**Spec:** `PRODUCT.md` (Product Principles & Read-Only invariance), `PROJECT_REQUIREMENTS.md` (Mục 2.4 Năm nhóm Issue chuẩn Cohort 5A & Mục 4 Mô hình dữ liệu), tài liệu kiến trúc MCP & Skills của [NousResearch/hermes-agent](https://github.com/nousresearch/hermes-agent).

## Global Constraints

- **Không để LLM bịa số liệu hình học:** Hermes Agent bắt buộc lấy kết quả kiểm định từ các tool MCP của `qc_engine` (`t022_run_qc`, `t022_inspect_finding`); mọi con số diện tích, `IoU`, tọa độ, số lỗi và trạng thái Gate phải khớp tuyệt đối với kết quả tất định của `qc_engine`.
- **Bảo toàn Read-Only & Sandboxing:** Máy chủ MCP `qc_engine.mcp_server` chỉ đọc dữ liệu trong các thư mục thuộc `ALLOWED_DATA_ROOTS` (`tests/fixtures/`, `private/`, hoặc thư mục được khai báo tường minh qua biến môi trường `T022_EXTRA_DATA_ROOTS`); từ chối mọi đường dẫn ngoài vùng cho phép và tuyệt đối không sửa file ảnh/nhãn gốc.
- **Tương thích kênh `stdio` sạch của MCP:** Mọi gói tin giao thức MCP đi trên `sys.stdout` phải là từng dòng JSON-RPC hợp lệ duy nhất; bất kỳ log chẩn đoán hoặc cảnh báo thư viện nào bắt buộc ghi sang `sys.stderr` để không làm vỡ bộ đọc MCP của `hermes chat` / `hermes gateway`.
- **Không phá cấu hình `~/.hermes/config.yaml` sẵn có của người dùng:** Script cài đặt phải tạo bản sao lưu `config.yaml.bak` trước khi gộp khóa `mcp_servers.t022_autoqc` và hỗ trợ cờ `--dry-run`.

## Review Focus

- **Nhiễu `stdout` làm gãy kết nối MCP của Hermes:** Nếu bất kỳ hàm nào trong `qc_engine` hoặc OpenCV/NumPy in cảnh báo ra `stdout` trong lúc xử lý `tools/call`, Hermes MCP client sẽ báo lỗi parse JSON; `mcp_server.py` phải chuyển hướng `contextlib.redirect_stdout(sys.stderr)` quanh toàn bộ lời gọi nghiệp vụ và chỉ ghi frame JSON-RPC ra luồng `stdout` gốc.
- **Đường dẫn leo thang thư mục (`../`) từ lời gọi tool của LLM:** Khi Agent truyền `input_path="../../etc/passwd"` hoặc `"C:/Windows/win.ini"`, tool `t022_run_qc` phải trả kết quả lỗi có cấu trúc `isError: True` với thông điệp từ chối sandbox thay vì đọc file hoặc làm sập tiến trình MCP server.
- **Gói JSON trả về quá lớn làm tràn Context Window của Hermes:** Một lô dữ liệu lớn có hàng nghìn lỗi nếu trả nguyên danh sách trong 1 lần gọi `t022_run_qc` sẽ làm tràn cửa sổ ngữ cảnh; tool `t022_run_qc` phải giới hạn `max_findings` (mặc định `50`, tối đa `200`), luôn trả đầy đủ `summary` + `gate_decision` + `session_id` và cho phép phân trang/tra cứu sâu qua `t022_inspect_finding`.
- **Gói `~/.hermes/config.yaml` chưa tồn tại hoặc đang rỗng (`None` khi `yaml.safe_load`):** `scripts/setup_hermes_agent.py` phải khởi tạo cấu trúc từ điển hợp lệ ngay cả khi file chưa tồn tại hoặc chỉ chứa dòng trống/comment.
- **Đóng luồng `stdin` đột ngột khi thoát `hermes chat`:** Vòng lặp `stdio` phải kết thúc êm với mã thoát `0` khi gặp `EOF` hoặc `KeyboardInterrupt`, không treo tiến trình Python mồ côi trên Windows/Linux.

---

### Task 1: Máy chủ MCP Chuẩn `stdio` cho Lõi T022 Auto-QC (`src/qc_engine/mcp_server.py`)

**Files:**
- Create: `src/qc_engine/mcp_server.py`
- Test: `tests/test_mcp_server.py`

**Interfaces:**
- Consumes: `load_config`, `run_qc`, `CVATXMLParser`, `BDD100KParser`, `normalize_frames`, `load_reviewed_warnings` từ `src/qc_engine/`.
- Produces:
  - `class T022MCPServer`:
    - `handle_request(self, message: dict[str, Any]) -> Optional[dict[str, Any]]` (xử lý `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`).
    - Đăng ký 4 MCP tools với JSON Schema đầu vào chặt chẽ:
      1. `t022_list_profiles()` -> danh sách profile, định dạng, ngưỡng mặc định và danh sách `presets` hiện có.
      2. `t022_run_qc(preset_id: str = "", input_path: str = "", images_dir: str = "", ins_seg_dir: str = "", profile: str = "cvat_bbox_polygon_polyline", dataset_format: str = "cvat_xml", max_findings: int = 50)` -> trả `session_id`, `gate_decision`, `summary`, `total_errors_returned`, `errors` (đã cắt theo `max_findings`).
      3. `t022_inspect_finding(session_id: str, error_index: int, output_mode: str = "markdown")` -> trả chi tiết `ErrorRecord`, `metrics`, `guideline_ref`, `cvat_issue_type` và văn bản CVAT Issue dựng sẵn.
      4. `t022_acknowledge_warning(session_id: str, error_index: int, acknowledged: bool = True, reason: str = "")` -> cập nhật `reviewed_warnings.json` (chỉ áp dụng cho `WARNING`, từ chối `ERROR`), tính lại và trả `gate_decision` mới.
  - `serve_stdio(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int` và CLI `python -m qc_engine.mcp_server`.

- [ ] **Step 1: Viết bộ unit test thất bại trong `tests/test_mcp_server.py`**

Kiểm tra 6 kịch bản:
1. `test_mcp_initialize_and_tools_list`: gửi `initialize` -> nhận `protocolVersion` và `serverInfo.name == "t022-autoqc"`; gửi `tools/list` -> trả đúng 4 tool kèm `inputSchema`.
2. `test_mcp_run_qc_with_demo_preset_and_inspect_finding`: gọi `t022_run_qc(preset_id="demo_a_sample")` -> nhận `gate_decision == "REWORK"` và `session_id`; gọi tiếp `t022_inspect_finding(session_id, error_index=0, output_mode="markdown")` -> chứa `[Auto-QC]` và `cvat_issue_type`.
3. `test_mcp_run_qc_truncates_findings_to_max_findings`: đặt `max_findings=2` -> mảng `errors` dài tối đa `2` nhưng `summary.total_findings` vẫn phản ánh tổng số lỗi thật của cả lô.
4. `test_mcp_blocks_path_outside_allowed_roots`: gọi `t022_run_qc(input_path="C:/Windows/system.ini")` -> trả kết quả MCP `isError == True` và không ném exception chưa bắt.
5. `test_mcp_acknowledge_warning_rejects_error_severity_and_updates_warning`: gọi trên dòng `ERROR` -> `isError == True`; gọi trên dòng `WARNING` (dùng thư mục `tmp_path` cho `reviewed_warnings.json`) -> cập nhật thành công và trả `gate_decision` mới.
6. `test_serve_stdio_redirects_stray_prints_away_from_stdout`: giả lập hàm nội bộ gọi `print("debug noise")` trong lúc chạy tool, kiểm tra `stdout` chỉ chứa đúng chuỗi JSON-RPC hợp lệ trên từng dòng và `EOF` trả mã `0`.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_mcp_server.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError: No module named 'qc_engine.mcp_server'`).

- [ ] **Step 3: Triển khai `src/qc_engine/mcp_server.py`**

Cài đặt `T022MCPServer` và `serve_stdio` sử dụng `contextlib.redirect_stdout(sys.stderr)` khi thực thi mọi lời gọi tool, kiểm tra đường dẫn qua `.resolve().is_relative_to(...)` với `ALLOWED_DATA_ROOTS` + `T022_EXTRA_DATA_ROOTS`, và lưu đệm tối đa 16 phiên QC trong bộ nhớ.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_mcp_server.py -v`
Kỳ vọng: PASS (6/6 test).

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/mcp_server.py tests/test_mcp_server.py
git commit -m "feat(mcp): add stdio MCP server exposing T022 Auto-QC tools for Hermes Agent"
```

---

### Task 2: Gói Kỹ năng Hermes (`SKILL.md`) & Trình cài đặt Cấu hình Tự động (`scripts/setup_hermes_agent.py`)

**Files:**
- Create: `integrations/hermes/t022-autoqc/SKILL.md`
- Create: `scripts/setup_hermes_agent.py`
- Test: `tests/test_hermes_setup.py`

**Interfaces:**
- Consumes: `src/qc_engine/mcp_server.py` từ Task 1, đường dẫn thư mục gốc repo `T022`.
- Produces:
  - `integrations/hermes/t022-autoqc/SKILL.md` (chuẩn Open Agent Skills của `NousResearch/hermes-agent`, frontmatter YAML `name: t022-autoqc`, `description: ...`, quy trình tiếng Việt hướng dẫn Hermes chạy 4 tool MCP, bảng ánh xạ 5 nhóm Issue Cohort 5A `UNCERTAIN_CLASS` / `UNCERTAIN_BOUNDARY` / `UNCERTAIN_SCOPE` / `ATTRIBUTE_CHECK` / `LOW_VISIBILITY`, quy tắc cấm sửa dữ liệu gốc #6, và mẫu lưu ghi chú rút kinh nghiệm vào Hermes Memory).
  - `configure_hermes(hermes_home: Path, repo_root: Path, python_executable: str, dry_run: bool = False) -> dict[str, Any]` trong `scripts/setup_hermes_agent.py`:
    - Tạo bản sao lưu `~/.hermes/config.yaml.bak` nếu `config.yaml` đã tồn tại.
    - Gộp bất biến (idempotent) khối `mcp_servers.t022_autoqc` (`command`, `args: ["-m", "qc_engine.mcp_server"]`, `cwd`, `env: {"PYTHONPATH": "<repo_root>/src"}`) mà không làm mất cấu hình model/gateway/MCP khác của người dùng.
    - Sao chép `integrations/hermes/t022-autoqc/SKILL.md` sang `<hermes_home>/skills/t022-autoqc/SKILL.md`.

- [ ] **Step 1: Viết bộ test thất bại trong `tests/test_hermes_setup.py`**

Kiểm tra 4 kịch bản bằng `tmp_path`:
1. `test_skill_markdown_has_valid_frontmatter_and_all_four_tool_names`: đọc `integrations/hermes/t022-autoqc/SKILL.md`, kiểm tra frontmatter YAML hợp lệ (`name == "t022-autoqc"`), nhắc đủ 4 tên tool MCP và Quy tắc #6 Read-Only.
2. `test_configure_hermes_initializes_empty_or_missing_config`: chạy trên thư mục `tmp_path/.hermes` trống -> tạo `config.yaml` chứa `mcp_servers.t022_autoqc` và `skills/t022-autoqc/SKILL.md`.
3. `test_configure_hermes_preserves_existing_keys_and_creates_backup`: tạo sẵn `config.yaml` có `model: nous-hermes-3` và `mcp_servers.other_tool` -> sau khi chạy vẫn giữ nguyên `model` & `other_tool`, có file `config.yaml.bak`, và chạy lần 2 không nhân đôi cấu hình.
4. `test_configure_hermes_dry_run_writes_nothing`: `dry_run=True` trả bản xem trước cấu hình nhưng không ghi file nào xuống đĩa.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_hermes_setup.py -v`
Kỳ vọng: FAIL (chưa có `SKILL.md` và `scripts/setup_hermes_agent.py`).

- [ ] **Step 3: Soạn `integrations/hermes/t022-autoqc/SKILL.md` và cài đặt `scripts/setup_hermes_agent.py`**

Viết `SKILL.md` ngắn gọn, rõ ràng bằng tiếng Việt chuẩn thuật ngữ QC/CVAT (để tiết kiệm token khi Hermes nạp on-demand) và cài đặt CLI `python scripts/setup_hermes_agent.py [--hermes-home ~/.hermes] [--dry-run]`.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_hermes_setup.py -v`
Kỳ vọng: PASS (4/4 test).

- [ ] **Step 5: Commit**

```bash
git add integrations/hermes/t022-autoqc/SKILL.md scripts/setup_hermes_agent.py tests/test_hermes_setup.py
git commit -m "feat(hermes): add t022-autoqc Hermes skill and safe config installer"
```

---

### Task 3: Kiểm thử E2E Giao thức Subprocess MCP & Tài liệu Hướng dẫn Vận hành Hermes (`docs/HERMES_AGENT_GUIDE.md`)

**Files:**
- Create: `tests/test_hermes_e2e_subprocess.py`
- Create: `docs/HERMES_AGENT_GUIDE.md`

**Interfaces:**
- Consumes: `python -m qc_engine.mcp_server` (Task 1) và `scripts/setup_hermes_agent.py` (Task 2).
- Produces:
  - Kiểm thử tiến trình thật (`subprocess.Popen`) mô phỏng chính xác cách `hermes chat` khởi chạy MCP server con qua đường ống `stdin`/`stdout`.
  - Tài liệu tiếng Việt `docs/HERMES_AGENT_GUIDE.md` hướng dẫn từng bước từ cài đặt `hermes-agent`, chạy `setup_hermes_agent.py`, các câu lệnh mẫu trong `hermes chat` (`/t022-autoqc`), đến cách kết hợp với Telegram/Discord Gateway của Hermes cho nhóm 5 thành viên Cohort 5A.

- [ ] **Step 1: Viết kiểm thử E2E subprocess trong `tests/test_hermes_e2e_subprocess.py`**

Khởi chạy tiến trình con `sys.executable -m qc_engine.mcp_server` với `PYTHONPATH=src`, gửi lần lượt dòng JSON `initialize` -> `tools/list` -> `tools/call` (`t022_run_qc` trên `demo_a_sample`), đóng `stdin` và xác nhận tiến trình thoát với `returncode == 0` trong dưới `5s` cùng `gate_decision == "REWORK"`.

- [ ] **Step 2: Chạy kiểm thử E2E và soạn `docs/HERMES_AGENT_GUIDE.md`**

Chạy: `pytest tests/test_hermes_e2e_subprocess.py -v`
Sau đó viết `docs/HERMES_AGENT_GUIDE.md` trình bày rõ: kiến trúc phân vai *Hermes Agent (Ngôn ngữ & Trí nhớ) ↔ T022 Engine (Tất định Hình học)*, 3 bước cài đặt trên WSL2/Linux/Windows, và 4 kịch bản hội thoại thực tế cho Annotator, Reviewer và Team Lead.

- [ ] **Step 3: Chạy toàn bộ test suite dự án để xác nhận không hồi quy**

Chạy: `pytest -q`
Kỳ vọng: Toàn bộ test toàn dự án PASS 100%.

- [ ] **Step 4: Commit**

```bash
git add tests/test_hermes_e2e_subprocess.py docs/HERMES_AGENT_GUIDE.md
git commit -m "docs(hermes): add subprocess E2E test and Vietnamese Hermes Agent guide"
```
