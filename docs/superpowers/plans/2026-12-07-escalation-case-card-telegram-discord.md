nọ 

# Kế hoạch: Vòng lặp "Ca khó" — Phân luồng, Case Card, Sổ phán quyết & private discussion

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Biến Auto-QC từ "công cụ bắt lỗi" thành "công cụ chốt ca khó": mỗi ca khó được phân luồng tự động tới đúng người (Annotator / Lead / Modeling), gửi thành một Case Card đầy đủ ngữ cảnh qua private discussion thread trong ứng dụng, câu trả lời được lưu thành phán quyết có người chịu trách nhiệm, và lần sau ca tương tự tự hiện tiền lệ — đo được bằng số vòng trả/job, % lỗi bắt trước cross-review và các chỉ số quy trình mới.

**Architecture:** Giữ nguyên lõi quy tắc tất định `src/qc_engine/`. Thêm 3 module nhỏ độc lập: `triage.py` (bảng quy tắc phân luồng cấu hình bằng YAML), `rulings.py` (sổ ca + nhật ký kiểm toán lưu JSON, ghi nguyên tử), `case_discussion.py` (dựng Case Card và lưu message nội bộ trong ứng dụng). `app/orca_server.py` thêm các endpoint `/api/cases*`, `/api/precedents`, `/api/process-metrics`; `app/web/` thêm khối "Hỏi ý kiến" trong Inspector và hộp thư ca khó. Phán quyết chỉ mang tính tư vấn: **không bao giờ đổi `gate_decision`**.

**Tech Stack:** Python `>= 3.10`, FastAPI, `httpx >= 0.27` (đã có), PyYAML, Vanilla HTML/CSS/ES6, `pytest`.

**Spec:** `PRODUCT.md` (nguyên tắc Read-Only, Evidence over ambiguity), `PROJECT_REQUIREMENTS.md` (Mục 2.4 — 5 nhóm Issue chuẩn Cohort 5A; Mục 8.2 — chỉ số Pilot), và phần "Câu chuyện người dùng" ngay bên dưới.

---

## Câu chuyện người dùng (dùng để thuyết phục ban giám khảo)

**Bối cảnh:** Đề bài ở mức Basic: kiểm tra trước khi nộp (box ngoài ảnh/quá nhỏ, trùng cùng class, thiếu thuộc tính, polygon tự cắt, mask lệch box). Phần phát hiện lỗi là cần thiết nhưng ai làm cũng ra. Điểm khác biệt nằm ở chỗ **ca khó đi đâu sau khi được phát hiện**.

**Nhân vật:** Minh (Annotator), Lan (QC Reviewer), Hưng (Lead), Dũng (Modeling).

**Trước — thực tế hôm nay:**

1. Minh gán nhãn một xe tải bị cột điện che, tách thành 2 polygon. Anh không chắc có hợp lệ nên nộp luôn.
2. Lan duyệt nhanh, thấy lạ nhưng không dám chốt. Chị chụp màn hình gửi Hưng qua Zalo: "frame nào đó, có cái xe tải".
3. Hưng hỏi lại "frame nào, object nào?", rồi chuyển sang Dũng. Hai ngày sau mới có câu trả lời, nằm trong một đoạn chat.
4. Tuần sau một bạn khác gặp đúng ca đó, lại hỏi lại từ đầu. Job bị trả 2 vòng. Không ai biết ai đã chốt, chốt khi nào.

**Sau — với Auto-QC có vòng lặp ca khó:**

1. Trước khi bấm *Finish the job*, Minh chạy Auto-QC. Ca xe tải xuất hiện kèm nhãn luồng **"Hỏi Modeling"** và nếu đã từng có phán quyết tương tự, một banner tiền lệ hiện ngay: *"2 ca tương tự đã được chốt là Hợp lệ"* — Minh không cần hỏi.
2. Nếu chưa có tiền lệ, Minh bấm **Hỏi ý kiến**, nhập một câu hỏi. Hệ thống tạo Case Card gồm ảnh overlay, quy tắc và số đo, câu hỏi, tham chiếu guideline và link mở đúng frame trên CVAT, rồi gửi vào kênh private discussion của nhóm.
3. Dũng trả lời ngay trong kênh bằng `/ruling C-1a2b3c4d VALID <giải thích>` (hoặc Hưng nhập trên giao diện). Hệ thống ghi: ai quyết định, vai trò gì, lúc nào, quyết định gì.
4. Lần sau, ca tương tự tự có tiền lệ. Hưng mở bảng chỉ số và thấy số câu hỏi lặp giảm, thời gian chốt ca rút ngắn.

**Giá trị cho từng bên:** Annotator bớt nộp mù và bớt bị trả; QC có căn cứ để chốt; Lead không phải chuyển tiếp tin nhắn; Modeling trả lời một lần cho cả nhóm; kiến thức không còn nằm trong đầu từng người.

**Trả lời "ai chịu trách nhiệm?":** mọi phán quyết có tên, vai trò, thời điểm và lý do; chỉ Lead hoặc Modeling mới được chốt; nhật ký chỉ ghi thêm, không sửa.

**Câu hỏi ban giám khảo dễ hỏi:**

| Câu hỏi                               | Trả lời                                                                                                                                |
| :-------------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------- |
| Sao không chat bình thường?         | Chat mất ngữ cảnh và không tái sử dụng. Case Card đủ ngữ cảnh, phán quyết thành tiền lệ tìm được.                   |
| Có thay AI/con người không?         | Không. Máy kiểm quy tắc, người kiểm ý nghĩa; hệ thống chỉ rút ngắn đường đi của ca khó.                              |
| Phán quyết có làm lọt lỗi không? | Không. `gate_decision` vẫn do quy tắc tất định quyết định; phán quyết chỉ tư vấn.                                        |
| Đo hiệu quả bằng gì?               | Số vòng trả/job, % lỗi bắt trước cross-review (theo đề bài) + thời gian chốt ca, tỷ lệ câu hỏi lặp, % ca có tiền lệ. |

---

## Global Constraints

- **Read-Only tuyệt đối:** không sửa ảnh/nhãn gốc, không ghi ngược lên CVAT (Quy tắc #6 `cohort-5a`).
- **Phán quyết chỉ tư vấn:** không endpoint nào được thay đổi `gate_decision` hoặc ẩn lỗi `ERROR`.
- **Vai trò hợp lệ:** `Annotator`, `QC`, `Lead`, `Modeling`. Chỉ `Lead` và `Modeling` được ghi phán quyết.
- **Không emoji** trong `index.html`, `styles.css`, `app.js`; mọi chuỗi động hiển thị bằng `escapeHtml()`/`textContent`.
- **Chạy được ở chế độ cục bộ (phương án A):** dữ liệu ca lưu `reports/rulings.json` (đổi bằng biến `T022_RULINGS_PATH`); không cần tài khoản hay cơ sở dữ liệu.
- **Không giả số liệu:** mọi số "trước/sau" trong tài liệu demo phải ghi rõ nguồn (đo từ pilot hoặc giả định có gắn nhãn).

## Review Focus

- **Hai người cùng mở một ca (cùng frame, annotation, lỗi):** phải trả về cùng một `case_id`, không tạo bản sao.
- **File `rulings.json` bị hỏng hoặc ghi dở khi mất điện:** ghi nguyên tử (`os.replace`); nếu file hỏng thì sao lưu thành `.corrupt` và khởi tạo rỗng, không trả `500`.
- **Nội dung phán quyết có HTML/script hoặc tiếng Việt có dấu, xuống dòng:** hiển thị an toàn, lưu đúng UTF-8, Case Card cắt gọn dưới 1800 ký tự để không vượt giới hạn private discussion thread.

---

### Task 1: Phân luồng ca khó (`src/qc_engine/triage.py`)

**Files:**

- Create: `configs/triage.yaml`
- Create: `src/qc_engine/triage.py`
- Modify: `app/orca_server.py` (thêm trường `lane` vào từng lỗi trong payload của `POST /api/run`)
- Test: `tests/test_triage.py`, `tests/test_orca_server.py`

**Interfaces:**

- Consumes: `ErrorRecord` (`error_type`, `severity`, `cvat_issue_type`).
- Produces:
  - `Lane = Literal["SELF_FIX", "ASK_LEAD", "ASK_MODELING"]`
  - `load_triage_rules(path: Path) -> dict[str, Any]` (file thiếu hoặc rỗng trả bảng mặc định, không ném lỗi)
  - `classify_lane(err: ErrorRecord, rules: dict[str, Any]) -> Lane`
  - Thứ tự ưu tiên: `by_error_type` > `by_cvat_issue_type` > mặc định theo severity (`ERROR` → `SELF_FIX`, `WARNING` → `ASK_LEAD`).
  - Bảng mặc định: `UNCERTAIN_CLASS`, `UNCERTAIN_SCOPE` → `ASK_MODELING`; `UNCERTAIN_BOUNDARY`, `LOW_VISIBILITY`, `ATTRIBUTE_CHECK` → `ASK_LEAD`.
  - Mỗi lỗi trong payload `POST /api/run` có thêm `"lane": Lane`.

- [ ] **Step 1: Viết test thất bại trong `tests/test_triage.py`**

Các test: (1) `ERROR` không có `cvat_issue_type` → `SELF_FIX`; (2) `WARNING` có `cvat_issue_type="ATTRIBUTE_CHECK"` → `ASK_LEAD`; (3) `WARNING` có `UNCERTAIN_CLASS` → `ASK_MODELING`; (4) `ERROR` có `UNCERTAIN_SCOPE` → `ASK_MODELING` (loại lỗi ghi đè severity); (5) `by_error_type` ghi đè `by_cvat_issue_type`; (6) `load_triage_rules` với file không tồn tại và file rỗng đều trả bảng mặc định. Thêm vào `tests/test_orca_server.py`: mọi phần tử `errors` của `POST /api/run` (preset `demo_a_sample`) có `lane` thuộc 3 giá trị hợp lệ.

- [ ] **Step 2: Chạy để xác nhận FAIL**

Chạy: `pytest tests/test_triage.py tests/test_orca_server.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError: qc_engine.triage`, thiếu khóa `lane`).

- [ ] **Step 3: Cài đặt `triage.py`, `configs/triage.yaml` và thêm `lane` vào bước tuần tự hóa lỗi trong `app/orca_server.py`**

Bảng quy tắc nằm trong YAML để Lead chỉnh được mà không sửa mã.

- [ ] **Step 4: Chạy để xác nhận PASS**

Chạy: `pytest tests/test_triage.py tests/test_orca_server.py -v`
Kỳ vọng: PASS.

- [ ] **Step 5: Commit**

```bash
git add configs/triage.yaml src/qc_engine/triage.py app/orca_server.py tests/test_triage.py tests/test_orca_server.py
git commit -m "feat(triage): route findings to self-fix, lead or modeling lanes"
```

---

### Task 2: Sổ ca, tiền lệ & nhật ký kiểm toán (`src/qc_engine/rulings.py` + API)

**Files:**

- Create: `src/qc_engine/rulings.py`
- Modify: `app/orca_server.py`
- Test: `tests/test_rulings.py`, `tests/test_orca_cases_api.py`

**Interfaces:**

- Consumes: `Lane` từ Task 1.
- Produces:
  - `Role = Literal["Annotator", "QC", "Lead", "Modeling"]`, `Decision = Literal["VALID", "INVALID", "NEEDS_CHANGE"]`
  - `@dataclass class CaseEvent`: `ts: str` (ISO 8601 UTC), `actor: str`, `role: str`, `action: Literal["OPEN", "RULING"]`, `note: str`
  - `@dataclass class CaseRecord`: `case_id: str`, `error_type: str`, `class_name: str`, `frame_id: str`, `annotation_id: str`, `lane: str`, `status: Literal["OPEN", "ANSWERED"]`, `question: str`, `decision: Optional[str]`, `answer: str`, `precedent_ids: list[str]`, `events: list[CaseEvent]`
  - `make_case_id(frame_id: str, annotation_id: str, error_type: str) -> str` → `"C-" + sha1(...)[:8]`
  - `class RulingStore(path: Path)`:
    - `open_case(*, frame_id, annotation_id, error_type, class_name, lane, question, actor, role) -> CaseRecord` (idempotent; ghi `precedent_ids` tại thời điểm mở)
    - `record_ruling(case_id, decision, answer, actor, role) -> CaseRecord` (ném `PermissionError` nếu role không phải `Lead`/`Modeling`, `KeyError` nếu không có ca)
    - `list_cases(status: Optional[str] = None) -> list[CaseRecord]`
    - `find_precedents(error_type: str, class_name: str, limit: int = 3) -> list[CaseRecord]` (chỉ ca `ANSWERED`, mới nhất trước)
  - Endpoint: `POST /api/cases`, `GET /api/cases?status=`, `POST /api/cases/{case_id}/ruling` (`403` sai vai trò, `404` không có ca, `422` câu hỏi/tên rỗng), `GET /api/precedents?error_type=&class_name=`. Đường dẫn lưu lấy từ `T022_RULINGS_PATH`, mặc định `reports/rulings.json`.

- [ ] **Step 1: Viết test thất bại**

`tests/test_rulings.py` (dùng `tmp_path`): (1) `open_case` hai lần cùng khóa → cùng `case_id`, chỉ 1 ca; (2) `record_ruling` bởi `Annotator` ném `PermissionError`, bởi `Lead` đổi `status="ANSWERED"` và thêm sự kiện `RULING` có `actor`, `role`, `ts`; (3) `find_precedents` chỉ trả ca đã trả lời, đúng cặp `(error_type, class_name)`; (4) ca mở sau khi đã có phán quyết có `precedent_ids` khác rỗng; (5) file JSON hỏng → được đổi tên `.corrupt`, store khởi tạo rỗng; (6) tiếng Việt có dấu và xuống dòng được lưu/đọc lại nguyên vẹn. `tests/test_orca_cases_api.py`: luồng mở ca → ghi phán quyết → `GET /api/precedents`; sai vai trò trả `403`; xác nhận `gate_decision` của phiên QC không đổi sau phán quyết.

- [ ] **Step 2: Chạy để xác nhận FAIL**

Chạy: `pytest tests/test_rulings.py tests/test_orca_cases_api.py -v`
Kỳ vọng: FAIL (module và endpoint chưa có).

- [ ] **Step 3: Cài đặt `rulings.py` và các endpoint trong `app/orca_server.py`**

Ghi file bằng tệp tạm + `os.replace`, bọc bằng `threading.Lock`; sự kiện chỉ được thêm vào cuối danh sách, không sửa hay xóa.

- [ ] **Step 4: Chạy để xác nhận PASS**

Chạy: `pytest tests/test_rulings.py tests/test_orca_cases_api.py -v`
Kỳ vọng: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/rulings.py app/orca_server.py tests/test_rulings.py tests/test_orca_cases_api.py
git commit -m "feat(rulings): add case store, precedents and append-only audit trail"
```

---

### Task 3: Private Case Discussion (src/qc_engine/case_discussion.py)

**Files:**

- Create: src/qc_engine/case_discussion.py
- Modify: app/orca_server.py
- Test: tests/test_case_discussion.py, tests/test_orca_cases_api.py

**Interfaces:**

- Consumes: CaseRecord and RulingStore from Task 2.
- Produces:
  - add_case_message(case_id, actor, role, text) for an append-only private discussion thread.
  - list_case_messages(case_id) for the private case thread.
  - build_case_card(case, cvat_url, app_url) for the in-app Case Card view.
  - POST /api/cases/{case_id}/messages for Annotator, QC, Lead and Modeling messages.
  - GET /api/cases/{case_id}/messages for the private case thread.
  - POST /api/cases/{case_id}/ruling remains restricted to Lead and Modeling.

- [ ] Step 1: Write failing tests

Test that messages are append-only, preserve UTF-8 text and timestamps, reject unknown roles, return 404 for unknown cases, and keep gate_decision unchanged after discussion or ruling.

- [ ] Step 2: Run to confirm FAIL

pytest tests/test_case_discussion.py tests/test_orca_cases_api.py -v

- [ ] Step 3: Implement private discussion storage and API

Store discussion events together with the case record using the same atomic JSON write and lock strategy as the ruling store. Do not send data outside the application.

- [ ] Step 4: Run to confirm PASS

pytest tests/test_case_discussion.py tests/test_orca_cases_api.py -v

- [ ] Step 5: Commit

git add src/qc_engine/case_discussion.py app/orca_server.py tests/test_case_discussion.py tests/test_orca_cases_api.py
git commit -m "feat(cases): add private in-app discussion thread"
### Task 4: Giao diện "Hỏi ý kiến", tiền lệ & hộp thư ca khó (`app/web/`)

**Files:**

- Modify: `app/web/index.html`, `app/web/app.js`, `app/web/styles.css`
- Test: `tests/test_orca_ui_assets.py`

**Interfaces:**

- Consumes: `lane` trong payload `POST /api/run`; `/api/cases*`, `/api/precedents` (Task 2); `/api/cases/{id}/messages` (Task 3).
- Produces: các phần tử DOM mới (đọc `app.js` hiện tại trước khi sửa vì tệp đã được đồng đội cập nhật):
  - `#select-actor-role`, `#input-actor-name` (trong ngăn cấu hình)
  - `#lane-chip` (trong Inspector), `#precedent-banner`, `#input-case-question`, `#btn-open-case`, `#btn-send-message`
  - `#cases-list` (hộp thư ca khó ở trang Analysis & Decision), `#btn-submit-ruling`

- [ ] **Step 1: Thêm test thất bại vào `tests/test_orca_ui_assets.py`**

Kiểm tra các ID trên có trong `index.html`; `/api/cases`, `/api/precedents`, `/api/cases/` có trong `app.js`; ba tệp vẫn không có emoji.

- [ ] **Step 2: Chạy để xác nhận FAIL**

Chạy: `pytest tests/test_orca_ui_assets.py -v`
Kỳ vọng: FAIL (thiếu ID mới).

- [ ] **Step 3: Cài đặt giao diện**

Khi chọn một lỗi: hiện `#lane-chip`, gọi `/api/precedents` và hiện `#precedent-banner` nếu có tiền lệ; nút **Hỏi ý kiến** mở ca rồi cho phép gửi private discussion. `#cases-list` liệt kê ca mở/đã trả lời, ca đang mở có biểu mẫu ghi phán quyết (chỉ hiện khi vai trò đang chọn là `Lead` hoặc `Modeling`). Mọi chuỗi từ API đi qua `escapeHtml()`; hỗ trợ VI/EN theo cơ chế i18n hiện có.

- [ ] **Step 4: Chạy toàn bộ test**

Chạy: `pytest -q`
Kỳ vọng: toàn bộ PASS, không emoji.

- [ ] **Step 5: Commit**

```bash
git add app/web/index.html app/web/app.js app/web/styles.css tests/test_orca_ui_assets.py
git commit -m "feat(ui): add escalation lanes, precedent banner and case inbox"
```

---

### Task 5: Chỉ số quy trình & kịch bản demo (`process_metrics.py`, `docs/DEMO_STORY_ESCALATION.md`)

**Files:**

- Create: `src/qc_engine/process_metrics.py`
- Create: `docs/DEMO_STORY_ESCALATION.md`
- Modify: `app/orca_server.py`, `app/web/index.html`, `app/web/app.js`
- Test: `tests/test_process_metrics.py`

**Interfaces:**

- Consumes: `CaseRecord`, `RulingStore.list_cases` từ Task 2.
- Produces:
  - `compute_process_metrics(cases: list[CaseRecord]) -> dict[str, Any]` với các khóa: `total_cases: int`, `open_cases: int`, `answered_cases: int`, `median_time_to_ruling_min: Optional[float]`, `precedent_hit_rate: float` (tỷ lệ ca mở khi đã có `precedent_ids`), `cases_by_lane: dict[str, int]`.
  - `GET /api/process-metrics` trả dict trên; thẻ `#process-metrics` trên trang Analysis & Decision hiển thị.
  - `docs/DEMO_STORY_ESCALATION.md`: kịch bản demo 4 phút theo câu chuyện Minh–Lan–Hưng–Dũng (cảnh Trước / Sau), bảng chỉ số, giao thức đo pilot (số vòng trả/job, % lỗi bắt trước cross-review, thời gian chốt ca) với các ô số liệu pilot để trống và ghi rõ "điền sau khi đo", bảng hỏi–đáp giám khảo ở trên.

- [ ] **Step 1: Viết test thất bại trong `tests/test_process_metrics.py`**

(1) Danh sách rỗng → `total_cases == 0`, `median_time_to_ruling_min is None`, `precedent_hit_rate == 0.0` (không chia cho 0); (2) 2 ca đã trả lời cách mở 10 và 30 phút → trung vị `20.0`; (3) 1 trong 4 ca có `precedent_ids` → `precedent_hit_rate == 0.25`; (4) `cases_by_lane` đếm đúng; (5) endpoint `/api/process-metrics` trả `200` trên store rỗng.

- [ ] **Step 2: Chạy để xác nhận FAIL**

Chạy: `pytest tests/test_process_metrics.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Cài đặt `process_metrics.py`, endpoint, thẻ hiển thị `#process-metrics` và soạn `docs/DEMO_STORY_ESCALATION.md`**

Tài liệu demo chỉ nêu số liệu đo được từ chạy thực tế; mọi giả định phải ghi nhãn "giả định".

- [ ] **Step 4: Chạy toàn bộ test**

Chạy: `pytest -q`
Kỳ vọng: toàn bộ PASS.

- [ ] **Step 5: Commit**

```bash
git add src/qc_engine/process_metrics.py app/orca_server.py app/web/index.html app/web/app.js docs/DEMO_STORY_ESCALATION.md tests/test_process_metrics.py
git commit -m "feat(metrics): add process metrics and Demo Day escalation story"
```
