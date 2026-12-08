# Guideline QC theo job — Drive 640×640 (Profile A)

> Bản 1.1 được điều chỉnh theo kết quả quét job Drive 50 frame và các lựa chọn đã xác nhận: ảnh 640×640, class `van` là BBox hợp lệ, `truncated` không bắt buộc. Đây là guideline riêng cho job này, không thay đổi cấu hình mặc định trong `configs/qc_config.yaml`.

Trong app, mở **Cấu hình** rồi thả file vào ô **QC Guideline theo lượt**. App trích xuất cấu hình để xem trước; chỉ bấm **Xác nhận dùng guideline** sau khi kiểm tra profile, định dạng và các ngưỡng. File Markdown, DOCX hoặc PDF phải giữ nguyên khối YAML máy đọc bên dưới; PDF scan/OCR chưa hỗ trợ.

## Metadata

- **Guideline ID:** `t022-drive-640x640`
- **Version:** `1.1`
- **Profile:** `cvat_bbox_polygon_polyline`
- **Định dạng annotation:** `cvat_xml`
- **Kích thước ảnh yêu cầu:** `640 × 640 px`
- **Phê duyệt:** `Người dùng xác nhận cho job Drive; chưa phải phê duyệt nghiệp vụ bên ngoài`

## Phạm vi kiểm tra

- Chấp nhận ảnh `.jpg`, `.jpeg`, `.png`; kiểm tra kích thước ảnh.
- Kiểm tra 11 class BBox: `pedestrian`, `rider`, `car`, `van`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`.
- Kiểm tra 2 class Polygon: `area/direct`, `area/alternative`.
- Kiểm tra 8 class Polyline: `lane/crosswalk`, `lane/double white`, `lane/double yellow`, `lane/double other`, `lane/road curb`, `lane/single white`, `lane/single yellow`, `lane/single other`.
- Mỗi BBox bắt buộc có `occluded` kiểu boolean. `truncated` là tùy chọn theo guideline đã xác nhận cho job này.

## Ngưỡng QC

| Quy tắc | Giá trị | Đơn vị | Diễn giải |
|---|---:|---|---|
| Kích thước ảnh yêu cầu | `640 × 640` | px | Khớp kích thước thực tế và metadata của 50 frame trong job. |
| Gate `warn_ratio_hold` | `0.10` | tỷ lệ frame | Từ 10% frame có WARNING chưa duyệt trở lên thì `HOLD`. |
| `bbox_bounds.tolerance_px` | `1.0` | px | Vượt biên không quá 1 px là WARNING; vượt hơn là ERROR. |
| `bbox_bounds.boundary_touch_px` | `2.0` | px | BBox cách biên không quá 2 px nhưng `truncated=false` là WARNING. |
| BBox nhỏ — rộng / cao / diện tích | `8 × 8` / `64` | px / px² | Ngưỡng mặc định cho BBox. |
| BBox nhiễu cứng `hard_noise_px` | `2.0` | px | BBox có kích thước không quá 2 px là ERROR. |
| Traffic light — rộng / cao / diện tích | `4 × 6` / `24` | px / px² | Override riêng theo class. |
| Traffic sign — rộng / cao / diện tích | `5 × 5` / `25` | px / px² | Override riêng theo class. |
| BBox trùng — IoU ERROR / WARNING | `0.90` / `0.75` | IoU | Kết hợp với điều kiện lệch tâm và tỷ lệ diện tích. |
| BBox trùng — lệch tâm tối đa | `0.10` | tỷ lệ đường chéo | `center distance / bbox diagonal`. |
| BBox trùng — tỷ lệ diện tích tối thiểu | `0.80` | tỷ lệ | `min(area) / max(area)`. |
| Polygon — Bezier samples | `8` | mẫu / segment | Số mẫu rời rạc cho mỗi segment Bezier. |
| Polygon — dung sai biên / diện tích tối thiểu | `1.0` / `16.0` | px / px² | Diện tích được kiểm tra sau `make_valid`. |
| Polyline — độ dài tối thiểu | `5.0` | px | Polyline ngắn hơn ngưỡng bị đánh dấu. |
| Polyline — segment jump ratio tối đa | `0.60` | tỷ lệ | Ngưỡng phát hiện segment bất thường dài. |

## Quyết định Gate

- `REWORK`: có ít nhất một ERROR.
- `HOLD`: không có ERROR nhưng tỷ lệ frame có WARNING chưa duyệt đạt `10%` trở lên.
- `RELEASE`: không có ERROR và tỷ lệ WARNING chưa duyệt thấp hơn `10%`.
- Người dùng phải xác nhận các ngưỡng được trích xuất trước khi chạy QC; không tự suy diễn giá trị bị thiếu.

## Khối cấu hình máy đọc

Khi import Markdown, bộ đọc guideline nên lấy các giá trị có thẩm quyền từ duy nhất khối YAML `qc_config` dưới đây. Phần văn bản phía trên dùng để người duyệt đối chiếu. Nếu có hai giá trị mâu thuẫn, dừng import và yêu cầu xác nhận thay vì tự chọn.

```yaml
guideline:
  id: "t022-drive-640x640"
  version: "1.1"
  approval_status: "user-confirmed-for-drive-test"

qc_config:
  dataset:
    profile: "cvat_bbox_polygon_polyline"
    format: "cvat_xml"
    expected_image_size: [640, 640]
    allowed_image_extensions: [".jpg", ".jpeg", ".png"]
    verify_image_dimensions: true

  gate:
    warn_ratio_hold: 0.10

  class_alias_map:
    pedestrian: "person"
    motor: "motorcycle"
    bike: "bicycle"
    "traffic light": "traffic_light"
    "traffic sign": "traffic_sign"

  profiles:
    cvat_bbox_polygon_polyline:
      allowed_shapes_by_class:
        pedestrian: ["bbox"]
        rider: ["bbox"]
        car: ["bbox"]
        van: ["bbox"]
        truck: ["bbox"]
        bus: ["bbox"]
        train: ["bbox"]
        motorcycle: ["bbox"]
        bicycle: ["bbox"]
        "traffic light": ["bbox"]
        "traffic sign": ["bbox"]
        "area/direct": ["polygon"]
        "area/alternative": ["polygon"]
        "lane/crosswalk": ["polyline"]
        "lane/double white": ["polyline"]
        "lane/double yellow": ["polyline"]
        "lane/double other": ["polyline"]
        "lane/road curb": ["polyline"]
        "lane/single white": ["polyline"]
        "lane/single yellow": ["polyline"]
        "lane/single other": ["polyline"]
      required_attributes:
        frame_required: {}
        by_shape:
          bbox:
            occluded: "bool"
        by_class: {}

  rules:
    bbox_bounds:
      enabled: true
      tolerance_px: 1.0
      boundary_touch_px: 2.0

    bbox_tiny:
      enabled: true
      min_width_px: 8.0
      min_height_px: 8.0
      min_area_px2: 64.0
      hard_noise_px: 2.0
      per_class_overrides:
        "traffic light":
          min_width_px: 4.0
          min_height_px: 6.0
          min_area_px2: 24.0
        "traffic sign":
          min_width_px: 5.0
          min_height_px: 5.0
          min_area_px2: 25.0

    bbox_duplicate:
      enabled: true
      iou_error_threshold: 0.90
      iou_warning_threshold: 0.75
      max_center_dist_ratio: 0.10
      min_area_ratio: 0.80
      ignore_if_distinct_track_id: true
      downgrade_if_occluded: true

    polygon_validity:
      enabled: true
      bezier_samples_per_segment: 8
      bounds_tolerance_px: 1.0
      min_polygon_area_px2: 16.0
      flag_repeated_consecutive_vertices: true
      compute_repair_preview: true

    polyline_validity:
      enabled: true
      min_length_px: 5.0
      max_segment_jump_ratio: 0.60
```

## Quy trình xác nhận khi upload

1. Đọc metadata và nhận diện `profile` / `format`.
2. Trích `qc_config` rồi kiểm tra kiểu dữ liệu, đơn vị, profile và các khóa bắt buộc.
3. Hiển thị giá trị đề xuất cùng nguồn trích dẫn; đánh dấu mọi trường thiếu hoặc mâu thuẫn.
4. Chỉ áp dụng cấu hình cho lượt QC sau khi người dùng xác nhận. Lưu `guideline.id`, `version` và hash cấu hình trong kết quả để truy vết.
