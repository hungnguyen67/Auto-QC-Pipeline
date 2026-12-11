# Checklist Pilot BDD100K — Manual QC vs Auto-QC

Dùng checklist này cho từng đợt chạy. Chỉ đánh dấu hoàn tất khi có artifact hoặc log để đối chiếu.

## Thông tin đợt chạy

- Mã đợt / suite: `TS_PILOT_BDD_VAL_300`
- Lead: ____________________
- QC / Reviewer: ____________________
- Annotator: ____________________
- Cross-reviewer độc lập: ____________________
- Ngày chạy: ____________________
- Mã các job: ____________________

## A. Dữ liệu và mẫu pilot

- [ ] Đã tải và chấp nhận license BDD100K.
- [ ] Có 1.000 ảnh `10K val` và 1.000 polygon/mask `ins_seg val` từ Kaggle.
- [ ] Đã ghi nhận hai nguồn bbox đối chiếu không có frame ID giao với `ins_seg val`; bbox trong pilot là proxy suy từ polygon.
- [ ] Không dùng pilot hiện tại để kết luận độ bắt lỗi bbox độc lập hoặc lỗi lệch box–mask.
- [ ] Preset pilot dùng profile riêng bỏ qua kiểm tra thuộc tính bắt buộc không có trong nguồn `ins_seg`.
- [ ] Đã giải nén vào đúng cấu trúc `data/raw/bdd100k/` theo [runbook](./BDD100K_PILOT_RUNBOOK.md).
- [ ] Chỉ dùng split `val`.
- [ ] Đã chạy `scripts/select_bdd100k_subset.py` với `seed=42`, mục tiêu 50 ảnh/nhóm.
- [ ] `SELECTION_AUDIT.json` xác nhận ảnh–polygon–mask cùng frame và không có lỗi integrity.
- [ ] Đã xem `SELECTION_SUMMARY.md`; đủ 300 ảnh, 50 mỗi proxy nhóm: đông đối tượng, vật thể nhỏ, chạm biên, độ sáng thấp, polygon nhiều đỉnh, đa dạng lớp.
- [ ] Đã kiểm tra `SELECTION_MANIFEST.csv`, hash ảnh và danh sách frame ID.
- [ ] Cùng một danh sách frame ID được dùng trong cả hai luồng.

**Số ảnh thực chạy:** ______ / 300  
**Giới hạn nguồn nhãn / quyết định nếu thiếu quota:** ______________________________________________

## B. Chạy hai luồng trên cùng job

Mỗi `job_id` có đúng một dòng cho mỗi mode trong `manual_log.csv`.

### Manual Only — Baseline

- [ ] Người QC không xem kết quả Auto-QC trước khi hoàn tất lượt này.
- [ ] Bắt đầu tính giờ khi mở job; dừng khi QC xong và sẵn sàng nộp, trước cross-review.
- [ ] Ghi số lỗi thật tìm được trước cross-review.
- [ ] Ghi số lần job bị trả lại để sửa trước khi được chấp nhận.
- [ ] Lưu danh sách lỗi theo frame và annotation ID để cross-review đối chiếu.

### Auto-QC + Reviewer — Pilot

- [ ] Chạy Auto-QC trên đúng cùng frame ID và cấu hình đã chốt.
- [ ] Reviewer xác nhận hoặc loại từng cảnh báo; không tính cảnh báo máy chưa được người xác nhận là lỗi thật.
- [ ] Tính giờ từ lúc bắt đầu chạy Auto-QC đến khi reviewer hoàn tất và job sẵn sàng nộp, trước cross-review.
- [ ] Ghi số lỗi thật tìm được trước cross-review.
- [ ] Ghi số lần job bị trả lại để sửa trước khi được chấp nhận.
- [ ] Lưu output QC và danh sách lỗi người xác nhận.

## C. Cross-review và Ground Truth

- [ ] Cross-reviewer kiểm tra độc lập, không dùng danh sách cảnh báo Auto-QC làm Ground Truth.
- [ ] Cross-reviewer lập danh sách lỗi cuối cùng theo frame, annotation ID, loại lỗi và mức độ.
- [ ] Lead phân xử các điểm bất đồng giữa hai luồng và cross-review.
- [ ] Đã chốt tổng số lỗi thật `total_real_errors` cho từng job.
- [ ] Đã lập `MANIFEST_GROUNDTRUTH.csv` từ kết quả đã adjudicate; không sửa manifest theo output máy.
- [ ] Với mỗi mode, `errors_caught_before_cross_review` là số lỗi Ground Truth duy nhất đã tìm thấy trước cross-review; không đếm trùng.

## D. Log và kiểm tra tính công bằng

- [ ] Đã điền `configs/manual_log.template.csv` thành `manual_log.csv`.
- [ ] Mỗi job có một cặp `manual_only` / `autoqc_assisted` với cùng `suite_id`, `job_id`, `frame_count` và `total_real_errors`.
- [ ] `total_seconds` gồm toàn bộ thời gian của luồng tương ứng; Auto-QC + Reviewer bao gồm thời gian máy và thời gian reviewer.
- [ ] `returned_rounds` chỉ đếm số lần job thực sự bị trả lại để sửa; không đếm số cảnh báo hoặc số lỗi.
- [ ] Không điền ước lượng vào cột thời gian đo thực tế.

## E. Chạy báo cáo

```powershell
python scripts/compare_baselines.py `
  --suites pilot_bdd `
  --pilot-bdd-dir work/bdd100k_pilot_300 `
  --manual-log work/bdd100k_pilot_300/manual_log.csv `
  --out-dir reports/bdd100k_pilot_300 `
  --report-md reports/bdd100k_pilot_300/REPORT.md
```

- [ ] Lệnh chạy thành công và không dùng synthetic fallback.
- [ ] JSON xác nhận đúng số frame, số positive / hard-negative và cấu hình QC.
- [ ] Đã xem `baseline_comparison.csv`, `baseline_comparison.json` và `REPORT.md`.
- [ ] Đã đối chiếu báo cáo với `manual_log.csv` và Ground Truth đã chốt.

## F. Ghi kết quả

| Chỉ số | Manual Only | Auto-QC + Reviewer |
|---|---:|---:|
| Số job |  |  |
| Số frame |  |  |
| Tổng thời gian |  |  |
| Giây / ảnh |  |  |
| Lỗi bắt trước cross-review / tổng lỗi thật |  |  |
| Tỷ lệ lỗi bắt trước cross-review |  |  |
| Tổng vòng job bị trả lại |  |  |
| Trung bình vòng trả lại / job |  |  |

- Speedup: ______ ×
- Chênh lệch tỷ lệ bắt lỗi: ______ điểm phần trăm
- Chênh lệch vòng trả lại trung bình/job: ______
- Sai lệch hoặc giới hạn cần báo cáo: _________________________________________

## Trạng thái hiện tại

- [ ] Có đủ dữ liệu BDD100K val trong workspace.
- [ ] Đã tạo và kiểm tra bộ 300 ảnh.
- [ ] Pilot segmentation-only; bbox độc lập chưa sẵn sàng.
- [ ] Đã hoàn tất hai luồng QC và cross-review.
- [ ] Đã có log người thật và Ground Truth Lead chốt.
- [ ] Đã sinh báo cáo pilot cuối.

Không công bố chỉ số pilot nếu chưa hoàn tất các mục dữ liệu, cross-review, log và Ground Truth. Smoke test trên bộ nhỏ chỉ xác nhận pipeline chạy được.
