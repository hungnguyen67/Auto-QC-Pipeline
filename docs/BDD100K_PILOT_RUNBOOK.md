# Chạy Pilot BDD100K: Baseline → Auto-QC → Cross-Review

## 1. Chuẩn bị dữ liệu

BDD100K yêu cầu chấp nhận điều khoản dữ liệu. Trong workspace này, dữ liệu val được tải từ các mirror Kaggle sau; mirror không phải nguồn phát hành chính thức:

- [`hngbimnh/bdd100k-images-10k`](https://www.kaggle.com/datasets/hngbimnh/bdd100k-images-10k): 1.000 ảnh `images/10k/val` đã tải.
- [`mohotta/bdd100k-ins-seg-labels-trainvalx`](https://www.kaggle.com/datasets/mohotta/bdd100k-ins-seg-labels-trainvalx): polygon và 1.000 mask `ins_seg val`.
- [`ronanjanet/bdd100k-labels`](https://www.kaggle.com/datasets/ronanjanet/bdd100k-labels) và [`solesensei/solesensei_bdd100k`](https://www.kaggle.com/datasets/solesensei/solesensei_bdd100k): đã tải để tìm nhãn box khớp frame.

Hai bộ nhãn box đã đối chiếu đều có **0 ID trùng** với 1.000 ảnh/mask `ins_seg val`. Vì vậy pilot hiện tại là pilot segmentation; bbox trong JSON được tạo bằng hộp bao polygon để app có thể hiển thị/chạy rule, không phải nhãn bbox độc lập. Không dùng kết quả này để kết luận recall bbox hoặc độ lệch box–mask.

Preset pilot dùng profile riêng `bdd100k_ins_seg_pilot`, bỏ qua các kiểm tra thuộc tính bắt buộc ở cấp frame và annotation vì nguồn `ins_seg` không cung cấp chúng. Các rule hình học vẫn chạy; bbox proxy vẫn không phải ground truth.

Giải nén vào `data/raw/bdd100k/`. Chỉ dùng `val`. Không đưa file ZIP hoặc dữ liệu gốc vào Git; `data/raw/` và `work/` đã được ignore.

```text
data/raw/bdd100k/
├── images/10k/val/*.jpg
└── labels/
    └── ins_seg/
        ├── bitmasks/val/*.png
        └── polygons/ins_seg_val.json
```

`ins_seg val` là nguồn annotation dùng cho bộ này. Sáu quota lấy mẫu là: frame đông đối tượng, vật thể nhỏ, đối tượng chạm biên, ảnh độ sáng thấp (proxy), polygon nhiều đỉnh và đa dạng lớp. Nhóm độ sáng là phép đo pixel đơn giản, chưa được xác nhận bằng metadata thời tiết/thời điểm. Các nhóm chỉ bảo đảm độ phủ lấy mẫu, không phải nhãn lỗi QC.

## 2. Tạo bộ 300 ảnh

Trong PowerShell, từ thư mục dự án:

```powershell
python scripts/select_bdd100k_subset.py `
  --bdd-root data/raw/bdd100k `
  --out-dir private/mentor_test/08_bdd100k_pilot_300 `
  --target-per-bucket 50 `
  --seed 42
```

Script kiểm tra tên ảnh/mask/polygon, ảnh 1280×720, mask RGBA có foreground và trùng hash với fixtures/mentor samples. Bbox được suy ra từ polygon do không có nhãn độc lập khớp ID. Chọn ảnh val duy nhất vào sáu nhóm trên. Kết quả đang được lưu ở `private/mentor_test/08_bdd100k_pilot_300/` để app dùng trực tiếp: `images/`, `ins_seg/`, `annotations.json`, `SELECTION_MANIFEST.csv`, `SELECTION_AUDIT.json`, `SELECTION_SUMMARY.md`. Preset xuất hiện trong app với tên `BDD100K · Pilot val 300 (seg; bbox proxy)`.

Nếu quota không đủ, script ghi rõ thiếu hụt và không nhân bản ảnh. Khi đó báo cáo số thực có và chọn bổ sung từ cùng split `val` sau khi xem lại tiêu chí; không chuyển sang `train` để đủ 300.

## 3. Chạy quy trình đối sánh

Tạo một job 300 ảnh trong CVAT và giữ nguyên danh sách ảnh ở cả hai nhánh:

1. **Manual Only:** QC thủ công, ghi thời gian từ lúc bắt đầu đến khi nộp, số lỗi tìm được trước cross-review và số vòng job bị trả lại.
2. **Auto-QC + Reviewer:** chạy T022 trên cùng job, reviewer xác nhận/sửa cảnh báo, ghi tổng thời gian gồm chạy máy và review, các lỗi tìm được trước cross-review, số vòng trả lại.
3. **Cross-review độc lập:** reviewer thứ hai lập danh sách lỗi tham chiếu. Lead phân xử bất đồng và chốt Ground Truth. Không dùng cảnh báo Auto-QC làm Ground Truth.

Điền `configs/manual_log.template.csv` với hai dòng có cùng `suite_id=TS_PILOT_BDD_VAL_300`, cùng `job_id`, cùng `frame_count=300` và cùng `total_real_errors` đã chốt. Một dòng cho `manual_only`, một dòng cho `autoqc_assisted`. Nếu có nhiều job, thêm một cặp dòng cho mỗi `job_id`; báo cáo kiểm tra cặp job dùng cùng số ảnh và cùng Ground Truth.

Điền `MANIFEST_GROUNDTRUTH.csv` từ template `configs/MANIFEST_GROUNDTRUTH_BDD.template.csv`: mỗi lỗi đã được Lead chốt là một dòng positive; các frame/đối tượng sạch được ghi hard-negative với `is_positive=false`, `expected_severity=PASS`, `expected_error_type=NONE`. Đặt `suite_id=TS_PILOT_BDD_VAL_300`, `frame_id` đúng tên JPG. Không ghi prediction của T022 vào manifest.

Chạy so sánh và sinh CSV/JSON/báo cáo:

```powershell
python scripts/compare_baselines.py `
  --suites pilot_bdd `
  --pilot-bdd-dir private/mentor_test/08_bdd100k_pilot_300 `
  --manual-log work/bdd100k_pilot_300/manual_log.csv `
  --out-dir reports/bdd100k_pilot_300 `
  --report-md reports/bdd100k_pilot_300/REPORT.md
```

Chỉ số pilot gồm Precision/Recall/F1 so với Ground Truth, `% lỗi bắt được trước cross-review`, tổng thời gian và giây/ảnh cho mỗi quy trình, speedup, tổng vòng bị trả lại, trung bình vòng/job và bảng riêng từng job. Báo cáo đánh dấu thời gian đo người thật; không thay bằng ước lượng 45 giây/ảnh khi đã có log.

## 4. Môi trường Python

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/select_bdd100k_subset.py --help
.\.venv\Scripts\python.exe scripts/compare_baselines.py --help
```

Không thể tính kết quả pilot thực nếu thiếu log QC của người thật và Ground Truth sau cross-review. Bộ hiện tại chỉ hỗ trợ đánh giá luồng segmentation và một số proxy box; cần bộ ảnh/nhãn bbox cùng frame trước khi báo cáo chỉ số bbox hoặc box–mask. Báo cáo CI/smoke test chỉ xác nhận pipeline hoạt động, không thay thế pilot người thật trên 300 ảnh.
