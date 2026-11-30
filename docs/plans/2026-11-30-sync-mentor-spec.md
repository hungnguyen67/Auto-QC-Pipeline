# Mentor Feedback & Specification Synchronization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Synchronize `PROJECT_CONTEXT.md`, `PROJECT_REQUIREMENTS.md`, `README.md`, and `TONG_QUAN_DU_AN.md` with the Mentor's review in `huong-di-t022-auto-qc.html` so all project documents share one consistent architecture, data contract, UI design system, Pilot evaluation protocol, and 3-week roadmap for Team T022 (`N2-04A`).

**Architecture:** Treat `PROJECT_REQUIREMENTS.md` as the canonical specification, `PROJECT_CONTEXT.md` as the rapid reference guide, and `README.md` / `TONG_QUAN_DU_AN.md` as the outward-facing overview. Apply every refinement from `huong-di-t022-auto-qc.html` (primary track prioritization, `qc_category` separation from `cvat_issue_type`, `HOLD` exit via `reviewed_warnings.json`, cross-job statistical comparison, `z_order`-aware semantic overlap, Streamlit design tokens & caching, blind Pilot split, and Real Defect Coverage metric) across all four files.

**Tech Stack:** Markdown (CommonMark / GitHub-Flavored Markdown), Python 3.10+ (for automated consistency verification scripts).

**Spec:** `d:\VINUNI\Level 2\Demo Day\huong-di-t022-auto-qc.html` and `d:\VINUNI\Level 2\Demo Day\PROJECT_REQUIREMENTS.md`

## Global Constraints

- **Read-only invariance:** QC Engine never modifies raw images/annotations and never uploads annotations to CVAT `cohort-5a` (Rule #6).
- **Config-driven rules:** 100% of numeric thresholds, class lists, color maps, and required attributes reside in `configs/qc_config.yaml`.
- **Primary 3-week track:** `cvat_bbox_polygon_polyline` + `CVAT XML 1.1` is the primary E2E track; `bdd100k` (`10K ins_seg` + `det_20`) serves `MASK_BBOX_MISALIGNED` (`FR-06`); `COCO 1.0` parser is deferred to stretch goal.
- **Markdown compatibility:** Avoid raw `<` angle brackets outside backticks/code blocks and avoid HTML tags inside diagram labels so VS Code Open Preview renders without syntax errors.

## Review Focus

- `ErrorRecord` and CSV/JSON schemas must include `qc_category` (`Taxonomy | Geometry | Attributes | Instance_Overlap | Consistency`) and `guideline_ref`, while restricting `cvat_issue_type` (`UNCERTAIN_* | ATTRIBUTE_CHECK | LOW_VISIBILITY`) strictly to `WARNING` records that require human judgment.
- `HOLD` gate resolution must define the external acknowledgement file `reports/reviewed_warnings.json` (keyed by `(frame_id, annotation_id, error_type)`) so `warn_ratio` excludes reviewed warnings without mutating source files.
- `FR-07` (`SEMSEG_CLASS_OVERLAP`) must specify `z_order` rasterization (`respect_z_order: true`) to prevent false-positive floods on stacked CVAT polygons.
- Section 8.2 (Pilot Evaluation) must separate the Calibration Set from the Blind Test Set (`MANIFEST.csv` held by a non-calibrating member) and add the `Real Defect Coverage` metric (`%` of actual Reviewer CVAT Issues caught by AutoQC).
- `README.md` and `TONG_QUAN_DU_AN.md` must use the exact thresholds from `configs/qc_config.yaml` (`min_width_px: 8.0`, `hard_noise_px: 2.0`, `tolerance_px: 1.0`, `iou_error_threshold: 0.90` + `d_norm <= 0.10` + `r_area >= 0.80`, `warn_ratio_hold: 0.10`) instead of legacy Lab 9 placeholders.

---

### Task 1: Synchronize `PROJECT_CONTEXT.md` with Mentor Direction

**Files:**
- Modify: `d:\VINUNI\Level 2\Demo Day\PROJECT_CONTEXT.md`

**Interfaces:**
- Consumes: `d:\VINUNI\Level 2\Demo Day\huong-di-t022-auto-qc.html`
- Produces: Updated `PROJECT_CONTEXT.md` containing Team `T022` identity, primary track order (`CVAT XML 1.1` → `BDD100K ins_seg` → `COCO 1.0`), `qc_category` vs `cvat_issue_type` distinction, `reviewed_warnings.json` exit path for `HOLD`, cross-job consistency table, `z_order` rasterization trap, and adjusted 3-week milestones.

- [ ] **Step 1: Verify current `PROJECT_CONTEXT.md` lacks Mentor additions**

Run:
```powershell
python -c "txt = open('PROJECT_CONTEXT.md', encoding='utf-8').read(); assert 'qc_category' in txt and 'reviewed_warnings' in txt and 'T022' in txt"
```
Expected: FAIL with `AssertionError`

- [ ] **Step 2: Update `d:\VINUNI\Level 2\Demo Day\PROJECT_CONTEXT.md`**

Add/update the following sections in `PROJECT_CONTEXT.md`:
1. **Tổng quan**: Add Team `T022`, reference `huong-di-t022-auto-qc.html` alongside `PROJECT_REQUIREMENTS.md`, and use relative workspace links where appropriate.
2. **Chiến lược ưu tiên 3 tuần (Luồng chủ lực)**:
   - Luồng chủ lực: Profile `cvat_bbox_polygon_polyline` + `CVAT XML 1.1` chạy thông từ đầu đến cuối; dựng UI Streamlit tối giản ngay cuối Tuần 1.
   - `bdd100k` (`10K ins_seg` + `det_20`): Phục vụ chứng minh luật `MASK_BBOX_MISALIGNED` (`FR-06`).
   - `COCO 1.0`: Làm sau cùng nếu còn thời gian.
3. **Nguyên tắc kỹ thuật bắt buộc**:
   - Tách `qc_category` (`Taxonomy`, `Geometry`, `Attributes`, `Instance_Overlap`, `Consistency`) khỏi `cvat_issue_type` (chỉ gắn `UNCERTAIN_*`, `ATTRIBUTE_CHECK`, `LOW_VISIBILITY` cho `WARNING` cần người phán đoán; kèm `guideline_ref` ghi rõ điều khoản guideline bị vi phạm).
   - Lối ra cho `HOLD`: Lưu các `WARNING` được đánh dấu *"đã xem, giữ nguyên"* kèm lý do vào `reports/reviewed_warnings.json` (không chạm dữ liệu gốc) để cập nhật `warn_ratio` sang `RELEASE`.
   - Bổ sung bảng thống kê so sánh giữa các job (Consistency: số nhãn/ảnh theo class, kích thước trung vị, tỷ lệ `occluded`/`truncated`).
   - Bẫy kỹ thuật bổ sung: Rasterize theo `z_order` trước khi kiểm tra chồng lấn Semantic Segmentation (`FR-07`); tách tập chỉnh ngưỡng (Calibration) và tập đo mù (Blind Pilot `MANIFEST.csv`); ghi baseline số vòng `rejected` thật từ CVAT `cohort-5a` ngay Tuần 1.

- [ ] **Step 3: Verify `PROJECT_CONTEXT.md` passes all required term assertions**

Run:
```powershell
python -c "txt = open('PROJECT_CONTEXT.md', encoding='utf-8').read(); assert all(k in txt for k in ['T022', 'huong-di-t022-auto-qc.html', 'qc_category', 'guideline_ref', 'reviewed_warnings.json', 'z_order', 'MANIFEST.csv']); print('PROJECT_CONTEXT_OK')"
```
Expected: PASS printing `PROJECT_CONTEXT_OK`

---

### Task 2: Synchronize `PROJECT_REQUIREMENTS.md` (Sections 1–5: Scope, Data Models, Config & Functional Rules)

**Files:**
- Modify: `d:\VINUNI\Level 2\Demo Day\PROJECT_REQUIREMENTS.md:1-555`

**Interfaces:**
- Consumes: `huong-di-t022-auto-qc.html`, `PROJECT_CONTEXT.md` (from Task 1)
- Produces:
  - `ErrorRecord` dataclass with `qc_category: str`, `guideline_ref: Optional[str] = None`
  - `configs/qc_config.yaml` schema with `semantic_seg_rules.respect_z_order: true` and `job_stats` section
  - `FR-00` through `FR-11` (adding `FR-11: Thống kê so sánh nhất quán giữa các Job (Cross-Job Consistency)`, updating `FR-07` for `z_order`, `FR-08`/`FR-09` for `reviewed_warnings.json`, and `FR-10` for the Streamlit Design System, caching, `st.form`, `session_state`, repair preview, and copy-issue button).

- [ ] **Step 1: Verify `PROJECT_REQUIREMENTS.md` Sections 1–5 currently lack Mentor fields**

Run:
```powershell
python -c "txt = open('PROJECT_REQUIREMENTS.md', encoding='utf-8').read(); assert 'qc_category' in txt and 'guideline_ref' in txt and 'reviewed_warnings.json' in txt and 'FR-11' in txt and '--error' in txt"
```
Expected: FAIL with `AssertionError`

- [ ] **Step 2: Update Sections 1, 3, 4, and 5 of `d:\VINUNI\Level 2\Demo Day\PROJECT_REQUIREMENTS.md`**

Apply the following exact updates:
1. **Header & Section 1.4 (Thứ tự ưu tiên triển khai bắt buộc)**:
   - Add `huong-di-t022-auto-qc.html` (Định hướng Mentor cho nhóm `T022`) to the reference table.
   - Update Section 1.4 to reflect the Mentor's primary-track strategy:
     - **P0 (Tuần 1 — Luồng chủ lực E2E)**: Parser `CVAT XML 1.1` + Profile `cvat_bbox_polygon_polyline` + Rule `FR-00..FR-04` + Xuất báo cáo CSV/JSON + **UI Streamlit tối giản ngay cuối Tuần 1** (nạp file, bảng lỗi, overlay).
     - **P0 (Tuần 2)**: Rule `FR-05..FR-07` (Polygon, Polyline, Semantic Seg có `z_order`) + Luật `FR-06` Mask lệch Box trên `BDD100K ins_seg` + Bộ lỗi chèn mù tách tập + Pilot nhỏ lần 1 trên job thật.
     - **P1 (Tuần 3)**: Hoàn thiện UI theo Design System, đánh dấu `WARNING` đã xem (`HOLD → RELEASE`), bảng thống kê so sánh giữa các job (`FR-11`), Pilot đầy đủ & Kịch bản Demo 4 phút.
     - **P2 (Nếu còn thời gian)**: Parser `COCO 1.0`.
2. **Section 3 (Kiến trúc hệ thống & Luồng dữ liệu)**:
   - Replace HTML `<br/>` tags inside the Mermaid diagram with `\n` and add `reports/reviewed_warnings.json` (lối ra cho `HOLD`) and `FR-11: Thống kê so sánh giữa các Job` into the architecture flow.
3. **Section 4.1 (`ErrorRecord` in `src/qc_engine/models.py`)**:
   - Add `qc_category: str = "Geometry"` (`"Taxonomy" | "Geometry" | "Attributes" | "Instance_Overlap" | "Consistency"`) and `guideline_ref: Optional[str] = None` (điều khoản guideline bị vi phạm).
   - Update `cvat_issue_type` comment: *Chỉ gắn `UNCERTAIN_* | ATTRIBUTE_CHECK | LOW_VISIBILITY` cho `WARNING` cần người phán đoán; để `None` với `ERROR` chắc chắn*.
4. **Section 4.2 (`configs/qc_config.yaml`)**:
   - Under `semantic_seg_rules`, add `respect_z_order: true`.
   - Add `job_stats` config block:
     ```yaml
     job_stats:
       enabled: true
       count_zscore_warning: 2.0       # Cảnh báo nếu mật độ nhãn/ảnh lệch > 2 sigma giữa các job
       area_drift_ratio_warning: 0.50  # Cảnh báo nếu diện tích trung vị class lệch > 50%
       attr_rate_delta_warning: 0.25   # Cảnh báo nếu tỷ lệ occluded/truncated lệch > 25%
     ```
5. **Section 5 (Functional Requirements `FR-00` to `FR-11`)**:
   - In `FR-00..FR-06`: Explicitly specify `qc_category` and `guideline_ref` for each rule, and ensure `ERROR` rules set `cvat_issue_type=None` while `WARNING` rules set the appropriate `cvat_issue_type`.
   - In `FR-07`: Add `z_order` handling — when checking `SEMSEG_CLASS_OVERLAP` on CVAT polygons, rasterize shapes ordered by `z_order` (when `respect_z_order: true`) or flag only unresolved same-z overlaps so normal layered CVAT drawing does not trigger false alarms.
   - In `FR-08` & `FR-09`: Add `qc_category` and `guideline_ref` to `errors.csv` and `errors.json`. Add `--reviewed reports/reviewed_warnings.json` support so acknowledged warnings (with `reason` and `reviewed_at`) are excluded from `warn_ratio` when computing `HOLD` vs `RELEASE`.
   - In `FR-10` (Streamlit UI): Add the Mentor's **Design System table** (`--error`, `--warn`, `--pass`, `--accent`, `color_map_hex` 40% opacity, `text-sm/md/lg` 13/16/22px, `--s1..--s6` 4/8/12/16/24/40px in `.streamlit/config.toml`), **UI Components** (pinned Gate bar, annotator-friendly error rows with "đã xem, giữ nguyên" toggle for `WARNING`, image viewer with "Xem trước bản sửa" from `compute_repair_preview` without modifying source files, and "Sao chép nội dung Issue" button for 1 error or whole frame), and **5 Streamlit Performance Rules** (cache by `(file_hash, config_sha256)`, threshold sliders inside `st.form`, `st.session_state` persistence, on-demand single-frame overlay rendering, and guided empty/RELEASE states).
   - Add `FR-11: Thống kê so sánh nhất quán giữa các Job (Cross-Job Consistency)`: Compare multiple exported jobs by class distribution (`labels_per_frame`), median BBox size (`median_area_px2`), and attribute rates (`occluded_rate`, `truncated_rate`); emit `JOB_STAT_OUTLIER` (`WARNING`, `qc_category="Consistency"`) for Lead review.

- [ ] **Step 3: Verify `PROJECT_REQUIREMENTS.md` Sections 1–5 contain all synchronized specifications**

Run:
```powershell
python -c "txt = open('PROJECT_REQUIREMENTS.md', encoding='utf-8').read(); assert all(k in txt for k in ['qc_category', 'guideline_ref', 'respect_z_order', 'job_stats', 'FR-11', 'reviewed_warnings.json', '--error', 'session_state', 'compute_repair_preview']); print('REQ_SEC1_5_OK')"
```
Expected: PASS printing `REQ_SEC1_5_OK`

---

### Task 3: Synchronize `PROJECT_REQUIREMENTS.md` (Sections 7–10: Repo Structure, Pilot Protocol, 3-Week Roadmap & Risks)

**Files:**
- Modify: `d:\VINUNI\Level 2\Demo Day\PROJECT_REQUIREMENTS.md:565-780`

**Interfaces:**
- Consumes: Task 2 updates in `PROJECT_REQUIREMENTS.md`, `huong-di-t022-auto-qc.html`
- Produces: Updated Section 7 (`job_stats.py`, `.streamlit/config.toml`), Section 8.2 (Calibration vs Blind Test split, `Real Defect Coverage` metric, 2-pass cross-person timing, real `rejected` baseline), Section 9 (Mentor's adjusted 3-week schedule + 4-minute Demo Script), and Section 10 (Risks `R1..R11`).

- [ ] **Step 1: Verify Sections 7–10 currently lack Mentor's Pilot & Risk additions**

Run:
```powershell
python -c "txt = open('PROJECT_REQUIREMENTS.md', encoding='utf-8').read(); assert 'Độ phủ lỗi thật' in txt and 'Kịch bản demo 4 phút' in txt and 'R7' in txt and 'job_stats.py' in txt"
```
Expected: FAIL with `AssertionError`

- [ ] **Step 2: Update Sections 7, 8.2, 9, and 10 of `d:\VINUNI\Level 2\Demo Day\PROJECT_REQUIREMENTS.md`**

Apply the following exact updates:
1. **Section 7.1 (Cấu trúc thư mục mã nguồn đề xuất)**:
   - Add `.streamlit/config.toml` (Design system tokens).
   - Add `src/qc_engine/rules/job_stats.py` (Thống kê so sánh giữa các job — `FR-11`).
   - Add `tests/test_job_stats.py`.
2. **Section 8.2 (Chỉ số đánh giá Pilot & Quy trình đo chống thiên lệch)**:
   - **Tách tập Chỉnh ngưỡng (Calibration Set) và Tập đo mù (Blind Test Set)**: Người giữ `MANIFEST.csv` của tập đo mù không tham gia chỉnh ngưỡng ở Tuần 2.
   - Update metrics table to include all 6 Mentor metrics:
     1. **Recall trên lỗi quy tắc & hình học (`≥ 95%`)**: Đo trên tập chèn mù, tách khỏi tập chỉnh ngưỡng; báo riêng từng mã lỗi.
     2. **Precision (`≥ 90%` với `ERROR`, `≥ 80%` tính cả `WARNING`)**: Báo thêm số báo giả (FP) trên ca âm khó và trên job thật chưa chèn lỗi.
     3. **Thời gian QC (Giảm `≥ 5 lần`)**: Bấm giờ cùng một lô, 2 lượt, đổi người giữa hai lượt.
     4. **Số vòng bị trả lại (`rejected`) / job (Giảm rõ rệt)**: Lấy baseline thực tế từ các job tuần trước của nhóm trên CVAT `cohort-5a` ngay trong Tuần 1; sau đó đo trên các job áp dụng AutoQC trước khi bấm *Finish the job*.
     5. **Độ phủ lỗi thật (Real Defect Coverage)**: Trong tổng số Issue mà Reviewer đã mở thật trên CVAT `cohort-5a`, bao nhiêu `%` công cụ bắt được trước (trả lời trực diện câu hỏi về giới hạn của rule-based).
     6. **Tốc độ xử lý (`100 ảnh < 10 giây`)**: Hiển thị trực tiếp trên thanh KPI lúc demo.
3. **Section 9 (Kế hoạch triển khai chi tiết 03 Tuần & Kịch bản Demo 4 phút)**:
   - Align Week 1, Week 2, Week 3 milestones with Mentor's adjustments:
     - **Tuần 1**: Luồng chủ lực `CVAT XML` + Profile `cvat_bbox_polygon_polyline` + `FR-00..FR-04` + báo cáo CSV/JSON + **UI Streamlit tối giản** + ghi nhận baseline số vòng `rejected` từ CVAT `cohort-5a`.
     - **Tuần 2**: `FR-05..FR-07` (Polygon, Polyline, Semantic Seg có `z_order` + Mask lệch Box trên `BDD100K ins_seg`), tách tập chỉnh ngưỡng & tập lỗi chèn mù, **chạy Pilot nhỏ lần 1 ngay cuối Tuần 2 trên job thật**.
     - **Tuần 3**: Áp Design System cho Streamlit, tính năng đánh dấu `WARNING` đã xem (`HOLD → RELEASE`), bảng so sánh giữa các job (`FR-11`), Pilot đầy đủ, diễn tập demo.
     - **Nếu còn thời gian**: Hoàn thiện Parser `COCO 1.0`.
   - Add subsection **9.4 Kịch bản Demo 4 phút & 3 Điều cần tránh** verbatim from Mentor's guidance:
     - `0:00 – 0:30` (30 giây): Một job thật của nhóm trên CVAT `cohort-5a` bị `rejected` vì lỗi gì, tốn bao lâu.
     - `0:30 – 2:30` (2 phút): Nạp file export vào Streamlit → cổng báo `REWORK` → bấm từng lỗi xem overlay & copy nội dung Issue → sửa trên CVAT → export lại → cổng báo `RELEASE`.
     - `2:30 – 3:30` (1 phút): Bảng số liệu Pilot (Recall, Precision, Thời gian QC, Số vòng `rejected`) và chỉ số **Độ phủ lỗi thật**.
     - `3:30 – 4:00` (30 giây): Giới hạn hiện tại ("máy kiểm quy tắc, người kiểm ý nghĩa") và hướng phát triển sau MVP (bổ sung lớp model detector đối chiếu sót vật thể / sai class).
4. **Section 10 (Quản trị Rủi ro & Phương án Dự phòng)**:
   - Add Risks `R7` through `R11` from Mentor HTML:
     - **R7**: Chỉnh ngưỡng và đo Pilot trên cùng một tập làm Recall/Precision đẹp giả → Tách tập Calibration và tập Blind Test, người giữ `MANIFEST.csv` độc lập.
     - **R8**: Báo giả hàng loạt ở luật chồng lấn Semantic Seg do vẽ polygon đè nhau trên CVAT → Rasterize theo `z_order` trước khi kiểm tra chồng lấn.
     - **R9**: Streamlit bị giật khi thao tác do chạy lại toàn bộ script và vẽ lại overlay → Cache theo `(file, config_sha256)`, dùng `st.form` và `st.session_state`, chỉ vẽ overlay cho frame đang xem.
     - **R10**: Ground truth Pilot do chính nhóm soi tay bị thiên lệch theo rule của công cụ → Lấy thêm Issue thật mà Reviewer đã mở trên CVAT làm nguồn đối chiếu độc lập.
     - **R11**: Bị hội đồng hỏi *"Rule-based không bắt được sai class, sót vật thể"* hoặc cháy thời gian Pilot ở ngày 13–14 → Báo cáo rõ tỷ lệ **Độ phủ lỗi thật** trên tổng Issue CVAT, nêu lớp model đối chiếu ở roadmap sau MVP, và chạy Pilot nhỏ ngay cuối Tuần 2.

- [ ] **Step 3: Verify `PROJECT_REQUIREMENTS.md` Sections 7–10 pass verification**

Run:
```powershell
python -c "txt = open('PROJECT_REQUIREMENTS.md', encoding='utf-8').read(); assert all(k in txt for k in ['job_stats.py', '.streamlit/config.toml', 'Độ phủ lỗi thật', 'Kịch bản Demo 4 phút', 'R7', 'R8', 'R9', 'R10', 'R11']); print('REQ_SEC7_10_OK')"
```
Expected: PASS printing `REQ_SEC7_10_OK`

---

### Task 4: Synchronize `README.md` and `TONG_QUAN_DU_AN.md` with Unified Spec

**Files:**
- Modify: `d:\VINUNI\Level 2\Demo Day\README.md`
- Modify: `d:\VINUNI\Level 2\Demo Day\TONG_QUAN_DU_AN.md`

**Interfaces:**
- Consumes: `PROJECT_CONTEXT.md` (Task 1), `PROJECT_REQUIREMENTS.md` (Tasks 2–3), `huong-di-t022-auto-qc.html`
- Produces: Synchronized `README.md` and `TONG_QUAN_DU_AN.md` that present the exact same Team `T022` story, 3 profiles, rule thresholds from `configs/qc_config.yaml`, 3-state Gate (`REWORK / HOLD / RELEASE` with `reviewed_warnings.json`), `ErrorRecord` JSON contract, Pilot metrics (including `Độ phủ lỗi thật`), and repository structure (`src/qc_engine/...`).

- [ ] **Step 1: Verify `README.md` currently diverges from `PROJECT_REQUIREMENTS.md` schema**

Run:
```powershell
python -c "txt = open('README.md', encoding='utf-8').read(); assert 'src/qc_engine' in txt and 'cvat_bbox_polygon_polyline' in txt and 'Độ phủ lỗi thật' in txt"
```
Expected: FAIL with `AssertionError`

- [ ] **Step 2: Update `README.md` and `TONG_QUAN_DU_AN.md` to match the unified spec**

Update both files (keeping the clean Unicode Box-Drawing diagrams that render without Mermaid extensions in VS Code Open Preview) so they reflect:
1. **Quick Facts & Logic cốt lõi (Team T022 — N2-04A)**:
   - Người dùng thật: Đội gán nhãn CVAT `cohort-5a` & tập dữ liệu `BDD100K`.
   - 3 Profile trong `configs/qc_config.yaml`: `cvat_bbox_polygon_polyline` (luồng chủ lực, 20 class), `cvat_semantic_seg` (19 class + Color Map + `z_order`), `bdd100k` (`det_20` + `poly2d` Bezier + `10K ins_seg`).
   - Nguyên tắc bất biến: Read-only 100%, không sửa nhãn gốc, không upload ngược lên CVAT.
2. **Sơ đồ luồng nghiệp vụ & Kỹ thuật (Unicode Box-Drawing)**:
   - Vòng lặp "Export CVAT XML → AutoQC → Sửa tay trên CVAT → Quét lại → RELEASE" nằm trọn ở làn Annotator trước khi bấm *Finish the job*.
   - Cổng 3 trạng thái: `REWORK` (còn `>= 1` ERROR, exit code `20`), `HOLD` (`0` ERROR nhưng `>= 10%` frame có WARNING chưa xem, exit code `10`, có lối ra qua `reviewed_warnings.json`), `RELEASE` (exit code `0`).
3. **Bảng quy tắc QC (`FR-00` đến `FR-11`) khớp 100% với `configs/qc_config.yaml`**:
   - `FR-00`: `IMAGE_SPEC_MISMATCH`, `INVALID_CLASS_NAME`, `INVALID_SHAPE_FOR_CLASS`, `COLOR_MAP_MISMATCH`.
   - `FR-01`: `BBOX_INVALID_COORDS`, `BBOX_OUT_OF_BOUNDS` (`tolerance_px = 1.0 px`).
   - `FR-02`: `BBOX_TOO_SMALL` (chung `8x8 px` / `64 px²`, nhiễu `<= 2 px` là `ERROR`, override riêng cho `traffic light` `4x6 px` và `traffic sign` `5x5 px`).
   - `FR-03`: `BBOX_DUPLICATE_SAME_CLASS` (tổ hợp `IoU >= 0.90`, khoảng cách tâm `d_norm <= 0.10`, tỷ lệ diện tích `r_area >= 0.80`, xét `track_id` và hạ mức nếu `occluded=True`).
   - `FR-04`: `MISSING_REQUIRED_ATTRIBUTE`, `INVALID_ATTRIBUTE_VALUE`, `TRUNCATED_BOUNDARY_MISMATCH` (chạm biên `<= 2.0 px` mà `truncated=False`).
   - `FR-05`: `POLYGON_SELF_INTERSECTION` (`shapely.make_valid(method="structure", keep_collapsed=False)`, trích điểm tự cắt qua `explain_validity`, rời rạc hóa Bezier `'C'`), `POLYLINE_INVALID` (`lane/*`).
   - `FR-06`: `MASK_BBOX_MISALIGNED` (hợp nhất đa mảnh `unary_union`, dịch `(+left, +top)` cho CVAT `<mask>`, tiêu chí kép `IoU < 0.70` hoặc độ lệch cạnh `max_edge_delta_px > 12.0 px`).
   - `FR-07`: `SEMSEG_CLASS_OVERLAP` (rasterize theo `z_order`, ngưỡng `> 25 px²`), `SEMSEG_UNLABELED_GAPS` (`> 5%`).
   - `FR-11`: `JOB_STAT_OUTLIER` (so sánh thống kê nhất quán giữa các job cho Lead).
4. **Chỉ số đánh giá Pilot & Bằng chứng số liệu từ Lab**:
   - Giữ phần trích dẫn minh chứng từ Lab 9, Lab 10, Lec d9 đã được kiểm toán, đồng thời trình bày bảng **6 chỉ số Pilot chuẩn của đội T022**: Recall (`≥ 95%` trên tập chèn mù), Precision (`≥ 90%` ERROR, `≥ 80%` gồm WARNING), Thời gian QC (giảm `≥ 5 lần`, đo 2 lượt chéo người), Số vòng `rejected`/job (so với baseline job thật trên CVAT `cohort-5a`), **Độ phủ lỗi thật** (`%` Issue của Reviewer mà AutoQC bắt được trước), và Tốc độ (`100 ảnh < 10 giây`).
5. **Định dạng `errors.json` & Cấu trúc thư mục `src/qc_engine/`**:
   - Đồng bộ hoàn toàn với Mục 5 (`FR-08`) và Mục 7.1 của `PROJECT_REQUIREMENTS.md` (có `qc_category`, `guideline_ref`, `cvat_issue_type`, `location`, `metrics`).

- [ ] **Step 3: Run cross-file consistency and Markdown preview safety check**

Run:
```powershell
python -c "
import re
r1 = open('README.md', encoding='utf-8').read()
r2 = open('TONG_QUAN_DU_AN.md', encoding='utf-8').read()
assert r1 == r2, 'README.md and TONG_QUAN_DU_AN.md must be identical'
for key in ['T022', 'cvat_bbox_polygon_polyline', 'cvat_semantic_seg', 'bdd100k', 'qc_category', 'guideline_ref', 'reviewed_warnings.json', 'Độ phủ lỗi thật', 'src/qc_engine']:
    assert key in r1, f'Missing {key} in README.md'
print('ALL_DOCS_SYNCED_OK')
"
```
Expected: PASS printing `ALL_DOCS_SYNCED_OK`

- [ ] **Step 4: Commit synchronized specification documents (if git repo initialized)**

```powershell
git status
```
(If inside a git repository, stage and commit `PROJECT_CONTEXT.md`, `PROJECT_REQUIREMENTS.md`, `README.md`, `TONG_QUAN_DU_AN.md`, and `docs/superpowers/plans/2026-11-30-sync-mentor-spec.md`).
