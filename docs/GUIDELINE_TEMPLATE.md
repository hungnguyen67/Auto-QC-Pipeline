# Form trống — thiết lập QC Guideline

> Đây là biểu mẫu trống, không chứa sẵn ngưỡng hay cấu hình riêng cho job nào. Điền trực tiếp các giá trị trong khối YAML ở cuối tài liệu. Không upload trước khi điền các trường bắt buộc.

## Trường bắt buộc

- `guideline.id`: mã riêng của guideline, ví dụ `qc-job-2026-001`.
- `guideline.version`: phiên bản, ví dụ `1.0`.
- `qc_config.dataset.profile` và `qc_config.dataset.format`: chọn đúng một cặp trong danh sách:
  - `cvat_bbox_polygon_polyline` + `cvat_xml`
  - `cvat_semantic_seg` + `cvat_xml`
  - `bdd100k` + `bdd100k`

## Trường tùy chọn

- `expected_image_size`: kích thước `[rộng, cao]` tính bằng px; bỏ trống nếu không kiểm tra kích thước ảnh.
- `allowed_image_extensions`: danh sách phần mở rộng ảnh được phép.
- `gate.warn_ratio_hold`: tỷ lệ từ `0` đến `1`; ví dụ `0.10` tương ứng 10%.
- `class_alias_map`: ánh xạ tên class nguồn sang tên class chuẩn.
- `profiles`: chỉ khai báo khi cần thay đổi hình dạng hoặc thuộc tính bắt buộc. Khi khai báo một profile, phải điền đầy đủ cấu hình profile đó.
- `rules`: chỉ thêm rule cần ghi đè. Rule không khai báo sẽ dùng giá trị mặc định của ứng dụng. Các giá trị ngưỡng bắt buộc trong rule đã khai báo không được để trống.

Giữ nguyên cấu trúc YAML và thụt lề. Sau khi hoàn tất, upload tài liệu vào mục **QC Guideline theo lượt**, xem trước các giá trị được trích xuất, rồi xác nhận trước khi chạy QC.

## Khối cấu hình để điền

```yaml
guideline:
  id: ""
  version: ""
  approval_status: ""

qc_config:
  dataset:
    profile: ""
    format: ""
    # expected_image_size: [rộng, cao]
    # allowed_image_extensions: []
    # verify_image_dimensions: true

  gate: {}
  class_alias_map: {}
  profiles: {}
  rules: {}
```

## Ví dụ các trường rule có thể thêm

Các dòng dưới đây chỉ là tên trường hướng dẫn, chưa phải cấu hình. Chỉ bỏ dấu `#` ở các trường cần ghi đè và điền giá trị hợp lệ; nếu không cần ghi đè thì để nguyên dạng chú thích.

```yaml
# gate:
#   warn_ratio_hold: <tỷ lệ từ 0 đến 1>
#
# rules:
#   bbox_bounds:
#     tolerance_px: <0 đến 10, bước 0.5>
#   bbox_tiny:
#     min_width_px: <1 đến 50, số nguyên>
#     min_height_px: <1 đến 50>
#   bbox_duplicate:
#     iou_error_threshold: <0.50 đến 0.99, bước 0.01>
```
