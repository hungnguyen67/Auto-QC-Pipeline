# ĐẶC TẢ YÊU CẦU DỰ ÁN (PROJECT REQUIREMENTS SPECIFICATION)
## Hệ thống QC Tự động cho Bounding Box & Segmentation 2D (CVAT & BDD100K)

| Thông tin | Chi tiết |
| :--- | :--- |
| **Mã đề tài** | `N2-04A` |
| **Lĩnh vực** | Kiểm soát chất lượng dữ liệu thị giác máy tính (AutoQC / Data QA) |
| **Nguồn dữ liệu & Công cụ** | **BDD100K** (`det_20`, `10K ins_seg`, Scalabel JSON/Bitmasks) & **CVAT Cohort 5A** (`CVAT for Images 1.1 XML`, `COCO 1.0 JSON`, `Datumaro 1.0 JSON`) |
| **Thời lượng phát triển** | **03 Tuần** (Hoàn thành MVP chạy End-to-End theo hướng Rule-Based) |
| **Quy mô nhóm** | 4 vai trò kỹ thuật (Data & Parser, BBox QC, Segmentation QC, UI & Integration) + Testing chung *(tương thích đội 5 thành viên của Cohort 5A)* |
| **Tài liệu gốc trong dự án** | 1. [Ke_hoach_3_tuan_N2-04A_QC_BBox_Segmentation.docx](file:///h:/Projects/BuildPhase/Ke_hoach_3_tuan_N2-04A_QC_BBox_Segmentation.docx)<br>2. [BBox_Polygon_Polyline_Annotation_Guideline_V1.docx](file:///h:/Projects/BuildPhase/BBox_Polygon_Polyline_Annotation_Guideline_V1.docx)<br>3. [Semantic_Segmentation_Annotation_Guideline_V1.docx](file:///h:/Projects/BuildPhase/Semantic_Segmentation_Annotation_Guideline_V1.docx)<br>4. [huong-dan-annotate-cvat-v2.pdf](file:///h:/Projects/BuildPhase/huong-dan-annotate-cvat-v2.pdf) |
| **Notebook nghiên cứu (NotebookLM)** | [N2-04A: CVAT & BDD100K 2D BBox & Segmentation AutoQC](https://notebook.google.com/notebook/f9965d39-14dd-4328-ab26-7e9fc7f28fcd) |

---

## 1. Tổng quan, Mục tiêu & Phạm vi dự án

### 1.1 Bối cảnh & Bài toán
Trong quy trình gán nhãn ảnh đường phố giao thông `1280 × 720` trên **CVAT** (Organization `cohort-5a`, gồm 2 nhóm task song song: `bbox + polygon + polyline` và `semantic segmentation`) và trên tập **BDD100K**, việc kiểm tra chất lượng (QC) hoàn toàn bằng mắt thường tốn nhiều thời gian, dễ bỏ sót lỗi hình học/schema và gây phát sinh nhiều vòng trả job (`rejected`).

### 1.2 Mục tiêu MVP trong 03 tuần
Xây dựng một hệ thống **AutoQC dạng Rule-Based** hoạt động theo nguyên tắc **"máy kiểm quy tắc, người kiểm ý nghĩa"** (không huấn luyện model AI mới trong phạm vi MVP) với đầy đủ 5 năng lực cốt lõi:
1. **Nạp & Chuẩn hóa dữ liệu an toàn (Read-only)**: Đọc ảnh `.jpg` (`1280 × 720`) cùng file annotation xuất từ **CVAT** (`XML 1.1` / `COCO 1.0`) và **BDD100K** (`JSON` / `bitmask PNG`), tuyệt đối không chỉnh sửa dữ liệu gốc.
2. **Kiểm tra tự động toàn diện bằng Rule-Based**: Bao phủ đầy đủ **6 nhóm quy tắc cốt lõi của đề N2-04A** cộng với các quy tắc ràng buộc trực tiếp từ **2 bộ Guideline CVAT V1** (Taxonomy 20 class & 19 class, đúng loại shape, Polyline vạch kẻ đường, kiểm tra chéo `truncated` chạm biên, chống chồng lấn class & hở pixel trong Semantic Segmentation).
3. **Truy vết lỗi chính xác & Xuất báo cáo chuẩn**: Mỗi phát hiện lỗi gắn đầy đủ `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `message`, `location` và gợi ý nhóm `cvat_issue_type`; xuất ra **CSV** và **JSON**.
4. **Giao diện Web Demo trực quan (Streamlit)**: Cho phép nạp dữ liệu, điều chỉnh ngưỡng cấu hình trực tiếp, xem tổng quan thống kê, lọc danh sách lỗi, click chọn lỗi để hiển thị ảnh kèm overlay BBox/Polygon/Polyline/Mask và vị trí cảnh báo, tải báo cáo CSV/JSON.
5. **Kiểm thử & Đánh giá Pilot định lượng**: Xây dựng bộ kiểm thử tự động (`Pytest`) gồm nhãn hợp lệ và lỗi giả lập (`MANIFEST.csv`); chạy thử nghiệm Pilot đối chiếu kiểm tra thủ công để đo **Recall**, **Precision**, **F1**, **Thời gian QC** và **Số vòng trả lại/job**.

### 1.3 Ranh giới Phạm vi (In-Scope vs. Out-of-Scope)

| Trong phạm vi (MVP — Bắt buộc) | Ngoài phạm vi (Không làm trong 3 tuần) |
| :--- | :--- |
| QC Engine chạy theo tập quy tắc (Rule-Based), dễ giải thích, tái lập 100% | Huấn luyện hoặc tinh chỉnh model AI/Deep Learning mới |
| Hỗ trợ 3 Profile dữ liệu: `cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k` | Nền tảng quản trị QC doanh nghiệp đa người dùng, phân quyền RBAC, CSDL riêng |
| 6 nhóm rule cốt lõi N2-04A + các rule hình học/taxonomy trích xuất từ 2 Guideline CVAT | QC 3D Cuboid, Point Cloud LiDAR hoặc Tracking video đa khung hình đầy đủ |
| Toàn bộ ngưỡng và schema thuộc tính cấu hình ngoài qua `configs/qc_config.yaml` | Tự động upload đè annotation vào CVAT *(vi phạm Quy tắc #6 của Cohort 5A)* |
| Báo cáo lỗi chuẩn hóa `errors.csv` & `errors.json` kèm `Frame ID` và `Annotation ID` | Xử lý toàn bộ 100.000 ảnh BDD100K trong bản chạy Pilot 3 tuần |
| Giao diện demo Streamlit + bộ test Pytest lỗi giả lập + Báo cáo Pilot | Triển khai Cloud / Kubernetes quy mô lớn |

### 1.4 Thứ tự ưu tiên triển khai bắt buộc
Nếu thời gian bị giới hạn trong quá trình phát triển 3 tuần, nhóm **bắt buộc bảo vệ các hạng mục theo đúng thứ tự**:
1. **P0 — Đọc và chuẩn hóa dữ liệu** (Parser BDD100K + CVAT XML/COCO, chốt schema `Frame ID` / `Annotation ID` ngay Tuần 1)
2. **P0 — Hoàn thiện các quy tắc BBox & Thuộc tính/Taxonomy**
3. **P0 — Triển khai Polygon / Polyline / Mask QC** trên dữ liệu phù hợp
4. **P0 — Xuất báo cáo lỗi CSV/JSON có đầy đủ ID truy vết**
5. **P1 — Xây dựng giao diện demo Streamlit & Chạy đánh giá Pilot**

---

## 2. Phân tích & Đồng bộ Tài liệu dự án (BDD100K vs. CVAT Cohort 5A)

Qua đối chiếu 4 tài liệu gốc trong thư mục dự án, hệ thống phải xử lý **những khác biệt thực tế rất quan trọng** giữa BDD100K gốc và 2 bộ Guideline CVAT của Cohort 5A:

### 2.1 Bảng đối chiếu & đồng bộ 3 Profile dữ liệu

| Tiêu chí | Profile A: `cvat_bbox_polygon_polyline` *(Guideline BBox/Poly V1)* | Profile B: `cvat_semantic_seg` *(Guideline Semantic Seg V1)* | Profile C: `bdd100k` *(BDD100K `det_20` + `10K ins_seg`)* |
| :--- | :--- | :--- | :--- |
| **Thư mục & Quy chuẩn ảnh** | `images/`, `.jpg`, `1280 × 720` px *(VD: `G01_B001.jpg`)* | `segmentation/images/`, `.jpg`, `1280 × 720` px | `images/`, `.jpg`, `1280 × 720` px |
| **Danh sách Class chuẩn** | **20 class chia 3 nhóm:**<br>• **BBox (10)**: `pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`<br>• **Polygon (2)**: `area/direct`, `area/alternative`<br>• **Polyline (8)**: `lane/crosswalk`, `lane/double white`, `lane/double yellow`, `lane/double other`, `lane/road curb`, `lane/single white`, `lane/single yellow`, `lane/single other` | **19 class cố định** *(kèm Color Map HEX/RGB)*:<br>`road`, `sidewalk`, `building`, `wall`, `fence`, `pole`, `traffic_light`, `traffic_sign`, `vegetation`, `terrain`, `sky`, `person`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle` | • `det_20` **(10 class BBox)**: `person`, `rider`, `car`, `truck`, `bus`, `train`, `motor`, `bike`, `traffic light`, `traffic sign`<br>• `drivable area` (`poly2d` + `areaType`)<br>• `lane` (`poly2d` + `laneTypes`)<br>• `10K ins_seg`: **40 class** (một tập con có `instance_id`) |
| **Loại Shape bắt buộc** | BBox → `rectangle`<br>Drivable area → `polygon` (kín)<br>Lane marking → `polyline` (hở) | `polygon` hoặc `mask` (Brush/RLE) — bài toán **Semantic** (không phân biệt instance ID, không có BBox đi kèm) | `box2d` (BBox), `poly2d` (`vertices`, `types`: `'L'`/`'C'`, `closed`), `ins_seg` RGBA PNG bitmask |
| **Thuộc tính bắt buộc** | `occluded` (`bool`), `truncated` (`bool`) cho BBox | Không bắt buộc attribute riêng; kiểm tra đúng 19 class & color map | Frame: `weather`, `scene`, `timeofday`<br>Label: `occluded`, `truncated`, `trafficLightColor` (với `traffic light`), `areaType`, `laneDirection`/`laneStyle`/`laneTypes` |
| **Bẫy đồng bộ tên Class** | Dùng **`pedestrian`**, **`motorcycle`**, **`bicycle`**, **`traffic light`** (dấu cách) | Dùng **`person`**, **`motorcycle`**, **`bicycle`**, **`traffic_light`** (gạch dưới `_`) | Dùng **`person`**, **`motor`**, **`bike`**, **`traffic light`** (dấu cách) |

> [!IMPORTANT]
> **Quy tắc bắt buộc về ánh xạ tên Class (`class_alias_map`)**:
> 1. Khi kiểm tra **Taxonomy (`INVALID_CLASS_NAME`)**, QC Engine **PHẢI** đối chiếu nguyên văn với danh sách class chuẩn của Profile đang chọn (không tự đổi tên vì Guideline cấm đổi tên class).
> 2. Chỉ khi thực hiện **đối chiếu chéo Mask ↔ BBox** giữa dữ liệu Task 1 và Task 2 (hoặc giữa BDD100K và CVAT), Normalizer mới sử dụng bảng ánh xạ chuẩn hóa: `pedestrian ↔ person`, `motor ↔ motorcycle`, `bike ↔ bicycle`, `traffic light ↔ traffic_light`, `traffic sign ↔ traffic_sign`.

### 2.2 Bảng màu chuẩn 19 Class cho Semantic Segmentation (`Profile B`)
Dùng để kiểm tra cấu hình label/mask CVAT và hiển thị nhất quán trên Streamlit:

| Class | HEX | RGB | Class | HEX | RGB |
| :--- | :---: | :---: | :--- | :---: | :---: |
| `road` | `#804080` | `128, 64, 128` | `sky` | `#4682B4` | `70, 130, 180` |
| `sidewalk` | `#F423E8` | `244, 35, 232` | `person` | `#DC143C` | `220, 20, 60` |
| `building` | `#464646` | `70, 70, 70` | `rider` | `#FF0000` | `255, 0, 0` |
| `wall` | `#66669C` | `102, 102, 156` | `car` | `#00008E` | `0, 0, 142` |
| `fence` | `#BE9999` | `190, 153, 153` | `truck` | `#000046` | `0, 0, 70` |
| `pole` | `#999999` | `153, 153, 153` | `bus` | `#003C64` | `0, 60, 100` |
| `traffic_light` | `#FAAA1E` | `250, 170, 30` | `train` | `#005064` | `0, 80, 100` |
| `traffic_sign` | `#DCDC00` | `220, 220, 0` | `motorcycle` | `#0000E6` | `0, 0, 230` |
| `vegetation` | `#6B8E23` | `107, 142, 35` | `bicycle` | `#770B20` | `119, 11, 32` |
| `terrain` | `#98FB98` | `152, 251, 152` | | | |

### 2.3 Định dạng kỹ thuật cần Parser hỗ trợ

| Định dạng | Cách lưu Frame ID & Kích thước | Cách lưu BBox / Polygon / Polyline / Mask | Lưu ý kỹ thuật sống còn (Từ nghiên cứu) |
| :--- | :--- | :--- | :--- |
| **CVAT for Images 1.1 (`.xml`)** | `<image id="..." name="..." width="..." height="...">` | `<box xtl ytl xbr ybr>`, `<polygon points="x0,y0;...">`, `<polyline points="...">`, `<mask rle="..." left top width height>`, `<attribute name="...">` | 1. Các shape ở chế độ ảnh **không có thuộc tính `id` sẵn** → Parser phải tạo `annotation_id` tất định dạng `f"{frame_id}::shape_{idx}"`.<br>2. `<mask>` RLE nằm trong **hệ tọa độ crop cục bộ `(left, top, width, height)`** → PHẢI cộng dịch `(+left, +top)` về hệ tọa độ ảnh gốc trước khi chạy QC! |
| **COCO 1.0 (`.json`)** *(xuất từ CVAT)* | `images[]`: `id`, `file_name`, `width`, `height` | `bbox: [x, y, w, h]`; `segmentation`: polygon `[[x0,y0,...]]` (`iscrowd=0`) hoặc RLE `{counts, size}` (`iscrowd=1`); `attributes: {}` | Chuyển `[x, y, w, h]` → `[x, y, x+w, y+h]`; kiểm tra `w <= 0` hoặc `h <= 0` trước khi chuyển. |
| **BDD100K (`.json` + `.png`)** | `name` (filename), mặc định `1280 × 720` | `box2d: {x1,y1,x2,y2}`; `poly2d: [{vertices, types, closed}]`; `ins_seg` bitmask 4 kênh RGBA (`R`: category, `G`: attr, `B+A`: instance_id) | 1. Tập **100K `det_20`** không chứa instance mask; mask chỉ có ở tập **10K `ins_seg`**.<br>2. `poly2d.types` chứa ký tự `'C'` (đường cong Bezier bậc 3) → PHẢI rời rạc hóa (tessellate) đường cong Bezier trước khi đưa vào Shapely.<br>3. Kiểm tra thực nghiệm thứ tự byte `B` & `A` trên file bitmask mẫu ngay Tuần 1. |

### 2.4 Tích hợp với Quy trình vận hành CVAT Cohort 5A (`huong-dan-annotate-cvat-v2.pdf`)
- **Cấu trúc vận hành thực tế**: Organization = `cohort-5a`; đội 5 thành viên (xoay vòng **Lead**, tất cả đều làm **Annotator**, **Reviewer** phải là người khác Lead và khác Annotator của job đó).
- **Vòng đời Job**: `annotation (in progress → completed)` → `validation` (Reviewer kiểm tra chéo, dùng **Open an issue** ngay trên frame/object nếu sai → Lead trả về `annotation / rejected` để sửa) → `acceptance (completed)` → BTC chốt & export.
- **Tuân thủ Quy tắc bắt buộc #6**: **Không bao giờ** upload file annotation có sẵn vào job trên CVAT. Công cụ AutoQC đóng vai trò **công cụ kiểm tra ngoại tuyến (Export → AutoQC → Đối chiếu & Tạo CVAT Issue thủ công)** giúp:
  - **Annotator** tự kiểm trước khi bấm *Finish the job* (thay thế phần kiểm tra thủ công lặp lại ở checklist "check 02 lần").
  - **Reviewer** nhận danh sách lỗi kèm `Frame ID`, `Annotation ID`, tọa độ và phân loại sẵn vào **5 nhóm Issue chuẩn của Cohort 5A**: `UNCERTAIN_CLASS`, `UNCERTAIN_BOUNDARY`, `UNCERTAIN_SCOPE`, `ATTRIBUTE_CHECK`, `LOW_VISIBILITY`.

---

## 3. Kiến trúc hệ thống & Luồng dữ liệu

```mermaid
flowchart LR
    A["Dữ liệu đầu vào (Read-Only)<br/>Ảnh 1280x720 (.jpg)<br/>+ CVAT XML / COCO / BDD100K JSON"] --> B["Format Parser Adapter<br/>(cvat_xml | coco | bdd100k)"]
    B --> C["Canonical Normalizer<br/>Chuẩn hóa tọa độ, WxH, ID,<br/>Bezier, Offset Mask, Attrs"]
    C --> D["QC Engine Orchestrator<br/>(configs/qc_config.yaml + Profile)"]
    D --> D1["Nhóm Rule Taxonomy<br/>& Shape/Image Spec"]
    D --> D2["Nhóm Rule BBox<br/>& Thuộc tính (Vai trò 2)"]
    D --> D3["Nhóm Rule Polygon,<br/>Polyline & Mask (Vai trò 3)"]
    D1 --> E["Bộ tổng hợp lỗi<br/>& Đánh giá Gate"]
    D2 --> E
    D3 --> E
    E --> F1["Xuất báo cáo<br/>errors.csv & errors.json"]
    E --> F2["Giao diện Streamlit<br/>KPI, Bộ lọc, Overlay ảnh"]
    F1 -.-> G["Quy trình Review trên CVAT<br/>(Mở đúng Frame ID → Open an Issue)"]
```

### Luồng xử lý 6 bước chuẩn hóa
1. **Input (Bất biến)**: Chỉ đọc, hỗ trợ đường dẫn Windows/Linux và đuôi ảnh không phân biệt hoa/thường (`.jpg`/`.JPG`).
2. **Parser**: Tự động nhận diện hoặc nhận tham số `--format {cvat_xml, coco, bdd100k}` và `--profile {cvat_bbox_polygon_polyline, cvat_semantic_seg, bdd100k}`. Đọc kích thước ảnh thực tế từ header file ảnh để đối chiếu với metadata.
3. **Normalize**: Đưa toàn bộ BBox về `[x_min, y_min, x_max, y_max]`; giữ nguyên `raw_class_name` để kiểm tra Taxonomy và tạo `canonical_class_name` (qua alias map) khi đối chiếu chéo; chuẩn hóa tên thuộc tính về chữ thường & kiểu `bool`; rời rạc hóa đường cong Bezier `'C'`; cộng dịch `(+left, +top)` cho CVAT `<mask>`; ghép cặp `(bbox, polygon/mask)` cùng `annotation_id`/`group_id`.
4. **QC Engine**: Chạy độc lập từng nhóm quy tắc — một annotation lỗi cú pháp hoặc `NaN` không bao giờ làm crash cả lô; kết quả được sắp xếp tất định theo `(frame_id, annotation_id, error_type)`.
5. **Error Report & Gate**: Xuất `errors.csv` (bảng phẳng qua Pandas) và `errors.json` (kèm block `summary`, `config_sha256` và quyết định cổng `RELEASE` / `HOLD` / `REWORK`).
6. **Web UI / Export (Streamlit)**: Gọi trực tiếp QC Engine, hiển thị số liệu tổng quan, biểu đồ lỗi, bảng lọc tương tác, ảnh overlay OpenCV phóng to vùng lỗi và nút tải CSV/JSON.

---

## 4. Mô hình dữ liệu chuẩn hóa & Hợp đồng cấu hình

### 4.1 Cấu trúc dữ liệu nội bộ (`src/qc_engine/models.py`)

```python
from dataclasses import dataclass, field
from typing import Any, Literal, Optional
import numpy as np

Severity = Literal["ERROR", "WARNING"]
ShapeType = Literal["bbox", "polygon", "polyline", "mask"]

@dataclass(frozen=True)
class BBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def width(self) -> float:
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        return self.y_max - self.y_min

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

@dataclass
class PolygonGeometry:
    exterior: list[tuple[float, float]]           # Các đỉnh [(x, y), ...] sau khi rời rạc hóa Bezier
    holes: list[list[tuple[float, float]]] = field(default_factory=list)
    closed: bool = True                           # True = Polygon (Drivable/Seg), False = Polyline (Lane)
    has_bezier: bool = False

@dataclass
class MaskGeometry:
    mask: Optional[np.ndarray] = None             # Mảng nhị phân 2D (bool/uint8)
    origin_xy: tuple[int, int] = (0, 0)           # Dịch chuyển (left, top) cho CVAT cropped RLE
    full_size_wh: tuple[int, int] = (0, 0)        # Kích thước (W, H) ảnh gốc

@dataclass
class AnnotationRecord:
    frame_id: str
    annotation_id: str                            # ID gốc hoặc ID sinh tất định
    class_name: str                               # Tên class gốc đúng như file annotation
    shape_type: ShapeType                         # "bbox" | "polygon" | "polyline" | "mask"
    bbox: Optional[BBox] = None
    polygons: list[PolygonGeometry] = field(default_factory=list)
    mask: Optional[MaskGeometry] = None
    attributes: dict[str, Any] = field(default_factory=dict)
    track_id: Optional[str] = None
    group_id: Optional[str] = None
    z_order: Optional[int] = None
    color_hex: Optional[str] = None               # Dùng kiểm tra Color Map (Semantic Seg)
    source_format: str = "cvat_xml"

@dataclass
class FrameRecord:
    frame_id: str
    image_path: Optional[str]
    width: int
    height: int
    frame_attributes: dict[str, Any] = field(default_factory=dict)
    annotations: list[AnnotationRecord] = field(default_factory=list)

@dataclass
class ErrorRecord:
    frame_id: str
    annotation_id: str                            # ID đối tượng lỗi (hoặc "FRAME" nếu lỗi cấp khung hình)
    class_name: str
    error_type: str                               # Mã lỗi chuẩn (xem Mục 5)
    severity: Severity                            # "ERROR" | "WARNING"
    message: str                                  # Mô tả chi tiết kèm giá trị đo được
    location: dict[str, Any]                      # {"bbox": [...], "mask_bbox": [...], "point": [x,y]}
    related_annotation_id: Optional[str] = None   # ID đối tượng thứ 2 (lỗi trùng lặp / chồng lấn)
    cvat_issue_type: Optional[str] = None         # Ánh xạ nhóm Issue Cohort 5A (VD: ATTRIBUTE_CHECK)
    metrics: dict[str, Any] = field(default_factory=dict)
```

### 4.2 Cấu hình ngưỡng & Profile (`configs/qc_config.yaml`)
**Cấm tuyệt đối** ghi cứng (hardcode) ngưỡng số hoặc danh sách class trong mã nguồn rule:

```yaml
dataset:
  profile: "cvat_bbox_polygon_polyline"  # cvat_bbox_polygon_polyline | cvat_semantic_seg | bdd100k
  format: "cvat_xml"                     # cvat_xml | coco | bdd100k
  expected_image_size: [1280, 720]
  allowed_image_extensions: [".jpg", ".jpeg", ".png"]
  verify_image_dimensions: true

gate:
  warn_ratio_hold: 0.10                  # >= 10% frame có WARNING chưa duyệt -> HOLD (mã thoát 10)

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
          truncated: "bool"
      by_class: {}

  cvat_semantic_seg:
    allowed_shapes_by_class:
      road: ["polygon", "mask"]
      sidewalk: ["polygon", "mask"]
      building: ["polygon", "mask"]
      wall: ["polygon", "mask"]
      fence: ["polygon", "mask"]
      pole: ["polygon", "mask"]
      traffic_light: ["polygon", "mask"]
      traffic_sign: ["polygon", "mask"]
      vegetation: ["polygon", "mask"]
      terrain: ["polygon", "mask"]
      sky: ["polygon", "mask"]
      person: ["polygon", "mask"]
      rider: ["polygon", "mask"]
      car: ["polygon", "mask"]
      truck: ["polygon", "mask"]
      bus: ["polygon", "mask"]
      train: ["polygon", "mask"]
      motorcycle: ["polygon", "mask"]
      bicycle: ["polygon", "mask"]
    color_map_hex:
      road: "#804080"
      sidewalk: "#F423E8"
      building: "#464646"
      wall: "#66669C"
      fence: "#BE9999"
      pole: "#999999"
      traffic_light: "#FAAA1E"
      traffic_sign: "#DCDC00"
      vegetation: "#6B8E23"
      terrain: "#98FB98"
      sky: "#4682B4"
      person: "#DC143C"
      rider: "#FF0000"
      car: "#00008E"
      truck: "#000046"
      bus: "#003C64"
      train: "#005064"
      motorcycle: "#0000E6"
      bicycle: "#770B20"
    required_attributes:
      frame_required: {}
      by_shape: {}
      by_class: {}

  bdd100k:
    allowed_shapes_by_class:
      person: ["bbox", "polygon", "mask"]
      rider: ["bbox", "polygon", "mask"]
      car: ["bbox", "polygon", "mask"]
      truck: ["bbox", "polygon", "mask"]
      bus: ["bbox", "polygon", "mask"]
      train: ["bbox", "polygon", "mask"]
      motor: ["bbox", "polygon", "mask"]
      bike: ["bbox", "polygon", "mask"]
      "traffic light": ["bbox"]
      "traffic sign": ["bbox"]
      "drivable area": ["polygon"]
      lane: ["polyline"]
    required_attributes:
      frame_required:
        weather: ["rainy", "snowy", "clear", "overcast", "partly cloudy", "foggy", "undefined"]
        scene: ["tunnel", "residential", "parking lot", "city street", "gas stations", "highway", "undefined"]
        timeofday: ["daytime", "night", "dawn/dusk", "undefined"]
      by_shape:
        bbox:
          occluded: "bool"
          truncated: "bool"
      by_class:
        "traffic light":
          trafficLightColor: ["red", "green", "yellow", "none"]
        "drivable area":
          areaType: ["direct", "alternative"]

rules:
  bbox_bounds:
    enabled: true
    tolerance_px: 1.0               # Vượt <= 1 px -> WARNING; > 1 px -> ERROR
    boundary_touch_px: 2.0          # BBox cách biên <= 2 px mà truncated=False -> WARNING

  bbox_tiny:
    enabled: true
    min_width_px: 8.0
    min_height_px: 8.0
    min_area_px2: 64.0
    hard_noise_px: 2.0              # <= 2 px -> ERROR (nhiễu click chuột nhầm)
    per_class_overrides:
      "traffic light": { min_width_px: 4.0, min_height_px: 6.0, min_area_px2: 24.0 }
      "traffic sign":  { min_width_px: 5.0, min_height_px: 5.0, min_area_px2: 25.0 }

  bbox_duplicate:
    enabled: true
    iou_error_threshold: 0.90
    iou_warning_threshold: 0.75
    max_center_dist_ratio: 0.10     # Độ lệch tâm / đường chéo lớn nhất <= 0.10
    min_area_ratio: 0.80            # min(area) / max(area) >= 0.80
    ignore_if_distinct_track_id: true
    downgrade_if_occluded: true     # Nếu có occluded=True, hạ xuống WARNING thay vì ERROR

  polygon_validity:
    enabled: true
    bezier_samples_per_segment: 8
    bounds_tolerance_px: 1.0
    min_polygon_area_px2: 16.0      # Chỉ kiểm tra SAU bước make_valid!
    flag_repeated_consecutive_vertices: true
    compute_repair_preview: true    # shapely.make_valid(method="structure", keep_collapsed=False)

  polyline_validity:
    enabled: true
    min_length_px: 5.0
    max_segment_jump_ratio: 0.60    # Cảnh báo đoạn thẳng bất thường quá dài so với chiều rộng ảnh

  semantic_seg_rules:
    enabled: true
    overlap_area_error_px2: 25.0    # Hai class khác nhau chồng lấn > 25 px² -> ERROR
    unlabeled_ratio_warning: 0.05   # > 5% ảnh chưa gán nhãn -> WARNING
    check_color_map: true

  mask_bbox_alignment:
    enabled: true
    iou_error_threshold: 0.70
    iou_warning_threshold: 0.85
    max_edge_delta_px_error: 12.0   # Lệch cạnh > 12 px -> ERROR (bù nhược điểm IoU ở vật lớn)
    max_edge_delta_px_warn: 5.0
    small_object_area_px2: 1024.0   # Vật nhỏ <= 32x32 px: chỉ báo khi đồng thời lệch > 3 px
    small_object_min_delta_px: 3.0
```

---

## 5. Đặc tả chi tiết Yêu cầu Chức năng & Quy tắc QC (FR-01 đến FR-11)

### FR-00: Kiểm tra Quy chuẩn Ảnh, Taxonomy & Loại Shape (Từ 2 Guideline CVAT V1)
- **Mã lỗi**:
  - `IMAGE_SPEC_MISMATCH` (`WARNING` / `ERROR`): Ảnh hỏng không mở được (`ERROR`), sai kích thước so với `1280 × 720` hoặc lệch kích thước khai báo trong XML/JSON (`ERROR`), hoặc sai định dạng ảnh (`WARNING`).
  - `INVALID_CLASS_NAME` (`ERROR`, `cvat_issue_type="UNCERTAIN_SCOPE"`): Tên class không thuộc danh sách chuẩn của Profile đang chạy (VD: tự tạo class, sai chính tả, ghi `person` trong bài `cvat_bbox_polygon_polyline` vốn quy định `pedestrian`).
  - `INVALID_SHAPE_FOR_CLASS` (`ERROR`): Gán sai loại shape theo Taxonomy (VD: `car` vẽ bằng `polygon`, `area/direct` vẽ bằng `bbox`, `lane/single white` vẽ bằng `polygon` khép kín).
  - `COLOR_MAP_MISMATCH` (`WARNING`): Trong Profile Semantic Seg, màu label CVAT không khớp bảng màu 19 class chuẩn.

### FR-01: BBox ngoài ảnh & Tọa độ/Kích thước không hợp lệ *(Cốt lõi N2-04A)*
- **Mã lỗi**:
  - `BBOX_INVALID_COORDS` (`ERROR`): Tọa độ chứa `NaN`/`Inf`, không phải số, hoặc `x_min >= x_max` / `y_min >= y_max` (box bị đảo ngược hoặc chiều rộng/cao `<= 0`).
  - `BBOX_OUT_OF_BOUNDS` (`ERROR` hoặc `WARNING`): Box vượt ngoài khung `[0, W] × [0, H]`.
- **Thuật toán**:
  1. Kiểm tra hữu hạn (`math.isfinite`) và `x_min < x_max`, `y_min < y_max`.
  2. Tính độ tràn biên:
     $$\text{overshoot} = \max(0, -x_{\min}, -y_{\min}, x_{\max} - W, y_{\max} - H)$$
  3. Nếu `overshoot > tolerance_px` → `ERROR`; nếu `0 < overshoot <= tolerance_px` → `WARNING` (lệch dấu phẩy động dưới 1 pixel khi export từ CVAT).

### FR-02: BBox quá nhỏ *(Cốt lõi N2-04A)*
- **Mã lỗi**: `BBOX_TOO_SMALL` (`ERROR` nếu là nhiễu click chuột; `WARNING` nếu dưới ngưỡng cấu hình; `cvat_issue_type="LOW_VISIBILITY"`).
- **Thuật toán**:
  1. Bỏ qua nếu đã dính `BBOX_INVALID_COORDS`.
  2. Lấy bộ ngưỡng `(min_w, min_h, min_area)` từ `per_class_overrides` (nếu có, VD: `traffic light`, `traffic sign`) hoặc ngưỡng chung.
  3. Nếu `width <= hard_noise_px` hoặc `height <= hard_noise_px` (1–2 px) → `ERROR`.
  4. Ngược lại nếu `width < min_w` hoặc `height < min_h` hoặc `area < min_area` → `WARNING`.

### FR-03: BBox trùng lặp bất thường cùng Class — Chống cảnh báo sai trong giao thông đông *(Cốt lõi N2-04A + BBox Guideline)*
- **Mã lỗi**: `BBOX_DUPLICATE_SAME_CLASS` (`ERROR` / `WARNING`), `DUPLICATE_TRACK_ID_IN_FRAME` (`ERROR`).
- **Nguyên tắc bắt buộc**: BBox Guideline khẳng định *các BBox được phép chồng lấn khi đối tượng nằm gần hoặc che khuất nhau*, và kế hoạch N2-04A cấm kết luận trùng lặp chỉ dựa vào IoU cao.
- **Thuật toán**:
  1. Nhóm các BBox hợp lệ trong cùng frame theo `class_name`. Xét từng cặp `(A, B)`:
  2. **Kiểm tra `track_id`**: Nếu cả hai có `track_id` và `A.track_id == B.track_id` → `DUPLICATE_TRACK_ID_IN_FRAME` (`ERROR`). Nếu `track_id` khác nhau và bật `ignore_if_distinct_track_id` → bỏ qua.
  3. Tính **IoU** và **2 điều kiện hình học bổ sung**:
     $$\text{IoU}(A, B) = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}, \quad d_{\text{norm}} = \frac{\sqrt{(c_{x,A}-c_{x,B})^2 + (c_{y,A}-c_{y,B})^2}}{\max(\text{diag}_A, \text{diag}_B)}, \quad r_{\text{area}} = \frac{\min(\text{Area}_A, \text{Area}_B)}{\max(\text{Area}_A, \text{Area}_B)}$$
  4. **Quy tắc phân loại**:
     - Nếu `IoU >= iou_error_threshold` VÀ `d_norm <= max_center_dist_ratio` VÀ `r_area >= min_area_ratio`:
       - Nếu `downgrade_if_occluded=True` và một trong hai box có `occluded == True` (hoặc khác `z_order`) → hạ xuống `WARNING` (`UNCERTAIN_BOUNDARY`); ngược lại → `ERROR`.
     - Nếu `IoU >= iou_warning_threshold` VÀ thỏa điều kiện nới lỏng (`1.5 × d_norm`, `0.85 × r_area`) → `WARNING` để Reviewer xem mắt.
     - Ghi rõ `related_annotation_id = B.annotation_id` và lưu `{iou, center_dist_ratio, area_ratio}` vào `metrics`.

### FR-04: Thiếu hoặc sai Thuộc tính bắt buộc & Kiểm tra chéo `truncated` *(Cốt lõi N2-04A + BBox Guideline)*
- **Mã lỗi**:
  - `MISSING_REQUIRED_ATTRIBUTE` (`ERROR`, `cvat_issue_type="ATTRIBUTE_CHECK"`)
  - `INVALID_ATTRIBUTE_VALUE` (`ERROR`, `cvat_issue_type="ATTRIBUTE_CHECK"`)
  - `TRUNCATED_BOUNDARY_MISMATCH` (`WARNING`, `cvat_issue_type="ATTRIBUTE_CHECK"`)
- **Thuật toán**:
  1. Kiểm tra thuộc tính bắt buộc theo đúng Profile (`frame_required`, `by_shape`, `by_class`). Phân biệt rõ khóa bị thiếu / giá trị `None` / rỗng `""` (`ERROR`) với giá trị hợp lệ theo schema như `"undefined"` / `"none"` (không báo lỗi mặc định).
  2. **Kiểm tra chéo `truncated` từ BBox Guideline**: Với BBox hợp lệ có thuộc tính `truncated`, nếu bất kỳ cạnh nào áp sát biên ảnh (`x_min <= boundary_touch_px` hoặc `y_min <= boundary_touch_px` hoặc `x_max >= W - boundary_touch_px` hoặc `y_max >= H - boundary_touch_px`) mà `truncated == False` → phát cảnh báo `TRUNCATED_BOUNDARY_MISMATCH` (`WARNING`) để Reviewer xác minh xem vật có bị cắt bởi mép khung hình không.

### FR-05: Polygon tự giao cắt, không hợp lệ, vượt biên & Polyline vạch kẻ đường *(Cốt lõi N2-04A + Guideline V1)*
- **Mã lỗi**:
  - `POLYGON_INVALID_COORDS` (`ERROR`): Chứa đỉnh `NaN`/`Inf`.
  - `POLYGON_TOO_FEW_VERTICES` (`ERROR`): `< 3` đỉnh phân biệt đối với Polygon kín (`area/*` hoặc Semantic Seg).
  - `POLYGON_SELF_INTERSECTION` (`ERROR`, `cvat_issue_type="UNCERTAIN_BOUNDARY"`): Vi phạm chuẩn OGC Simple Features (`not geom.is_valid`, VD: hình nơ bowtie, tự cắt cạnh, lỗ nằm ngoài vỏ).
  - `POLYGON_ZERO_AREA` (`ERROR`): Diện tích **sau khi sửa thử** `<= 0` hoặc `< min_polygon_area_px2`.
  - `GEOMETRY_OUT_OF_BOUNDS` (`ERROR` / `WARNING`): Đỉnh polygon hoặc polyline vượt ngoài `[0, W] × [0, H]` quá `bounds_tolerance_px`.
  - `POLYGON_REPEATED_VERTICES` (`WARNING`): Có các đỉnh liên tiếp trùng hệt nhau.
  - `POLYLINE_INVALID` (`ERROR` / `WARNING`): Dành cho `lane/*` — polyline bị đóng kín (`closed=True`), `< 2` đỉnh phân biệt, tổng độ dài `< min_length_px`, hoặc có đoạn nối thẳng quá dài bất thường (dấu hiệu nối tắt qua vùng mất vạch).
- **Kỹ thuật Shapely 2.x bắt buộc tuân thủ (tránh bẫy hình học)**:
  1. **Lọc `NaN`/`Inf` và `< 3` đỉnh TRƯỚC khi gọi Shapely** (`make_valid` sẽ văng `GEOSException` nếu gặp `NaN`/`Inf`).
  2. **Xử lý đường cong Bezier BDD100K**: Nếu `poly2d.types` có `'C'`, phải rời rạc hóa đường cong Bezier thành các đoạn thẳng trước khi tạo `shapely.Polygon`.
  3. **Trích xuất tọa độ điểm tự cắt**: Gọi `shapely.validation.explain_validity(geom)` (VD: `"Self-intersection[412.5 288.0]"`), tách tọa độ `(x, y)` lưu vào `location["point"]` để Streamlit vẽ dấu chữ thập đỏ chính xác tại điểm tự cắt!
  4. **Tránh bẫy hình nơ (Bowtie) & cấm dùng `buffer(0)`**: Hình nơ đối xứng có 2 cánh ngược chiều nên `geom.area == 0` trên hình lỗi — **KHÔNG ĐƯỢC** kiểm tra `area == 0` trước khi sửa thử; **KHÔNG DÙNG** `geom.buffer(0)` (vì nó âm thầm xóa mất 1 cánh hình nơ hoặc xóa lỗ). Dùng `shapely.make_valid(geom, method="structure", keep_collapsed=False)` (Shapely ≥ 2.1) chỉ để đo diện tích thật & xem trước sửa lỗi, tuyệt đối không ghi đè dữ liệu gốc.

### FR-06: Mask / Polygon lệch đáng kể so với BBox tương ứng *(Cốt lõi N2-04A)*
- **Mã lỗi**:
  - `MASK_EMPTY` (`ERROR`): Mask đi kèm BBox có 0 pixel foreground (hoặc polygon rỗng).
  - `MASK_BBOX_MISALIGNED` (`ERROR` / `WARNING`, `cvat_issue_type="UNCERTAIN_BOUNDARY"`): BBox bao quanh mask/polygon lệch đáng kể so với BBox annotation cùng `annotation_id`.
- **Thuật toán**:
  1. **Đồng bộ hệ tọa độ & Hợp nhất đa mảnh**: Đảm bảo Mask và BBox cùng hệ tọa độ ảnh gốc `(0..W, 0..H)` (đã cộng `(+left, +top)` nếu là CVAT `<mask>`). Nếu đối tượng bị vật cản chia cắt thành nhiều mảnh polygon/mask cùng `annotation_id`/`group_id`, phải lấy **hợp nhất (`unary_union`) tất cả các mảnh** để tính `bbox_mask` tổng của đối tượng!
  2. **Tính `bbox_mask`**:
     - Từ binary mask `M`: `ys, xs = np.where(M > 0)` → nếu rỗng báo `MASK_EMPTY`; ngược lại `bbox_mask = BBox(xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)`.
     - Từ polygon: `(minx, miny, maxx, maxy) = shapely.unary_union(polys).bounds`.
  3. **Tiêu chí kép (IoU + Độ lệch cạnh pixel `Δ_max`)** để khắc phục thiên lệch kích thước của IoU:
     $$\Delta_{\max} = \max(|x_{\min}^m - x_{\min}^b|,\; |y_{\min}^m - y_{\min}^b|,\; |x_{\max}^m - x_{\max}^b|,\; |y_{\max}^m - y_{\max}^b|)$$
     - **Vật nhỏ (`area <= 1024 px²`)**: Chỉ báo lỗi khi vừa không đạt `IoU` **VÀ** `Δ_max > small_object_min_delta_px` (tránh nhiễu raster 1–2 px gây báo động giả).
     - **Vật vừa/lớn**: `IoU < iou_error_threshold` HOẶC `Δ_max > max_edge_delta_px_error` → `ERROR`; nằm giữa ngưỡng `error` và `warning` → `WARNING`.
  4. Lưu cả `bbox` (nhãn) và `mask_bbox` (suy từ mask) vào `location` để Streamlit vẽ chồng 2 khung khác màu cho Reviewer đối chiếu trực quan.
  5. *(Phạm vi áp dụng)*: Tự động chạy trên tập có cặp BBox + Mask/Polygon (`bdd100k` 10K `ins_seg`, CVAT export kết hợp) hoặc chế độ đối chiếu chéo Task 1 ↔ Task 2; tự động bỏ qua an toàn nếu chạy đơn lẻ trên file `cvat_semantic_seg` không có BBox.

### FR-07: Quy tắc chuyên biệt Semantic Segmentation *(Từ Guideline Semantic Seg V1)*
Kích hoạt khi chạy Profile `cvat_semantic_seg`:
- `SEMSEG_CLASS_OVERLAP` (`ERROR`): Phát hiện 2 vùng thuộc **2 class khác nhau** chồng lấn nhau có diện tích `> overlap_area_error_px2` (vi phạm quy tắc **KHÔNG CHỒNG LẤN**).
- `INSTANCE_OVERLAP_OR_DUPLICATE` (`WARNING` / `ERROR`): Phát hiện 2 polygon cùng class trong cùng frame chồng lấn hoặc trùng lặp bất thường (đáp ứng tiêu chí **Instance Overlap** của Reviewer).
- `SEMSEG_UNLABELED_GAPS` (`WARNING`): Tính tỷ lệ diện tích pixel chưa được gán class trên khung hình `1280 × 720`; cảnh báo nếu vượt `unlabeled_ratio_warning` hoặc xuất hiện lỗ hổng nhỏ kẹt giữa các vùng đã gán nhãn rõ (quy tắc **KHÔNG ĐỂ SÓT PIXEL**).

### FR-08: Chuẩn hóa Báo cáo lỗi & Xuất CSV / JSON *(Cốt lõi N2-04A)*
- **File `errors.csv`** (UTF-8-SIG mở đẹp trên Excel):
  `frame_id, annotation_id, related_annotation_id, class_name, error_type, severity, cvat_issue_type, message, loc_x_min, loc_y_min, loc_x_max, loc_y_max, loc_point_x, loc_point_y, metrics_json`
- **File `errors.json`**:
  ```json
  {
    "schema_version": "1.0.0",
    "generated_at_utc": "2026-12-10T10:00:00Z",
    "profile": "cvat_bbox_polygon_polyline",
    "dataset_format": "cvat_xml",
    "config_sha256": "a1b2c3d4...",
    "summary": {
      "total_frames": 100,
      "total_annotations": 1840,
      "frames_with_errors": 19,
      "total_findings": 31,
      "error_count": 14,
      "warning_count": 17,
      "by_error_type": {
        "BBOX_OUT_OF_BOUNDS": 4,
        "BBOX_TOO_SMALL": 7,
        "BBOX_DUPLICATE_SAME_CLASS": 3,
        "MISSING_REQUIRED_ATTRIBUTE": 5,
        "POLYGON_SELF_INTERSECTION": 4,
        "MASK_BBOX_MISALIGNED": 8
      },
      "execution_time_sec": 1.42,
      "gate_decision": "REWORK"
    },
    "errors": [
      {
        "frame_id": "G01_B001.jpg",
        "annotation_id": "G01_B001.jpg::shape_12",
        "related_annotation_id": null,
        "class_name": "car",
        "error_type": "MASK_BBOX_MISALIGNED",
        "severity": "ERROR",
        "cvat_issue_type": "UNCERTAIN_BOUNDARY",
        "message": "BBox bao quanh mask lệch BBox annotation (IoU=0.58 < 0.70, max_delta=19.4px)",
        "location": {
          "bbox": [410.0, 320.0, 560.0, 440.0],
          "mask_bbox": [429.4, 322.0, 560.0, 438.0],
          "point": null
        },
        "metrics": { "iou": 0.581, "max_edge_delta_px": 19.4 }
      }
    ]
  }
  ```

### FR-09: Chạy dòng lệnh một bước (CLI) & Mã thoát cổng QC
- Lệnh chuẩn:
  `python -m qc_engine.cli --input <duong_dan_nhan> --images <thu_muc_anh> --format <cvat_xml|coco|bdd100k> --profile <cvat_bbox_polygon_polyline|cvat_semantic_seg|bdd100k> --config configs/qc_config.yaml --out reports/`
- **Mã thoát (Exit Code)** phục vụ tự động hóa & kiểm tra nhanh:
  - `0` (`RELEASE`): `0` lỗi `ERROR` và tỷ lệ frame có `WARNING` `< warn_ratio_hold`
  - `10` (`HOLD`): `0` lỗi `ERROR` nhưng tỷ lệ frame có `WARNING` `>= warn_ratio_hold`
  - `20` (`REWORK`): Còn `>= 1` lỗi `ERROR`
  - `1` (`RUNTIME_ERROR`): Sai tham số hoặc không đọc được file đầu vào

### FR-10: Giao diện Demo Web (Streamlit)
1. **Thanh bên (Sidebar)**: Chọn `Profile`, chọn định dạng (`CVAT XML 1.1`, `COCO 1.0`, `BDD100K JSON`), upload file annotation hoặc trỏ thư mục cục bộ + thư mục ảnh; thanh trượt chỉnh trực tiếp các ngưỡng QC lấy mặc định từ `qc_config.yaml` + nút **Chạy QC**.
2. **Bảng tổng quan (Dashboard KPI)**: Hiển thị `Tổng số Frame`, `Tổng số Annotation`, `Tổng lỗi phát hiện`, `Số ERROR (Chặn)`, `Số WARNING (Cảnh báo)`, `Thời gian chạy (giây)`, `Quyết định cổng (RELEASE/HOLD/REWORK)` và biểu đồ cột phân bố lỗi theo `error_type` & `class_name`.
3. **Bảng danh sách lỗi có bộ lọc**: Lọc theo `severity`, `error_type`, `class_name`, `cvat_issue_type`, tìm kiếm theo `frame_id` hoặc `annotation_id`.
4. **Trình xem ảnh & Overlay lỗi trực quan**: Click chọn một dòng lỗi sẽ hiển thị ngay ảnh tương ứng có vẽ overlay OpenCV:
   - **Màu đỏ**: BBox lỗi / cạnh Polygon tự cắt + **dấu `+` đỏ** tại tọa độ điểm tự cắt `location["point"]`.
   - **Màu xanh lục / cyan**: Lớp phủ bán trong suốt của Mask/Polygon (theo đúng Color Map 19 class nếu là Semantic Seg) + khung `mask_bbox` (khi lỗi lệch Mask–BBox) hoặc BBox trùng lặp `related_annotation_id`.
   - **Tùy chọn hiển thị**: Bật/tắt chế độ xem toàn bộ nhãn trong frame vs. chỉ nổi bật nhãn lỗi; bật/tắt khung phóng to (zoom crop) quanh vùng lỗi + nút copy nhanh nội dung gợi ý tạo **CVAT Issue**.
5. **Xuất báo cáo**: Nút **Tải CSV** và **Tải JSON** (hỗ trợ tải toàn bộ hoặc theo bộ lọc đang chọn).

---

## 6. Yêu cầu Phi chức năng (NFRs)

| Hạng mục | Yêu cầu cụ thể | Cách xác minh |
| :--- | :--- | :--- |
| **Bất biến dữ liệu gốc** | Tuyệt đối không ghi đè hay chỉnh sửa thư mục dữ liệu thô (`data/raw/`). | Test tự động so sánh SHA-256 trước và sau khi chạy QC. |
| **Tính tái lập (Determinism)** | Chạy 2 lần trên cùng đầu vào và cấu hình phải ra `errors.csv` giống hệt từng byte (trừ timestamp trong JSON). | Bài test E2E chạy lặp 2 lần trong `pytest`. |
| **Hiệu năng** | Xử lý `≥ 100` ảnh `1280 × 720` (`~1.500–2.000` annotation) trong `< 10 giây` trên CPU laptop thường (không cần GPU). | Đo thời gian thực tế trong Báo cáo Pilot Tuần 3. |
| **Chống sập (Fault Tolerance)** | Dòng JSON hỏng, thiếu file ảnh, tọa độ `NaN`, hoặc polygon 2 điểm phải phát ra `ErrorRecord`/log rõ ràng, không làm văng exception dừng cả lô. | Bộ test đầu vào lỗi (malformed input) trong `pytest`. |
| **Đa nền tảng** | Chạy mượt trên **Windows (PowerShell)** và **Linux/macOS** (`pathlib.Path`, UTF-8 tường minh, nhận diện đuôi `.jpg`/`.JPG`). | Chạy `pytest` và Streamlit trên máy các thành viên. |
| **Không ghi cứng ngưỡng** | 100% ngưỡng & danh sách class đọc từ `configs/qc_config.yaml`. | Unit test thay đổi ngưỡng YAML và kiểm chứng kết quả đổi tương ứng. |
| **Vệ sinh Git & Bảo mật** | Không commit bộ ảnh raw lớn, file `.env`, `.venv/`, `work/`. | Kiểm tra `.gitignore` và review PR. |

---

## 7. Cấu trúc Repository & Phân chia Hợp đồng 4 Vai trò

### 7.1 Cấu trúc thư mục mã nguồn đề xuất
```text
BuildPhase/
├── PROJECT_CONTEXT.md              # Ngữ cảnh nhanh & quy tắc kỹ thuật cốt lõi
├── PROJECT_REQUIREMENTS.md         # Tài liệu đặc tả nguồn (File này)
├── README.md                       # Hướng dẫn cài đặt, chạy CLI, Streamlit & Demo
├── requirements.txt                # Danh sách thư viện Python cố định phiên bản
├── configs/
│   └── qc_config.yaml              # Cấu hình 3 Profile, Color Map & toàn bộ ngưỡng QC
├── src/
│   └── qc_engine/
│       ├── __init__.py
│       ├── models.py               # FrameRecord, AnnotationRecord, ErrorRecord
│       ├── config.py               # Bộ nạp & kiểm tra cấu hình YAML
│       ├── parsers/                # [Người 1 – Data & Parser]
│       │   ├── base.py
│       │   ├── cvat_xml_parser.py  # CVAT XML 1.1 (box, polygon, polyline, cropped RLE mask)
│       │   ├── coco_parser.py      # COCO 1.0 JSON (box, polygon, RLE)
│       │   ├── bdd100k_parser.py   # BDD100K det_20 JSON + poly2d Bezier + ins_seg bitmask
│       │   └── normalizer.py       # Chuẩn hóa tọa độ, alias map, ghép cặp ID
│       ├── rules/
│       │   ├── base.py             # Interface chung BaseRule
│       │   ├── taxonomy_rules.py   # [Người 1/2] Class chuẩn, Shape hợp lệ, Image spec
│       │   ├── bbox_rules.py       # [Người 2 – BBox QC] Ngoài ảnh, tọa độ, nhỏ, trùng lặp
│       │   ├── attribute_rules.py  # [Người 2 – BBox QC] Thuộc tính bắt buộc & chéo truncated
│       │   ├── polygon_rules.py    # [Người 3 – Seg QC] Shapely polygon, tự cắt, polyline lane
│       │   ├── mask_bbox_rules.py  # [Người 3 – Seg QC] Mask/Polygon lệch BBox (IoU + delta)
│       │   └── semseg_rules.py     # [Người 3 – Seg QC] Chồng lấn class, hở pixel, color map
│       ├── engine.py               # [Người 4] Bộ điều phối chạy rule & đánh giá Gate
│       ├── reporter.py             # [Người 4] Xuất errors.csv & errors.json + thống kê
│       ├── visualizer.py           # [Người 4] Vẽ overlay OpenCV (chạy được cả headless)
│       └── cli.py                  # [Người 4] Giao diện dòng lệnh 1 bước
├── app/
│   └── streamlit_app.py            # [Người 4] Giao diện Web Demo tương tác
├── scripts/
│   ├── inject_synthetic_errors.py  # [Cả nhóm] Tạo bộ lỗi giả lập + MANIFEST.csv
│   └── evaluate_pilot.py           # [Cả nhóm] Đo Recall, Precision, F1, thời gian QC
├── tests/
│   ├── fixtures/                   # Mẫu sạch & mẫu lỗi giả lập nhỏ (được commit Git)
│   ├── test_parsers.py
│   ├── test_bbox_rules.py
│   ├── test_attribute_rules.py
│   ├── test_polygon_rules.py
│   ├── test_mask_bbox_rules.py
│   ├── test_semseg_rules.py
│   └── test_e2e_pipeline.py
└── docs/
    ├── PILOT_REPORT.md             # Báo cáo đánh giá Pilot Tuần 3
    └── DEMO_GUIDE.md               # Kịch bản demo & hướng dẫn sử dụng
```

### 7.2 Phân chia công việc & Hợp đồng giao diện giữa các Vai trò
*(Phù hợp cả nhóm 4 vai trò theo kế hoạch N2-04A và đội 5 thành viên Cohort 5A — thành viên thứ 5 có thể phụ trách chung mảng QA/Synthetic Injection/Pilot & Hỗ trợ Parser hoặc Segmentation QC)*:

| Vai trò | Module phụ trách | Đầu vào bắt buộc | Đầu ra cam kết |
| :--- | :--- | :--- | :--- |
| **Người 1 – Data & Parser** | `models.py`, `config.py`, `parsers/*`, chuẩn bị tập dữ liệu MVP | Thư mục ảnh + file annotation (`CVAT XML` / `COCO` / `BDD100K`) + `qc_config.yaml` | `list[FrameRecord]` đã chuẩn hóa tọa độ, kích thước `(W, H)`, `frame_id`/`annotation_id`, rời rạc hóa Bezier, dịch offset CVAT mask |
| **Người 2 – BBox QC** | `rules/taxonomy_rules.py`, `rules/bbox_rules.py`, `rules/attribute_rules.py` | `FrameRecord` + `QCConfig` | `list[ErrorRecord]` cho nhóm Taxonomy, Shape, BBox ngoài ảnh/tọa độ sai/quá nhỏ/trùng lặp cùng class, thiếu thuộc tính & chéo `truncated` |
| **Người 3 – Segmentation QC** | `rules/polygon_rules.py`, `rules/mask_bbox_rules.py`, `rules/semseg_rules.py` | `FrameRecord` + `QCConfig` | `list[ErrorRecord]` cho Polygon tự cắt/không hợp lệ/ngoài ảnh, Polyline vạch đường, Mask lệch BBox (IoU + delta), Chồng lấn class & Hở pixel Semantic Seg |
| **Người 4 – UI & Integration** | `engine.py`, `reporter.py`, `visualizer.py`, `cli.py`, `app/streamlit_app.py` | `list[FrameRecord]` + các rule + `QCConfig` | CLI chạy 1 lệnh, báo cáo `errors.csv`/`errors.json` tái lập 100%, Web Demo Streamlit hiển thị overlay rõ nét & tải báo cáo |
| **Cả nhóm – Testing & Pilot** | `scripts/inject_synthetic_errors.py`, `scripts/evaluate_pilot.py`, `tests/*`, `docs/PILOT_REPORT.md` | Tập mẫu sạch + QC Engine hoàn chỉnh | Bộ test `Pytest` xanh 100%, bộ lỗi giả lập `MANIFEST.csv`, bảng số liệu Pilot (Recall, Precision, F1, Thời gian QC) & Slide Demo |

---

## 8. Chiến lược Kiểm thử Lỗi giả lập & Đánh giá Pilot

### 8.1 Ma trận Tạo lỗi giả lập (`scripts/inject_synthetic_errors.py`)
Mọi quy tắc phải được kiểm chứng đồng thời trên **ca dương (lỗi cố ý chèn vào, ghi nhận trong `MANIFEST.csv`)** và **ca âm khó (nhãn hợp lệ dễ gây nhầm lẫn)**:

| Nhóm Quy tắc | Ca dương — Lỗi giả lập (BẮT BUỘC PHÁT HIỆN) | Ca âm — Nhãn hợp lệ khó (KHÔNG ĐƯỢC BÁO NHẦM) |
| :--- | :--- | :--- |
| **Taxonomy & Shape** | Class `person` trong Profile BBox (`pedestrian`); `car` vẽ bằng `polygon`; `lane/single white` vẽ `polygon` kín | Đủ 20 class đúng shape ở Profile A; đủ 19 class đúng màu ở Profile B |
| **BBox Biên & Tọa độ** | `x_min = -15`; `x_max = W + 20`; đảo `x_min > x_max`; `width = 0`; tọa độ `NaN` | Box chạm đúng mép `(0, 0, W, H)`; lệch sub-pixel `0.3 px` (chỉ WARNING) |
| **BBox Quá nhỏ** | Box nhiễu `1.5 × 2.0 px` (`ERROR`); box `car` `5 × 5 px` (`WARNING`) | `traffic light` `6 × 10 px` hợp lệ theo ngưỡng riêng class; `car` `14 × 12 px` |
| **BBox Trùng lặp** | Copy-paste box `car` lệch 1–2 px (`IoU = 0.96`, `d_norm = 0.02`, `r_area = 0.97`); trùng `track_id` cùng frame | 2 xe nối đuôi nhau (`IoU = 0.65`, lệch tâm); xe che nhau có `occluded=True`; `rider` chồng trên `motorcycle` (khác class) |
| **Thuộc tính & `truncated`** | Thiếu `occluded`; `traffic light` thiếu `trafficLightColor` (BDD100K); BBox chạm mép trái nhưng `truncated=False` (`WARNING`) | `car` không có `trafficLightColor`; `weather="undefined"` (BDD100K); BBox giữa ảnh `truncated=False` |
| **Polygon & Polyline** | Polygon hình nơ (bowtie); tự cắt số 8; `< 3` đỉnh; đỉnh vượt `x = W + 25`; `NaN`; Polyline `lane/*` chỉ có 1 đỉnh | Polygon chữ L lõm hợp lệ; Polygon có lỗ bên trong hợp lệ; Polyline `lane/*` hở bám cong hợp lệ |
| **Mask ↔ BBox & SemSeg** | Mask lệch BBox `25 px` (`IoU = 0.52`); Mask co còn 40% BBox; Mask rỗng toàn số 0; 2 vùng `road` và `sidewalk` đè nhau `120 px²` | Mask khít BBox (`IoU = 0.96`); xe bị cột điện chia 2 mảnh polygon nhưng hợp nhất khớp BBox tổng; vật nhỏ `20 × 20 px` lệch 1 px |

### 8.2 Chỉ số đánh giá Pilot (Tuần 3)
Chạy AutoQC trên tập Pilot (100–200 ảnh thực tế + CVAT export của đội) và đối chiếu với kết quả kiểm tra thủ công của nhóm:

| Chỉ số | Công thức / Cách đo | Mục tiêu MVP |
| :--- | :--- | :--- |
| **Tỷ lệ phát hiện lỗi (Recall)** | $\text{TP} / (\text{TP} + \text{FN})$ trên tổng số lỗi thật đã xác nhận | `≥ 95%` với nhóm lỗi quy tắc/hình học |
| **Tỷ lệ cảnh báo đúng (Precision)** | $\text{TP} / (\text{TP} + \text{FP})$ trên tổng số cảnh báo công cụ tạo ra | `≥ 90%` với `ERROR` (`≥ 80%` tính cả `WARNING`) |
| **Điểm F1** | $2 \cdot \text{Precision} \cdot \text{Recall} / (\text{Precision} + \text{Recall})$ | Báo cáo tổng và tách riêng từng `error_type` |
| **Thời gian QC** | So sánh `Số phút kiểm tra thủ công` vs. `Thời gian chạy AutoQC + Số phút Reviewer duyệt lỗi lọc sẵn` trên cùng lô ảnh | Giảm tối thiểu `≥ 5 lần` thời gian kiểm tra |
| **Số vòng bị trả lại/job** | So sánh số vòng job bị chuyển `rejected` trước và sau khi áp dụng AutoQC trước lúc Submit *(nếu có baseline thực tế từ CVAT Cohort 5A; nếu không có baseline thì ghi rõ và ước lượng dựa trên số lỗi ERROR chặn trước khi nộp)* | Giảm rõ rệt lỗi cấu trúc/hình học bị trả lại |

---

## 9. Kế hoạch triển khai chi tiết 03 Tuần & Tiêu chí Hoàn thành (DoD)

### TUẦN 1 — ĐỌC DỮ LIỆU, CHUẨN HÓA SCHEMA VÀ XÂY DỰNG BBOX QC
- **Ngày 1–2 (Khảo sát & Chốt hợp đồng — Cả nhóm)**:
  - Khảo sát thực tế cấu trúc file **BDD100K** (`det_20` vs. `10K ins_seg`) và file export mẫu từ **CVAT Cohort 5A** (`CVAT XML 1.1` / `COCO 1.0` của cả 2 task).
  - Chốt tập dữ liệu MVP nhỏ (100–200 ảnh `1280 × 720`) để kịp tiến độ 3 tuần.
  - Chốt cứng `src/qc_engine/models.py` và `configs/qc_config.yaml` (đủ 3 Profile) trên GitHub.
- **Ngày 3–4 (Xây dựng Parser & BBox QC)**:
  - **Người 1**: Hoàn thiện `cvat_xml_parser.py`, `coco_parser.py`, `bdd100k_parser.py`, `normalizer.py` + `test_parsers.py`.
  - **Người 2**: Hoàn thiện `taxonomy_rules.py`, `bbox_rules.py` (ngoài ảnh, tọa độ sai, quá nhỏ, trùng lặp cùng class có điều kiện phụ) và `attribute_rules.py` (`occluded`, `truncated` + kiểm tra chéo chạm biên) + unit tests.
  - **Người 3**: Thử nghiệm rời rạc hóa Bezier, Shapely `explain_validity` và đọc mask/bitmask trên mẫu thật.
  - **Người 4**: Dựng khung `engine.py` và `cli.py`.
- **Ngày 5 (Mốc kiểm tra cuối Tuần 1 — DoD Tuần 1)**:
  - Chạy được CLI đọc cả mẫu BDD100K và CVAT XML, phát hiện đúng toàn bộ lỗi Taxonomy/BBox/Thuộc tính kèm `Frame ID` & `Annotation ID`.
  - `pytest tests/test_parsers.py tests/test_bbox_rules.py tests/test_attribute_rules.py` đạt 100% PASS.

### TUẦN 2 — SEGMENTATION QC, BÁO CÁO LỖI VÀ BỘ TEST LỖI GIẢ LẬP
- **Ngày 6–7 (Segmentation QC & Bộ xuất báo cáo)**:
  - **Người 3**: Hoàn thiện `polygon_rules.py` (Shapely tự cắt, bowtie-safe, ngoài ảnh, polyline `lane/*`), `mask_bbox_rules.py` (ghép cặp & hợp nhất đa mảnh, IoU + độ lệch cạnh `Δ_max`) và `semseg_rules.py` (chồng lấn class, hở pixel, color map).
  - **Người 4**: Hoàn thiện `reporter.py` (xuất `errors.csv` & `errors.json` chuẩn hóa + quyết định Gate) và `visualizer.py` (vẽ ảnh overlay BBox/Polygon/Polyline/Mask/Điểm tự cắt).
- **Ngày 8–9 (Tạo lỗi giả lập & Hiệu chỉnh ngưỡng — Cả nhóm)**:
  - Xây dựng `scripts/inject_synthetic_errors.py` sinh đầy đủ các ca dương & ca âm ở Mục 8.1 kèm `MANIFEST.csv`.
  - Viết và chạy toàn bộ `test_polygon_rules.py`, `test_mask_bbox_rules.py`, `test_semseg_rules.py`, `test_e2e_pipeline.py`.
  - Tinh chỉnh ngưỡng trong `configs/qc_config.yaml` trên tập mẫu để giảm thiểu cảnh báo giả (FP) trên xe chồng lấn và đèn giao thông nhỏ.
- **Ngày 10 (Mốc kiểm tra cuối Tuần 2 — DoD Tuần 2)**:
  - Toàn bộ luồng từ `Input → Parser → Normalize → QC Engine (đủ 6+ nhóm rule) → CSV/JSON Report` chạy ổn định bằng 1 lệnh duy nhất, tái lập 100% và toàn bộ `pytest` xanh 100%.

### TUẦN 3 — WEB DEMO STREAMLIT, TÍCH HỢP, PILOT VÀ BÁO CÁO
- **Ngày 11–12 (Web Demo & Tích hợp CVAT — Người 4 chủ trì, cả nhóm hỗ trợ)**:
  - Hoàn thiện `app/streamlit_app.py`: nạp dữ liệu, chỉnh ngưỡng trực tiếp, KPI tổng quan, biểu đồ lỗi, bảng lọc tương tác, trình xem ảnh overlay + zoom vùng lỗi, gợi ý nội dung tạo CVAT Issue, nút tải CSV/JSON.
  - Kiểm thử luồng thực tế: Export job từ CVAT Cohort 5A → Chạy AutoQC trên Streamlit → Đối chiếu mở Issue trên CVAT.
- **Ngày 13–14 (Chạy Pilot & Đo chỉ số — Cả nhóm)**:
  - Thực hiện 1 lượt kiểm tra thủ công làm chuẩn đối chiếu trên lô ảnh Pilot (ghi lại chính xác thời gian & số lỗi thật).
  - Chạy AutoQC qua `scripts/evaluate_pilot.py`, rà soát từng TP/FP/FN, tổng hợp kết quả vào `docs/PILOT_REPORT.md`.
- **Ngày 15 (Hoàn thiện tài liệu & Diễn tập Demo — Cả nhóm)**:
  - Hoàn thiện `README.md`, `docs/DEMO_GUIDE.md` và slide thuyết trình.
  - Kiểm tra sạch từ đầu trên môi trường mới (`git clone` → `pip install -r requirements.txt` → `pytest` → chạy CLI → chạy `streamlit run app/streamlit_app.py`).
  - **DoD Tuần 3**: Đủ 6 đầu ra bắt buộc của đề N2-04A: Mã nguồn Parser & QC Engine, bộ rule BBox & Segmentation hoạt động, báo cáo CSV/JSON có ID, giao diện demo trực quan, bộ test hợp lệ + lỗi giả lập, và Báo cáo Pilot định lượng.

---

## 10. Quản trị Rủi ro & Phương án Dự phòng

| Mã | Rủi ro | Mức độ | Biện pháp kiểm soát & Dự phòng |
| :--- | :--- | :---: | :--- |
| **R1** | Tập BDD100K 100K (`det_20`) không có instance mask; Task 2 Semantic Seg của Cohort 5A không có BBox đi kèm | Cao | Xác minh dữ liệu ngay Ngày 1. Với rule *Mask lệch BBox*, sử dụng giao tập `10K ins_seg` + `det_20` hoặc bộ mẫu kiểm soát xuất từ CVAT có đủ cặp BBox + Polygon/Mask; ghi rõ giới hạn này trong báo cáo & demo. |
| **R2** | Lệch tên class giữa BDD100K (`person`/`motor`/`bike`), Task 1 (`pedestrian`/`traffic light`) và Task 2 (`person`/`traffic_light`) | Cao | Tách riêng 3 Profile trong `configs/qc_config.yaml` để kiểm tra Taxonomy chính xác tuyệt đối, đồng thời dùng `class_alias_map` khi đối chiếu chéo Mask ↔ BBox. |
| **R3** | Cảnh báo giả (FP) quá cao ở lỗi trùng lặp BBox trên ảnh đường phố đông xe | Cao | Bắt buộc dùng tổ hợp `IoU` + `khoảng cách tâm` + `tỷ lệ diện tích` + `occluded`/`track_id` và hiệu chỉnh ngưỡng trên ảnh thực tế ở Tuần 2. |
| **R4** | Lỗi lệch hệ tọa độ khi đọc CVAT XML `<mask>` RLE hoặc đường cong Bezier `'C'` của BDD100K | Trung bình | Cộng dịch `(+left, +top)` ngay tại tầng Parser cho CVAT `<mask>`; rời rạc hóa Bezier trước khi tạo Shapely `Polygon`; có unit test riêng cho cả 2 trường hợp. |
| **R5** | Shapely `buffer(0)` làm biến mất cánh hình nơ (bowtie) hoặc `make_valid` crash khi gặp `NaN` | Trung bình | Lọc `NaN`/`Inf` và `< 3` đỉnh trước khi dựng hình; chỉ đo diện tích sau `make_valid(method="structure", keep_collapsed=False)`. |
| **R6** | Sa đà làm đẹp giao diện Web khiến chậm tiến độ lõi QC Engine hoặc Pilot | Trung bình | Tuân thủ nghiêm thứ tự ưu tiên Mục 1.4: khóa ổn định Parser + QC Engine + Báo cáo CSV/JSON xong hẳn ở Tuần 2 rồi mới tập trung Streamlit ở Tuần 3. |

---

## 11. Công nghệ & Thư viện khuyến nghị (`requirements.txt`)

| Thư viện | Vai trò trong dự án | Phiên bản tối thiểu | Mức độ |
| :--- | :--- | :---: | :---: |
| `python` | Ngôn ngữ lập trình chính | `>= 3.10` | Bắt buộc |
| `numpy` | Xử lý mảng tọa độ, tính IoU, thao tác mask nhị phân | `>= 1.26` | Bắt buộc |
| `opencv-python-headless` | Đọc ảnh, xử lý mask, vẽ overlay lỗi | `>= 4.9` | Bắt buộc |
| `shapely` | Kiểm tra Polygon hợp lệ, tự giao cắt (`explain_validity`, `make_valid`) | `>= 2.1` | Bắt buộc |
| `pillow` | Giải mã an toàn bitmask RGBA PNG & đọc kích thước ảnh | `>= 10.0` | Bắt buộc |
| `pandas` | Tổng hợp bảng thống kê, lọc lỗi và xuất CSV/JSON | `>= 2.2` | Nên dùng |
| `pyyaml` | Nạp và kiểm tra cấu hình `configs/qc_config.yaml` | `>= 6.0` | Bắt buộc |
| `streamlit` | Giao diện Web Demo tương tác Tuần 3 | `>= 1.35` | Khuyến nghị |
| `pytest` | Kiểm thử đơn vị, lỗi giả lập và E2E | `>= 8.0` | Nên dùng |
| `pycocotools` *(tùy chọn)* | Giải mã COCO RLE nén (có thể dự phòng bằng bộ giải mã NumPy thuần) | `>= 2.0.7` | Tùy chọn |
