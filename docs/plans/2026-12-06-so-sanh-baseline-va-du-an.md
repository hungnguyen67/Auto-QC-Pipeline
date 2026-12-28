# Kế hoạch Đánh giá & So sánh Baseline với Dự án T022 Auto-QC

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây dựng bộ công cụ đánh giá thực nghiệm tự động (`src/qc_engine/benchmark/` + `scripts/compare_baselines.py`) để đo lường định lượng và đối chiếu trực tiếp **Dự án T022 Auto-QC** với **3 phương pháp Baseline** (Kiểm tra thủ công truyền thống, Trình kiểm tra Schema cơ bản, và Bộ quy tắc ngưỡng cứng ngây thơ không ngữ cảnh) trên bộ dữ liệu chuẩn độc lập (`private/mentor_test/` & dữ liệu giả lập), xuất bảng chỉ số **Precision, Recall, F1, Độ trễ (ms/frame), Hệ số tăng tốc (Speedup) và Tỷ lệ chặn job lỗi** ra CSV, JSON và báo cáo tiếng Việt `docs/BASELINE_VS_T022_REPORT.md`.

**Architecture:** Tách riêng gói `src/qc_engine/benchmark/` gồm bộ nạp Ground Truth từ các file `MANIFEST_BAO_CAO.csv` (phân biệt rõ ca dương **Positive** và ca âm khó **Hard Negative**), 2 bộ chạy baseline lập trình được (`B1: Schema-Only Baseline` và `B2: Naive Fixed-Threshold Baseline`), mô hình tham chiếu thời gian kiểm tra thủ công (`B0: Manual Checklist Baseline` cấu hình qua `configs/baseline_protocol.yaml`), cùng bộ đối sánh cặp `(frame_id, error_type, severity)` để tính `TP`, `FP`, `FN`, `TN_hard`, `Precision`, `Recall`, `F1`. Script `scripts/compare_baselines.py` điều phối chạy cả 4 hệ thống trên cùng các Test Suite (`TS-01`, `TS-02`, `TS-03`), đảm bảo tái lập 100% số liệu phục vụ bảo vệ Demo Day và phản biện với Giảng viên hướng dẫn.

**Tech Stack:** Python `>= 3.10`, `pandas >= 2.2`, `numpy >= 1.26`, `pyyaml >= 6.0`, `src/qc_engine/`, `pytest`.

**Spec:** `PROJECT_REQUIREMENTS.md` (Mục 8.1 Ma trận Tạo lỗi giả lập & Mục 8.2 Chỉ số đánh giá Pilot: Recall `>= 95%`, Precision `>= 90%`, giảm thời gian `>= 5 lần`), `private/mentor_test/HUONG_DAN_MENTOR_TEST.md` (`TS-01`, `TS-02`, `TS-03` và `MANIFEST_BAO_CAO.csv`).

## Global Constraints

- **Cùng tập dữ liệu & đối sánh công bằng 100%:** Cả 3 Baseline (`B0`, `B1`, `B2`) và hệ thống `T022 Auto-QC` phải được chấm trên cùng một bộ Ground Truth chuẩn hóa, dùng cùng một hàm tính `TP / FP / FN / Precision / Recall / F1` mà không can thiệp thủ công vào kết quả đầu ra.
- **Minh bạch giả định của Baseline Thủ công (`B0`):** Nếu chưa có log bấm giờ người thật từ ca gán nhãn thực tế, báo cáo phải ghi rõ nguồn tham số thời gian chuẩn trong `configs/baseline_protocol.yaml` (ví dụ quy trình "check 02 lần" trên ảnh đường phố dày đặc `1280 × 720`: `45.0 giây/frame` kiểm thủ công so với `thời gian chạy máy + 5.0 giây/cảnh báo` để Reviewer xác nhận), đồng thời hỗ trợ nạp file CSV bấm giờ thực tế `--manual-log` khi có.
- **Tách biệt chỉ số mức `ERROR` và mức `ALL (ERROR + WARNING)`:** Tuân thủ đúng Mục 8.2 của `PROJECT_REQUIREMENTS.md` — báo cáo đồng thời Precision/Recall/F1 cho riêng nhóm lỗi chặn cổng (`ERROR`) và cho toàn bộ phát hiện (`ERROR + WARNING`), kèm tỷ lệ chống báo giả trên các ca **Hard Negative** (`TC-A01`, `TC-B01`, `TC-C01`).
- **Tương thích môi trường CI sạch không có thư mục `private/`:** Mọi unit test trong `tests/` phải chạy độc lập trên fixture tự tạo hoặc `tests/fixtures/demo_sample/`; khi chạy `scripts/compare_baselines.py` mà thiếu `private/mentor_test/`, script tự động chuyển sang bộ benchmark tổng hợp dự phòng và thông báo rõ.

## Review Focus

- **Đếm trùng `TP` khi công cụ bắn 2 cảnh báo cho cùng 1 lỗi thật trên 1 frame:** Thuật toán ghép cặp Ground Truth ↔ Prediction bắt buộc thực hiện ghép 1–1 (bipartite greedy matching ưu tiên khớp cả `(frame_id, annotation_id, error_type)`, sau đó tới `(frame_id, error_type)`); cảnh báo dư thứ hai phải bị tính là `FP` thay vì cộng dồn làm `Recall > 100%`.
- **Chia cho 0 khi Baseline không bắn ra cảnh báo nào (`TP + FP = 0`):** Với `B1 (Schema-Only)` trên tập chỉ có lỗi hình học tinh vi, tổng số cảnh báo bằng `0`; hàm tính `Precision` và `F1` phải trả `0.0` an toàn (không phát sinh `ZeroDivisionError` hay `NaN` trong JSON).
- **Ca âm khó (`Hard Negative`) trong `MANIFEST_BAO_CAO.csv` bị hiểu nhầm thành lỗi thật (`FN`):** Trong `MANIFEST_BAO_CAO.csv`, các dòng Hard Negative (ví dụ `expected_result = PASS` hoặc `error_type = NONE`) biểu diễn đối tượng hợp lệ; bộ đọc manifest phải tách riêng chúng vào tập `hard_negatives` để đo **Tỷ lệ Báo giả trên Ca khó (`Hard-Negative FP Rate`)** thay vì đưa vào mẫu số `TP + FN` của Recall.
- **Độ trễ lần chạy đầu bị nhiễu do nạp module/cache ổ đĩa:** Hàm đo thời gian chạy engine phải thực hiện 1 vòng khởi động (warm-up) trước khi lấy trung vị (`median`) của `N = 5` lần chạy đo thật bằng `time.perf_counter()`.
- **Khác biệt cấu trúc cột của `MANIFEST_BAO_CAO.csv` giữa 3 thư mục `01_profile_a`, `02_profile_b`, `03_profile_c`:** Trước khi viết parser manifest, phải kiểm tra thực tế tiêu đề cột của cả 3 file CSV và chuẩn hóa về một dataclass `ManifestEntry` duy nhất, báo lỗi rõ tên file + dòng nếu thiếu cột bắt buộc.

## Chiến lược Tuyển chọn & Kiểm toán Dữ liệu BDD100K (Chống rò rỉ & Chống thiên lệch)

Để Ban Giám khảo (BGK) không thể bắt bẻ về tính khách quan của tập dữ liệu, việc chọn ảnh 2D từ kho BDD100K phải tuân thủ **4 quy tắc cứng**:

1. **Đúng phần giao (ảnh 10K val ∩ nhãn `det_20` val ∩ `ins_seg` val):**
   - Box lấy từ Detection 2020, mask RGBA và polygon lấy từ Instance Segmentation. Hai nguồn nhãn độc lập cho phép QC quan hệ bbox–mask.
   - Mọi ảnh Benchmark phải có trong `images/10k/val/`, `labels/det_20/det_val.json`, nhãn `labels/ins_seg/polygons/ins_seg_val.json` và `labels/ins_seg/bitmasks/val/*.png`.
   - Chỉ lấy từ split **`val`** (không lấy `train`), đảm bảo tập kiểm thử nhẹ, sạch và tách biệt hoàn toàn.
2. **Loại trừ rò rỉ dữ liệu (Zero Data Leakage):**
   - Bắt buộc đối chiếu tên file gốc (UUID BDD100K) và SHA-256 ảnh để **loại bỏ 100%** những ảnh đã từng dùng trong `tests/fixtures/` hoặc `private/mentor_test/` (`A01`–`A09`), tránh tình trạng *"chấm trên chính ảnh đã dùng để chỉnh ngưỡng"*.
3. **Cổng toàn vẹn đầu vào (Pre-Selection Integrity Gate):**
   - Ảnh `.jpg` mở được bằng `Pillow`, đúng kích thước `1280 × 720`.
   - File `ins_seg` PNG đúng `mode == "RGBA"`, kích thước `1280 × 720`, có ít nhất `1` pixel hợp lệ (`category_id > 0`).
   - Frame phải có ít nhất `1` box `det_20` hợp lệ để so sánh với mask.
4. **Lấy mẫu phân tầng theo 6 nhóm tiêu chí (`seed=42`, mục tiêu `300 ảnh`) cho Pilot đối sánh:**
   - Thuật toán gán nhãn nhóm theo thứ tự **nhóm hiếm nhất trước (rarest-bucket first)** để không đếm trùng 1 ảnh vào nhiều nhóm:
     - **Nhóm 1 — Đông xe & che khuất (`crowded_occluded`, chỉ tiêu `50 ảnh`):** `>= 5` `box2d` và `>= 2` object có `occluded == True` *(kiểm tra chống báo giả trùng BBox)*.
     - **Nhóm 2 — Vật thể nhỏ (`small_objects`, chỉ tiêu `50 ảnh`):** có `person`, `rider`, `bike`, `motor`, `traffic light` hoặc `traffic sign` với `width <= 24` hoặc `height <= 24` *(kiểm tra ngưỡng theo class vs ngưỡng cứng `B2`)*.
     - **Nhóm 3 — Chạm biên (`boundary_truncated`, chỉ tiêu `50 ảnh`):** có `truncated == True` và box chạm rìa (`x1 <= 2`, `y1 <= 2`, `x2 >= 1278`, hoặc `y2 >= 718`) *(kiểm tra luật chéo `truncated`)*.
     - **Nhóm 4 — Điều kiện ánh sáng/thời tiết khó (`adverse_conditions`, chỉ tiêu `50 ảnh`):** `timeofday == "night"` hoặc `weather in {"rainy", "snowy", "foggy"}` hoặc `scene == "highway"` *(chống bias chỉ chạy đẹp ban ngày)*.
     - **Nhóm 5 — Segmentation đa mảnh (`seg_multi_fragment`, chỉ tiêu `50 ảnh`):** một `instance_id` trong mask tách thành `>= 2` thành phần liên thông *(kiểm tra `FR-06` Mask ↔ BBox)*.
     - **Nhóm 6 — Đa dạng lớp (`class_diversity`, chỉ tiêu `50 ảnh`):** có ít nhất 4 lớp đối tượng hoặc có lớp hiếm (`train`, `bus`, `rider`, `motor`, `bike`) để phủ thêm các hình dạng và phân phối lớp.
   - **Quy trình đối sánh trên cùng 300 ảnh:** mỗi ảnh được QC thủ công và QC tự động kèm người review kết quả. Hai lượt được phân công/ngẫu nhiên hóa để người QC ở lượt đầu không biết kết quả của lượt kia. Một lượt cross-review độc lập lập danh sách lỗi tham chiếu, sau đó Lead đối chiếu và chốt các điểm bất đồng.
   - Ghi riêng thời gian QC thủ công, thời gian chạy Auto-QC, thời gian người review kết quả, lỗi phát hiện trước cross-review và số vòng bị trả. So sánh hai quy trình theo cùng frame ID và nhóm tình huống. Bộ ca tiêm lỗi giả lập dùng riêng cho kiểm tra Precision/Recall của baseline, không trộn vào 300 ảnh Pilot.
   - Mỗi ảnh chỉ thuộc một nhóm theo thứ tự rarest-bucket-first. Nếu tập `val` không đủ 50 ảnh cho một nhóm, báo số thực có và dừng tạo manifest để chốt lại quota, không nhân bản ảnh để bù.
   - **Hồ sơ kiểm toán minh bạch (`SELECTION_AUDIT.json`):** Ghi số frame đã quét, phần giao `det_20`–`ins_seg`, số ảnh bị loại theo lý do, hash ảnh, seed và phân bố sáu nhóm.

---

### Task 0: Bộ lọc Phân tầng & Kiểm toán Dữ liệu BDD100K (`scripts/select_bdd100k_subset.py`)

**Files:**
- Create: `scripts/select_bdd100k_subset.py`
- Test: `tests/test_select_bdd100k_subset.py`

**Interfaces:**
- Consumes: Thư mục gốc BDD100K (`--bdd-root`) chứa `labels/det_20/det_val.json` (hoặc JSON chuẩn BDD100K), `images/`, `ins_seg/bitmasks/val/`, cùng danh sách ảnh cần loại trừ từ `private/mentor_test/` và `tests/fixtures/`.
- Produces:
  - `@dataclass(frozen=True) class BucketQuotas`: cấu hình chỉ tiêu 6 nhóm, mỗi nhóm 50 ảnh, tổng 300 ảnh.
  - `collect_excluded_image_names(roots: list[Path]) -> set[str]` (quét `private/mentor_test` và `tests/fixtures`, trích xuất cả tên gốc lẫn hậu tố UUID BDD100K như `bc5fadac-fa6dd225.jpg`).
  - `select_stratified_subset(bdd_root: Path, out_dir: Path, quotas: BucketQuotas, seed: int = 42, excluded_names: Optional[set[str]] = None) -> dict[str, Any]` — thực hiện lọc giao tập, kiểm tra toàn vẹn ảnh/mask, chọn 300 ảnh phân tầng và xuất `SELECTION_AUDIT.json` + `SELECTION_SUMMARY.md`.

- [ ] **Step 1: Viết bộ unit test thất bại trong `tests/test_select_bdd100k_subset.py`**

Dựng một thư mục BDD100K giả lập nhỏ trong `tmp_path` (ảnh `1280×720` bằng `Pillow`, mask RGBA PNG hợp lệ, kèm 1 ảnh cố ý sai kích thước `640×480`, 1 ảnh thiếu `ins_seg`, 1 ảnh trùng UUID với `mentor_test`) để kiểm tra 5 kịch bản:
1. `test_excludes_leakage_from_mentor_test_and_fixtures`: ảnh có UUID trùng `A01_bc5fadac-fa6dd225.jpg` bị loại và ghi nhận trong `audit["excluded_leakage_count"]`.
2. `test_rejects_missing_ins_seg_and_wrong_dimensions`: ảnh thiếu file `ins_seg` hoặc sai kích thước `1280×720` bị loại ở Integrity Gate, không lọt vào tập chọn.
3. `test_stratified_selection_is_deterministic_with_seed`: chạy 2 lần cùng `seed=42` trả ra danh sách `frame_id` giống hệt nhau 100%.
4. `test_selects_300_unique_frames_with_50_per_bucket`: chọn đúng 300 frame duy nhất, 50 frame cho mỗi nhóm và không trùng ảnh giữa nhóm.
5. `test_writes_selection_audit_json_and_summary_md`: sinh đủ `SELECTION_AUDIT.json` (có số ảnh quét/loại, phân bố 6 nhóm, hash ảnh và split) và `SELECTION_SUMMARY.md` bằng tiếng Việt.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_select_bdd100k_subset.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError: No module named 'scripts.select_bdd100k_subset'`).

- [ ] **Step 3: Cài đặt `scripts/select_bdd100k_subset.py`**

Cài đặt hàm lọc giao tập `det_20` ∩ `ins_seg`, kiểm tra kích thước ảnh & kênh `RGBA`, gắn nhãn bucket theo rarest-bucket first, chọn bộ Pilot 300 ảnh và xuất `SELECTION_AUDIT.json` + `SELECTION_SUMMARY.md`.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_select_bdd100k_subset.py -v`
Kỳ vọng: PASS (5/5 test).

- [ ] **Step 5: Commit**

```bash
git add scripts/select_bdd100k_subset.py tests/test_select_bdd100k_subset.py
git commit -m "feat(benchmark): add stratified BDD100K subset selector with anti-leakage audit"
```

---

### Task 1: Bộ Chấm điểm Ground Truth & Hai Mô hình Baseline Tự động (`src/qc_engine/benchmark/`)

**Files:**

- Create: `src/qc_engine/benchmark/__init__.py`
- Create: `src/qc_engine/benchmark/baselines.py`
- Create: `src/qc_engine/benchmark/evaluator.py`
- Create: `configs/baseline_protocol.yaml`
- Create: `configs/manual_log.template.csv`
- Test: `tests/test_benchmark_evaluator.py`

**Interfaces:**

- Consumes: `FrameRecord`, `ErrorRecord`, `QCConfig`, `run_qc`, các Rule hiện có trong `src/qc_engine/rules/`, và cấu trúc thực tế của `private/mentor_test/*/MANIFEST_BAO_CAO.csv`.
- Produces:
  - `@dataclass(frozen=True) class ManifestEntry`: `tc_id: str`, `suite_id: str`, `frame_id: str`, `is_positive: bool`, `expected_error_type: Optional[str]`, `expected_severity: Optional[str]`, `annotation_hint: Optional[str]`.
  - `@dataclass(frozen=True) class ManualLogEntry`: `reviewer_name: str`, `mode: Literal["manual_only", "autoqc_assisted"]`, `suite_id: str`, `frame_count: int`, `total_seconds: float`, `errors_caught_before_cross_review: int`, `total_real_errors: int`, `returned_rounds: int`, `notes: str`.
  - `@dataclass class BenchmarkMetrics`: `system_name: str`, `tp: int`, `fp: int`, `fn: int`, `hard_neg_total: int`, `hard_neg_fp: int`, `precision: float`, `recall: float`, `f1: float`, `error_only_precision: float`, `error_only_recall: float`, `latency_ms_total: float`, `latency_ms_per_frame: float`, `estimated_review_sec: float`, `speedup_vs_manual: float`, `gate_match_rate: float`, `manual_source_label: Literal["[Đo thực tế]", "[Ước lượng tham chiếu]"]`.
  - `load_manifest_entries(csv_path: Path, suite_id: str) -> list[ManifestEntry]` trong `evaluator.py`.
  - `load_manual_log(csv_path: Path) -> list[ManualLogEntry]` trong `evaluator.py` (kiểm tra đủ 9 cột bắt buộc của `configs/manual_log.template.csv`, từ chối giá trị âm hoặc `mode` không hợp lệ).
  - `run_schema_only_baseline(frames: list[FrameRecord], config: QCConfig, profile_name: str) -> list[ErrorRecord]` trong `baselines.py` (**Baseline B1**: chỉ kiểm tra ảnh lỗi/sai kích thước và tên class/shape thô qua `TaxonomyRule`, đại diện cho bước kiểm tra schema cơ bản khi import CVAT — bỏ sót toàn bộ lỗi BBox biên/nhỏ/trùng, thuộc tính chéo, Polygon tự cắt, Mask–BBox, SemSeg overlap/gap).
  - `run_naive_threshold_baseline(frames: list[FrameRecord], config: QCConfig, profile_name: str) -> list[ErrorRecord]` trong `baselines.py` (**Baseline B2**: chạy bộ quy tắc hình học với ngưỡng cứng toàn cục — không có ngoại lệ kích thước riêng theo class như `traffic light`, không hạ cấp `WARNING` khi `occluded=True` / khác `z_order`, chỉ dùng `IoU` đơn lẻ không kèm tiêu chí kép cho vật nhỏ, không sửa/kiểm tra đặc thù Bezier/SemSeg nâng cao).
  - `evaluate_system_predictions(system_name: str, predictions: list[ErrorRecord], ground_truth: list[ManifestEntry], total_frames: int, latency_ms_total: float, protocol: dict[str, Any]) -> BenchmarkMetrics` trong `evaluator.py`.

- [ ] **Step 1: Khảo sát tiêu đề cột thực tế của 3 file `MANIFEST_BAO_CAO.csv` và viết unit test thất bại trong `tests/test_benchmark_evaluator.py`**

Đọc 3 file `private/mentor_test/*/MANIFEST_BAO_CAO.csv` (nếu có trên máy) để chốt ánh xạ cột chính xác, sau đó viết 5 unit test độc lập trong `tests/test_benchmark_evaluator.py`:

1. `test_one_to_one_matching_counts_duplicate_prediction_as_fp`: 1 lỗi thật trên `A02.jpg`, công cụ bắn 2 bản ghi cùng `error_type` -> `tp == 1`, `fp == 1`, `recall == 1.0`, `precision == 0.5`.
2. `test_zero_predictions_returns_zero_precision_without_nan`: `predictions = []` trên 3 lỗi thật -> `tp == 0`, `fp == 0`, `fn == 3`, `precision == 0.0`, `recall == 0.0`, `f1 == 0.0`.
3. `test_hard_negative_entries_tracked_separately_from_recall_denominator`: truyền 2 ca Positive và 2 ca Hard Negative (1 ca bị B2 báo nhầm `BBOX_TOO_SMALL` trên `traffic light` `6x10 px`) -> `hard_neg_total == 2`, `hard_neg_fp == 1`, mẫu số Recall vẫn là `2`.
4. `test_naive_threshold_baseline_produces_false_positives_that_t022_avoids`: dựng `FrameRecord` chứa `traffic light` `6x10 px` hợp lệ và 2 `car` chồng lấn có `occluded=True` -> xác nhận `B2` bắn lỗi `ERROR` giả trong khi `T022 Auto-QC` xử lý chính xác.
5. `test_speedup_calculation_against_manual_protocol`: với `manual_sec_per_frame = 45.0`, `human_verify_sec_per_finding = 5.0`, kiểm tra `speedup_vs_manual` tính đúng công thức `T_manual / (T_engine + N_pred * T_verify)` và gắn nhãn `manual_source_label == "[Ước lượng tham chiếu]"`.
6. `test_load_manual_log_uses_measured_human_timing`: nạp `manual_log.csv` có 2 dòng cùng `suite_id=pilot_300`, mỗi dòng `300 frame`, lần lượt `manual_only` và `autoqc_assisted`, rồi xác nhận log ghép cặp đúng và tính `speedup` từ thời gian đo thật.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_benchmark_evaluator.py -v`
Kỳ vọng: FAIL (`ModuleNotFoundError: No module named 'qc_engine.benchmark'`).

- [ ] **Step 3: Tạo `configs/baseline_protocol.yaml`, `baselines.py` và `evaluator.py`**

Khai báo rõ các tham số chuẩn trong `configs/baseline_protocol.yaml` (`manual_sec_per_frame: 45.0`, `human_verify_sec_per_finding: 5.0`, `warmup_runs: 1`, `timed_runs: 5`), tạo file mẫu `configs/manual_log.template.csv` gồm đúng 9 cột (`reviewer_name,mode,suite_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes`) để nhóm ghi riêng hai lượt QC trên cùng 300 frame. Báo cáo ghép cặp theo `suite_id`, xác nhận cả hai mode có cùng `frame_count`, rồi tính thời gian thủ công so với Auto-QC + review. Cài đặt `load_manual_log()`, `run_schema_only_baseline`, `run_naive_threshold_baseline` và hàm ghép cặp 1–1 trong `evaluator.py`.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_benchmark_evaluator.py -v`
Kỳ vọng: PASS (5/5 test).

- [ ] **Step 5: Commit**

```bash
git add configs/baseline_protocol.yaml src/qc_engine/benchmark/__init__.py src/qc_engine/benchmark/baselines.py src/qc_engine/benchmark/evaluator.py tests/test_benchmark_evaluator.py
git commit -m "feat(benchmark): add baseline runners and 1-to-1 ground-truth evaluator"
```

---

### Task 2: Công cụ Dòng lệnh Chạy So sánh Toàn diện & Sinh Báo cáo (`scripts/compare_baselines.py`)

**Files:**

- Create: `scripts/compare_baselines.py`
- Test: `tests/test_compare_baselines_cli.py`

**Interfaces:**

- Consumes: `src/qc_engine/benchmark/` và `configs/baseline_protocol.yaml` từ Task 1; các bộ dữ liệu trong `private/mentor_test/` (hoặc bộ benchmark tổng hợp dự phòng khi chạy ở môi trường CI sạch).
- Produces:
  - CLI `python scripts/compare_baselines.py [--suites all|ts01|ts02|ts03] [--protocol configs/baseline_protocol.yaml] [--manual-log <csv>] [--out-dir reports/benchmark] [--report-md docs/BASELINE_VS_T022_REPORT.md]`.
  - Xuất 3 đầu ra tái lập 100%:
    1. `reports/benchmark/baseline_comparison.csv` (bảng phẳng từng hệ thống `B0_Manual_Checklist`, `B1_Schema_Only`, `B2_Naive_Fixed_Threshold`, `T022_AutoQC` theo từng Suite và tổng gộp `OVERALL`).
    2. `reports/benchmark/baseline_comparison.json` (đầy đủ số liệu chi tiết từng Test Case `TP`/`FP`/`FN`, độ trễ trung vị `ms`, `config_sha256`).
    3. `docs/BASELINE_VS_T022_REPORT.md` (báo cáo phân tích tiếng Việt chuẩn học thuật gồm: Phương pháp luận, Thiết kế 3 Baseline, Bảng tổng hợp kết quả định lượng có cột **`Nguồn đo B0`** phân biệt rõ `[Đo thực tế]` từ `--manual-log` với `[Ước lượng tham chiếu]` từ YAML, Phân tích từng ca lỗi điển hình nơi T022 vượt trội B1/B2, Phân tích tốc độ so với B0 và Giới hạn trung thực của phương pháp Rule-Based đối với lỗi ngữ nghĩa).

- [ ] **Step 1: Viết bộ test CLI thất bại trong `tests/test_compare_baselines_cli.py`**

Kiểm tra 3 kịch bản:

1. `test_compare_baselines_cli_generates_csv_json_and_vietnamese_markdown`: chạy `main(["--out-dir", str(tmp_path), "--report-md", str(md_path)])` -> mã thoát `0`, sinh đủ file `.csv`, `.json` và `.md`; trong `.json` có đủ 4 hệ thống (`B0_Manual_Checklist`, `B1_Schema_Only`, `B2_Naive_Fixed_Threshold`, `T022_AutoQC`).
2. `test_t022_outperforms_b1_recall_and_b2_precision`: kiểm tra trực tiếp trên số liệu tổng `OVERALL` trong JSON rằng `T022_AutoQC.recall > B1_Schema_Only.recall`, `T022_AutoQC.precision >= B2_Naive_Fixed_Threshold.precision` và `T022_AutoQC.f1 >= 0.90`.
3. `test_compare_baselines_fallback_works_when_private_dir_missing`: truyền `--data-root` trỏ tới thư mục không có `mentor_test` -> script tự chạy trên bộ benchmark dự phòng mà không crash, trả mã `0`.

- [ ] **Step 2: Chạy test để xác nhận FAIL**

Chạy: `pytest tests/test_compare_baselines_cli.py -v`
Kỳ vọng: FAIL (chưa có `scripts/compare_baselines.py`).

- [ ] **Step 3: Cài đặt `scripts/compare_baselines.py`**

Xây dựng luồng nạp dữ liệu cho cả 3 Profile (`TS-01` CVAT Urban, `TS-02` SemSeg, `TS-03` BDD100K + `ins_seg`), đo thời gian với 1 lần warm-up + trung vị 5 lần chạy, xuất CSV/JSON qua `pandas` / `json` và kết xuất tài liệu tiếng Việt `docs/BASELINE_VS_T022_REPORT.md` có bảng Markdown định dạng chuẩn.

- [ ] **Step 4: Chạy test để xác nhận PASS**

Chạy: `pytest tests/test_compare_baselines_cli.py -v`
Kỳ vọng: PASS (3/3 test).

- [ ] **Step 5: Commit**

```bash
git add scripts/compare_baselines.py tests/test_compare_baselines_cli.py
git commit -m "feat(benchmark): add compare_baselines CLI and Markdown/CSV/JSON report generator"
```

---

### Task 3: Chạy Thực nghiệm Chuẩn hóa & Xuất Báo cáo Chính thức (`docs/BASELINE_VS_T022_REPORT.md`)

**Files:**

- Create: `docs/BASELINE_VS_T022_REPORT.md`
- Modify: `README.md` (thêm mục liên kết ngắn dẫn tới báo cáo so sánh Baseline & câu lệnh tái lập số liệu)

**Interfaces:**

- Consumes: `scripts/compare_baselines.py` từ Task 2 và kho dữ liệu thực tế `private/mentor_test/` (`TS-01`, `TS-02`, `TS-03`).
- Produces: Báo cáo đối sánh hoàn chỉnh `docs/BASELINE_VS_T022_REPORT.md` với số liệu đo thật trên máy, sẵn sàng trích dẫn trực tiếp vào slide Demo Day và trả lời phản biện của Mentor/Advisor.

- [ ] **Step 1: Thực thi lệnh benchmark trên toàn bộ 3 Test Suite thực tế**

Chạy: `python scripts/compare_baselines.py --suites all --out-dir reports/benchmark --report-md docs/BASELINE_VS_T022_REPORT.md`
Kỳ vọng: Mã thoát `0`, in bảng tóm tắt ra màn hình và ghi `docs/BASELINE_VS_T022_REPORT.md`.

- [ ] **Step 2: Kiểm chứng các ngưỡng mục tiêu MVP trong báo cáo vừa xuất**

Kiểm tra trong `reports/benchmark/baseline_comparison.json` và `docs/BASELINE_VS_T022_REPORT.md`:

- `T022_AutoQC`: `Recall >= 95%`, `Precision (ERROR) >= 90%`, `Hard-Negative FP == 0`, `Gate Match Rate == 100%` (`REWORK` trên cả 3 Suite lỗi), `Speedup vs Manual >= 5.0x`.
- Bảng đối chiếu làm nổi bật rõ: vì sao `B1 (Schema-Only)` bỏ lọt lỗi hình học (Recall thấp) và vì sao `B2 (Naive Fixed-Threshold)` gây báo giả trên đèn giao thông nhỏ & xe che khuất (Precision thấp hơn T022).

- [ ] **Step 3: Bổ sung mục hướng dẫn tái lập Benchmark vào `README.md` và chạy toàn bộ `pytest`**

Cập nhật đường dẫn tới `docs/BASELINE_VS_T022_REPORT.md` trong `README.md`, sau đó chạy: `pytest -q`
Kỳ vọng: Toàn bộ test trong dự án PASS 100%, dữ liệu gốc trong `private/mentor_test/` và `tests/fixtures/` giữ nguyên trạng thái sạch (`git status` không có thay đổi ngoài ý muốn).

- [ ] **Step 4: Commit**

```bash
git add docs/BASELINE_VS_T022_REPORT.md README.md
git commit -m "docs(benchmark): publish quantitative Baseline vs T022 Auto-QC comparison report"
```
