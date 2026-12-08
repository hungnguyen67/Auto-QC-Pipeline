# ĐẶC TẢ YÊU CẦU DỰ ÁN (PROJECT REQUIREMENTS SPECIFICATION)
## Hệ thống Auto-QC Tiền nộp cho Bounding Box & Segmentation 2D (T022 — CVAT & BDD100K)

| Thông tin | Chi tiết |
| :--- | :--- |
| **Mã đề tài & Nhóm** | `N2-04A` · Nhóm **`T022`** |
| **Lĩnh vực** | Kiểm soát chất lượng dữ liệu thị giác máy tính (Pre-submission Auto-QC / Data QA) |
| **Nguồn dữ liệu & Công cụ** | **CVAT Cohort 5A** (`CVAT for Images 1.1 XML`) & **BDD100K** (`det_20`, `poly2d`, `10K ins_seg` bitmasks) *(Parser `COCO 1.0` ở trạng thái P2 / đang thảo luận)* |
| **Giao diện chính** | **Auto-QC Web App** (FastAPI `app/orca_server.py` + `app/web/`, thiết kế *Cartographic Survey Plate* trong [DESIGN.md](./DESIGN.md)) & CLI `qc_engine.cli` *(kèm Streamlit dự phòng)* |
| **Thời lượng phát triển** | **03 Tuần** (Hoàn thành MVP chạy End-to-End theo hướng Rule-Based) |
| **Quy mô nhóm** | 4 vai trò kỹ thuật (Data & Parser, BBox QC, Segmentation QC, UI & Integration) + Testing chung *(tương thích đội 5 thành viên của Cohort 5A)* |
| **Tài liệu liên quan trong repo** | 1. [PRODUCT.md](./PRODUCT.md) — Hồ sơ sản phẩm & Pain Point<br>2. [DESIGN.md](./DESIGN.md) & [docs/UI_CHANGELOG.md](./docs/UI_CHANGELOG.md) — Hệ thống thiết kế UI<br>3. [huong-di-t022-auto-qc.html](./huong-di-t022-auto-qc.html) — Định hướng Mentor cho nhóm `T022`<br>4. [docs/DEMO_SCRIPT_4MIN.md](./docs/DEMO_SCRIPT_4MIN.md) — Kịch bản Demo 4 phút<br>5. [private/mentor_test/HUONG_DAN_MENTOR_TEST.md](./private/mentor_test/HUONG_DAN_MENTOR_TEST.md) — Đặc tả kiểm thử UAT độc lập |
| **Tài liệu gốc & NotebookLM** | [N2-04A: CVAT & BDD100K 2D BBox & Segmentation AutoQC](https://notebook.google.com/notebook/f9965d39-14dd-4328-ab26-7e9fc7f28fcd) *(lưu 4 tài liệu gốc: `Ke_hoach_3_tuan_N2-04A`, 2 bộ Guideline V1, `huong-dan-annotate-cvat-v2.pdf`)* |

---

## 1. Tổng quan, Mục tiêu & Phạm vi dự án

### 1.1 Bối cảnh, Vai chính & Pain Point cụ thể
- **Vai người dùng chính:** **Annotator** làm việc trên **CVAT (`cohort-5a`)** ngay trước khoảnh khắc bấm *Finish the job* (`annotation: completed → validation`).
- **Nỗi đau cụ thể:** Trong quá trình gán nhãn ảnh đường phố `1280 × 720` (gồm 2 nhóm task: `bbox + polygon + polyline` và `semantic segmentation`), các batch thường xuyên bị Reviewer mở Issue và Lead chuyển về `rejected` không phải vì sai ngữ nghĩa, mà vì những **lỗi kỹ thuật/hình học "vô hình bằng mắt thường"** (polygon tự cắt 1 điểm dạng hình nơ bowtie, box click nhầm `1–2 px`, box tràn mép vài pixel, quên bật `truncated` khi chạm biên, sai tên class/shape). Vòng ping-pong `Annotator → Reviewer → Lead → Annotator` vừa tốn công, vừa làm Reviewer mất tập trung khỏi việc quan trọng nhất là kiểm tra ngữ nghĩa.
- **Định vị giải pháp:** **Pre-flight Check chạy cục bộ tại máy trong vài giây** — biến vòng trả job tốn kém qua Reviewer/Lead thành vòng tự sửa tại máy Annotator trước khi nộp.

### 1.2 Mục tiêu MVP trong 03 tuần
Xây dựng hệ thống **Auto-QC dạng Rule-Based** hoạt động theo nguyên tắc **"máy kiểm quy tắc, người kiểm ý nghĩa"** (không huấn luyện model AI mới trong phạm vi MVP) với 5 năng lực cốt lõi:
1. **Nạp & Chuẩn hóa dữ liệu an toàn (Strict Read-Only):** Đọc ảnh `.jpg` (`1280 × 720`) cùng file annotation xuất từ **CVAT XML 1.1** và **BDD100K** (`JSON` / `10K ins_seg` bitmask PNG), tuyệt đối không chỉnh sửa dữ liệu gốc.
2. **Kiểm tra tự động toàn diện bằng Rule-Based:** Bao phủ đầy đủ **6 nhóm quy tắc cốt lõi của đề `N2-04A`** cộng với các quy tắc ràng buộc từ **2 bộ Guideline CVAT V1** (Taxonomy 20 class & 19 class, đúng loại shape, Polyline vạch kẻ đường, kiểm tra chéo `truncated` chạm biên, chống chồng lấn class có `respect_z_order` & hở pixel trong Semantic Segmentation).
3. **Truy vết lỗi chính xác, phân tách nhóm lỗi & Cổng 3 trạng thái:** Mỗi lỗi gắn đầy đủ `frame_id`, `annotation_id`, `class_name`, `error_type`, `severity`, `qc_category`, `guideline_ref`, `message`, `location`, `metrics` và `cvat_issue_type` *(chỉ gắn cho `WARNING` cần người phán đoán)*; hỗ trợ lối ra cho cổng `HOLD` qua `reports/reviewed_warnings.json`; xuất báo cáo **CSV** và **JSON**.
4. **Giao diện Web App trực quan (Auto-QC Web App):** Cho phép chọn **1-click Presets** hoặc nạp file, chỉnh ngưỡng trực tiếp, xem **Gate Verdict Plate**, biểu đồ drilldown (`By Rule` / `By Class`), **Inspect Workbench** với overlay OpenCV, **Frame Loupe**, **Spatial Map**, **Repair Preview** (Read-Only), duyệt `WARNING` đơn lẻ/hàng loạt, copy CVAT Issue và xuất CSV/JSON.
5. **Kiểm thử tự động & Đánh giá Pilot chống thiên lệch:** Bộ test `Pytest` xanh 100% (ca dương + ca âm khó), bộ UAT độc lập 3 Profile (`private/mentor_test/`), và giao thức Pilot tách **Calibration Set** vs **Blind Test Set** đo đủ 6 chỉ số gồm **Độ phủ lỗi thật (Real Defect Coverage)**.

### 1.3 Ranh giới Phạm vi (In-Scope vs. Out-of-Scope)

| Trong phạm vi (MVP — Bắt buộc) | Ngoài phạm vi / P2 Đang thảo luận |
| :--- | :--- |
| QC Engine dạng Rule-Based, dễ giải thích, tái lập 100% | Huấn luyện hoặc tinh chỉnh model AI/Deep Learning mới |
| 3 Profile dữ liệu: `cvat_bbox_polygon_polyline`, `cvat_semantic_seg`, `bdd100k` | Parser **`COCO 1.0`** *(P2 — đang thảo luận, chưa triển khai trong code)* |
| Quy tắc `FR-00` → `FR-07`, báo cáo `FR-08`, CLI `FR-09`, Web App `FR-10` | Backend **`FR-11` (`job_stats.py`)** *(P2 — đang thảo luận phạm vi; đã có config `job_stats` & tab `Consistency` trên UI)* |
| Toàn bộ ngưỡng & schema cấu hình ngoài qua `configs/qc_config.yaml` | Tự động upload đè annotation vào CVAT *(vi phạm Quy tắc #6 của Cohort 5A)* |
| Cổng 3 trạng thái (`REWORK`/`HOLD`/`RELEASE`) + `reviewed_warnings.json` | Nền tảng quản trị QC đa người dùng, phân quyền RBAC, CSDL riêng |
| Auto-QC Web App (FastAPI + `app/web/`, path sandboxing) + CLI + UAT Mentor | QC 3D Cuboid, Point Cloud LiDAR hoặc Tracking video đa khung hình |

### 1.4 Thứ tự ưu tiên triển khai (Chiến lược Luồng chủ lực)
Áp dụng đúng định hướng ưu tiên của Mentor để tránh dàn trải:
1. **P0 (Tuần 1 — Luồng chủ lực E2E):** Parser `CVAT XML 1.1` + Profile `cvat_bbox_polygon_polyline` + Rule `FR-00..FR-04` + Xuất báo cáo CSV/JSON + **dựng UI tối giản ngay cuối Tuần 1** + ghi nhận baseline số vòng `rejected` từ CVAT `cohort-5a`.
2. **P0 (Tuần 2 — Segmentation, Mask–BBox & Pilot lần 1):** Rule `FR-05..FR-07` (Polygon, Polyline, Semantic Seg có `respect_z_order`) + Parser `BDD100K` (`det_20`, Bezier `'C'`, `10K ins_seg`) cho luật `MASK_BBOX_MISALIGNED` (`FR-06`) + tách tập chỉnh ngưỡng & tập đo mù + chạy thử trên job thật.
3. **P1 (Tuần 3 — Hoàn thiện Web App, UAT & Pilot đầy đủ):** Hoàn thiện **Auto-QC Web App** theo [DESIGN.md](./DESIGN.md), luồng `Warning Sign-off` (`HOLD → RELEASE`), 1-click Presets & path sandboxing, bộ UAT độc lập cho Mentor (`private/mentor_test/`), Pilot đầy đủ & diễn tập Kịch bản Demo 4 phút.
4. **P2 (Đang thảo luận / Sau MVP):** Parser `COCO 1.0` và backend `FR-11` (`job_stats.py` — Cross-Job Consistency).

---

## 2. Phân tích & Đồng bộ Tài liệu dự án (BDD100K vs. CVAT Cohort 5A)

### 2.1 Bảng đối chiếu & đồng bộ 3 Profile dữ liệu

| Tiêu chí | Profile A: `cvat_bbox_polygon_polyline` *(Guideline BBox/Poly V1)* | Profile B: `cvat_semantic_seg` *(Guideline Semantic Seg V1)* | Profile C: `bdd100k` *(BDD100K `det_20` + `10K ins_seg`)* |
| :--- | :--- | :--- | :--- |
| **Thư mục & Quy chuẩn ảnh** | `images/`, `.jpg`, `1280 × 720` px *(VD: `G01_B001.jpg`)* | `segmentation/images/`, `.jpg`, `1280 × 720` px | `images/`, `.jpg`, `1280 × 720` px |
| **Danh sách Class chuẩn** | **20 class chia 3 nhóm:**<br>• **BBox (10):** `pedestrian`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle`, `traffic light`, `traffic sign`<br>• **Polygon (2):** `area/direct`, `area/alternative`<br>• **Polyline (8):** `lane/crosswalk`, `lane/double white`, `lane/double yellow`, `lane/double other`, `lane/road curb`, `lane/single white`, `lane/single yellow`, `lane/single other` | **19 class cố định** *(kèm Color Map HEX/RGB)*:<br>`road`, `sidewalk`, `building`, `wall`, `fence`, `pole`, `traffic_light`, `traffic_sign`, `vegetation`, `terrain`, `sky`, `person`, `rider`, `car`, `truck`, `bus`, `train`, `motorcycle`, `bicycle` | • `det_20` **(10 class BBox):** `person`, `rider`, `car`, `truck`, `bus`, `train`, `motor`, `bike`, `traffic light`, `traffic sign`<br>• `drivable area` (`poly2d` + `areaType`)<br>• `lane` (`poly2d` + `laneTypes`)<br>• `10K ins_seg`: bitmask RGBA có `instance_id` |
| **Loại Shape bắt buộc** | BBox → `bbox`<br>Drivable area → `polygon` (kín)<br>Lane marking → `polyline` (hở) | `polygon` hoặc `mask` (Brush/RLE) — bài toán **Semantic** (không có BBox đi kèm) | `box2d` (BBox), `poly2d` (`vertices`, `types`: `'L'`/`'C'`, `closed`), `ins_seg` RGBA PNG bitmask |
| **Thuộc tính bắt buộc** | `occluded` (`bool`), `truncated` (`bool`) cho BBox | Không bắt buộc attribute riêng; kiểm tra đúng 19 class & `color_map_hex` | Frame: `weather`, `scene`, `timeofday`<br>Label: `occluded`, `truncated`, `trafficLightColor` (với `traffic light`), `areaType` (với `drivable area`) |
| **Bẫy đồng bộ tên Class** | Dùng **`pedestrian`**, **`motorcycle`**, **`bicycle`**, **`traffic light`** (dấu cách) | Dùng **`person`**, **`motorcycle`**, **`bicycle`**, **`traffic_light`** (gạch dưới `_`) | Dùng **`person`**, **`motor`**, **`bike`**, **`traffic light`** (dấu cách) |

> [!IMPORTANT]
> **Quy tắc bắt buộc về ánh xạ tên Class (`class_alias_map`):**
> 1. Khi kiểm tra **Taxonomy (`INVALID_CLASS_NAME`)**, QC Engine **PHẢI** đối chiếu nguyên văn với danh sách class chuẩn của Profile đang chọn (Guideline cấm tự đổi tên class).
> 2. Chỉ khi đối chiếu chéo **Mask ↔ BBox** giữa các nguồn dữ liệu, Normalizer mới sử dụng bảng ánh xạ chuẩn hóa: `pedestrian ↔ person`, `motor ↔ motorcycle`, `bike ↔ bicycle`, `traffic light ↔ traffic_light`, `traffic sign ↔ traffic_sign`.

### 2.2 Bảng màu chuẩn 19 Class cho Semantic Segmentation (`Profile B`)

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

| Định dạng | Trạng thái | Cách lưu Frame ID & Shape | Lưu ý kỹ thuật sống còn |
| :--- | :---: | :--- | :--- |
| **CVAT for Images 1.1 (`.xml`)** | **Đã triển khai** | `<image id name width height>`, `<box>`, `<polygon>`, `<polyline>`, `<mask rle left top width height>`, `<meta><task><labels>` | 1. Sinh `annotation_id` tất định dạng `f"{frame_id}::shape_{idx}"`.<br>2. `<mask>` RLE nằm trong hệ tọa độ crop cục bộ `(left, top, width, height)` → **PHẢI** cộng dịch `(+left, +top)` về ảnh gốc.<br>3. Trích xuất `<color>` từ `<meta>` vào `AnnotationRecord.color_hex`. |
| **BDD100K (`.json` + `ins_seg/*.png`)** | **Đã triển khai** | `name`, `attributes`, `box2d`, `poly2d`, `ins_seg` RGBA PNG bitmask (`R`: category, `G`: attr, `B+A`: instance_id) | 1. Tập `100K det_20` không có instance mask; mask nằm ở tập `10K ins_seg`.<br>2. `poly2d.types` chứa `'C'` (Bezier bậc 3) → **PHẢI** rời rạc hóa trước khi đưa vào Shapely.<br>3. Ghép cặp `box2d` với mask `ins_seg` theo category & độ phủ. |
| **COCO 1.0 (`.json`)** | *P2 — Đang thảo luận* | `images[]`, `annotations[]` (`bbox: [x,y,w,h]`, `segmentation` polygon/RLE) | Chuyển `[x, y, w, h]` → `[x, y, x+w, y+h]`; kiểm tra `w <= 0` hoặc `h <= 0` trước khi chuyển. |

### 2.4 Tích hợp với Quy trình vận hành CVAT Cohort 5A
- **Vòng đời Job:** `annotation (in progress → completed)` → `validation` (Reviewer mở CVAT Issue nếu sai → Lead trả về `annotation / rejected`) → `acceptance (completed)`.
- **Tuân thủ Quy tắc #6:** Không bao giờ upload annotation có sẵn vào job trên CVAT. Auto-QC chạy ngoại tuyến (`Export CVAT XML → Auto-QC tại máy → Tự sửa tay trên CVAT → Quét lại đến RELEASE → Finish the job`), đồng thời hỗ trợ nút **Copy** nội dung Issue chuẩn cho các ca `WARNING` cần Reviewer phán đoán (`UNCERTAIN_CLASS`, `UNCERTAIN_BOUNDARY`, `UNCERTAIN_SCOPE`, `ATTRIBUTE_CHECK`, `LOW_VISIBILITY`).

---

## 3. Kiến trúc hệ thống & Luồng dữ liệu

```mermaid
flowchart LR
    A["Input Read-Only\nẢnh 1280x720 (.jpg)\n+ CVAT XML / BDD100K JSON + ins_seg"] --> B["Format Parser Adapter\ncvat_xml | bdd100k\n(coco: P2)"]
    B --> C["Canonical Normalizer\nTọa độ, WxH, ID tất định,\nBezier, Offset Mask, Attrs"]
    C --> D["QC Engine Orchestrator\nconfigs/qc_config.yaml + Profile"]
    D --> D1["FR-00: Taxonomy,\nShape & Color Map"]
    D --> D2["FR-01..04: BBox\n& Thuộc tính"]
    D --> D3["FR-05..07: Polygon,\nPolyline, Mask & SemSeg"]
    D --> D4["FR-11: Cross-Job Stats\n(P2 - Đang thảo luận)"]
    D1 --> E["Bộ tổng hợp lỗi &\n3-State Gate (REWORK/HOLD/RELEASE)"]
    D2 --> E
    D3 --> E
    D4 -.-> E
    R["reports/reviewed_warnings.json\nLối ra cho HOLD (Read-Only nguồn)"] -.-> E
    E --> F1["Báo cáo\nerrors.csv & errors.json\n+ CLI Exit Code (0/10/20)"]
    E --> F2["Auto-QC Web App\nFastAPI + app/web/\n(Path Sandboxing, Presets, Overlay)"]
    F2 -.-> G["Sửa tay trên CVAT\nhoặc Copy Issue Payload"]
```

### Luồng xử lý 6 bước chuẩn hóa
1. **Input (Bất biến):** Chỉ đọc, hỗ trợ đường dẫn Windows/Linux và đuôi ảnh không phân biệt hoa/thường (`.jpg`/`.JPG`).
2. **Parser:** Nhận `--format {cvat_xml, bdd100k}` và `--profile {cvat_bbox_polygon_polyline, cvat_semantic_seg, bdd100k}` (kèm `--ins-seg-dir` cho BDD100K). Đọc kích thước ảnh thực tế từ header file ảnh để đối chiếu với metadata.
3. **Normalize:** Đưa toàn bộ BBox về `[x_min, y_min, x_max, y_max]`; giữ nguyên `class_name` gốc để kiểm tra Taxonomy; chuẩn hóa thuộc tính; rời rạc hóa Bezier `'C'`; cộng dịch `(+left, +top)` cho CVAT `<mask>`; ghép cặp BBox với Polygon/Mask.
4. **QC Engine:** Chạy độc lập từng nhóm quy tắc — một annotation lỗi cú pháp hoặc `NaN` không làm crash cả lô; kết quả sắp xếp tất định theo `(frame_id, annotation_id, error_type)`.
5. **Error Report & 3-State Gate:** Xuất `errors.csv` (UTF-8-SIG) và `errors.json` (kèm `summary`, `config_sha256`, quyết định cổng `RELEASE` / `HOLD` / `REWORK` có trừ các `WARNING` đã duyệt trong `reports/reviewed_warnings.json`).
6. **Web App / CLI:** Gọi trực tiếp `qc_engine`, hiển thị Gate Verdict Plate, biểu đồ drilldown, bảng lỗi, Inspect Workbench (overlay OpenCV, Frame Loupe, Spatial Map, Repair Preview), duyệt `WARNING`, copy Issue và xuất CSV/JSON.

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
    closed: bool = True                           # True = Polygon, False = Polyline (Lane)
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
    qc_category: str = "Geometry"                 # "Taxonomy" | "Geometry" | "Attributes" | "Instance_Overlap" | "Consistency"
    guideline_ref: Optional[str] = None           # Điều khoản guideline bị vi phạm
    related_annotation_id: Optional[str] = None   # ID đối tượng thứ 2 (lỗi trùng lặp / chồng lấn)
    cvat_issue_type: Optional[str] = None         # Chỉ gắn UNCERTAIN_* | ATTRIBUTE_CHECK | LOW_VISIBILITY cho WARNING cần người phán đoán; None với ERROR chắc chắn
    metrics: dict[str, Any] = field(default_factory=dict)
```

### 4.2 Cấu hình ngưỡng & Profile (`configs/qc_config.yaml`)
**Cấm tuyệt đối** ghi cứng (hardcode) ngưỡng số hoặc danh sách class trong mã nguồn rule. Khối cấu hình chuẩn khớp 100% với [configs/qc_config.yaml](./configs/qc_config.yaml):

```yaml
dataset:
  profile: "cvat_bbox_polygon_polyline"  # cvat_bbox_polygon_polyline | cvat_semantic_seg | bdd100k
  format: "cvat_xml"                     # cvat_xml | coco | bdd100k
  expected_image_size: [1280, 720]
  allowed_image_extensions: [".jpg", ".jpeg", ".png"]
  verify_image_dimensions: true

gate:
  warn_ratio_hold: 0.10                  # >= 10% frame có WARNING chưa duyệt -> HOLD (exit code 10)

class_alias_map:
  pedestrian: "person"
  motor: "motorcycle"
  bike: "bicycle"
  "traffic light": "traffic_light"
  "traffic sign": "traffic_sign"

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
      "traffic light": { min_width_px: 4.0, min_height_px: 6.0, min_area_px2: 24.0 }
      "traffic sign":  { min_width_px: 5.0, min_height_px: 5.0, min_area_px2: 25.0 }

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

  semantic_seg_rules:
    enabled: true
    respect_z_order: true                # Rasterize theo z_order trước khi kiểm tra chồng lấn class
    overlap_area_error_px2: 25.0
    unlabeled_ratio_warning: 0.05
    check_color_map: true

  mask_bbox_alignment:
    enabled: true
    iou_error_threshold: 0.70
    iou_warning_threshold: 0.85
    max_edge_delta_px_error: 12.0
    max_edge_delta_px_warn: 5.0
    small_object_area_px2: 1024.0
    small_object_min_delta_px: 3.0

  job_stats:                             # Cấu hình cho FR-11 (P2 - Đang thảo luận)
    enabled: true
    count_zscore_warning: 2.0
    area_drift_ratio_warning: 0.50
    attr_rate_delta_warning: 0.25
```

*(Danh sách đầy đủ `profiles.*` và `color_map_hex` 19 class xem trực tiếp trong [configs/qc_config.yaml](./configs/qc_config.yaml).)*

---

## 5. Đặc tả chi tiết Yêu cầu Chức năng & Quy tắc QC (FR-00 đến FR-11)

> **Quy tắc phân loại chung:** Mọi lỗi bắt buộc gắn `qc_category` (`Taxonomy` | `Geometry` | `Attributes` | `Instance_Overlap` | `Consistency`) và `guideline_ref`. Trường `cvat_issue_type` (`UNCERTAIN_*` | `ATTRIBUTE_CHECK` | `LOW_VISIBILITY`) **chỉ gắn cho `WARNING` cần người phán đoán**; mọi `ERROR` chắc chắn đặt `cvat_issue_type = None`.

### FR-00: Kiểm tra Quy chuẩn Ảnh, Taxonomy & Loại Shape
- **`qc_category`:** `Taxonomy` (hoặc `Geometry` cho kích thước ảnh) · **`guideline_ref`:** `BBox/SemSeg Guideline V1 §Taxonomy & Image Spec`
- **Mã lỗi:**
  - `IMAGE_SPEC_MISMATCH` (`ERROR` / `WARNING`): Ảnh hỏng không mở được (`ERROR`), sai kích thước so với `1280 × 720` hoặc lệch metadata (`ERROR`), sai đuôi ảnh (`WARNING`).
  - `INVALID_CLASS_NAME` (`ERROR`, `cvat_issue_type=None`): Tên class không thuộc danh sách chuẩn của Profile đang chạy.
  - `INVALID_SHAPE_FOR_CLASS` (`ERROR`, `cvat_issue_type=None`): Gán sai loại shape theo Taxonomy (VD: `car` vẽ bằng `polygon`, `area/direct` vẽ bằng `bbox`).
  - `COLOR_MAP_MISMATCH` (`WARNING`, `cvat_issue_type="ATTRIBUTE_CHECK"`): Trong Profile Semantic Seg, màu label `<meta>` CVAT không khớp bảng màu 19 class chuẩn.

### FR-01: BBox ngoài ảnh & Tọa độ/Kích thước không hợp lệ *(Cốt lõi N2-04A)*
- **`qc_category`:** `Geometry` · **`guideline_ref`:** `BBox Guideline V1 §Bounds`
- **Mã lỗi:**
  - `BBOX_INVALID_COORDS` (`ERROR`, `cvat_issue_type=None`): Tọa độ `NaN`/`Inf`, không phải số, hoặc `x_min >= x_max` / `y_min >= y_max`.
  - `BBOX_OUT_OF_BOUNDS` (`ERROR` nếu `overshoot > tolerance_px`, `WARNING` với `cvat_issue_type="UNCERTAIN_BOUNDARY"` nếu `0 < overshoot <= tolerance_px`):
    $$\text{overshoot} = \max(0, -x_{\min}, -y_{\min}, x_{\max} - W, y_{\max} - H)$$

### FR-02: BBox quá nhỏ *(Cốt lõi N2-04A)*
- **`qc_category`:** `Geometry` · **`guideline_ref`:** `BBox Guideline V1 §Min Size`
- **Mã lỗi:** `BBOX_TOO_SMALL`
  - Nếu `width <= hard_noise_px` hoặc `height <= hard_noise_px` (`<= 2.0 px`) → **`ERROR`** (`cvat_issue_type=None`, nhiễu click chuột).
  - Ngược lại nếu nhỏ hơn `(min_w, min_h, min_area)` (có áp `per_class_overrides` cho `traffic light` & `traffic sign`) → **`WARNING`** (`cvat_issue_type="LOW_VISIBILITY"`).

### FR-03: BBox trùng lặp bất thường cùng Class *(Cốt lõi N2-04A + BBox Guideline)*
- **`qc_category`:** `Instance_Overlap` · **`guideline_ref`:** `BBox Guideline V1 §Overlap & Duplicates`
- **Mã lỗi:** `DUPLICATE_TRACK_ID_IN_FRAME` (`ERROR`), `BBOX_DUPLICATE_SAME_CLASS` (`ERROR` / `WARNING`).
- **Thuật toán:** Nhóm theo `class_name` trong cùng frame, xét từng cặp `(A, B)`:
  - Trùng `track_id` cùng frame → `DUPLICATE_TRACK_ID_IN_FRAME` (`ERROR`). Khác `track_id` (khi `ignore_if_distinct_track_id=true`) → bỏ qua.
  - Tính tổ hợp 3 chỉ số:
    $$\text{IoU}(A, B) = \frac{\text{Area}(A \cap B)}{\text{Area}(A \cup B)}, \quad d_{\text{norm}} = \frac{\sqrt{(c_{x,A}-c_{x,B})^2 + (c_{y,A}-c_{y,B})^2}}{\max(\text{diag}_A, \text{diag}_B)}, \quad r_{\text{area}} = \frac{\min(\text{Area}_A, \text{Area}_B)}{\max(\text{Area}_A, \text{Area}_B)}$$
  - Đạt ngưỡng ERROR (`IoU >= 0.90`, `d_norm <= 0.10`, `r_area >= 0.80`): nếu có `occluded == True` (hoặc khác `z_order`) khi `downgrade_if_occluded=true` → hạ xuống **`WARNING`** (`cvat_issue_type="UNCERTAIN_BOUNDARY"`); ngược lại → **`ERROR`** (`cvat_issue_type=None`).
  - Đạt ngưỡng WARNING (`IoU >= 0.75` với điều kiện nới lỏng) → **`WARNING`** (`cvat_issue_type="UNCERTAIN_BOUNDARY"`).

### FR-04: Thuộc tính bắt buộc & Kiểm tra chéo `truncated` *(Cốt lõi N2-04A + BBox Guideline)*
- **`qc_category`:** `Attributes` · **`guideline_ref`:** `BBox Guideline V1 §Attributes`
- **Mã lỗi:**
  - `MISSING_REQUIRED_ATTRIBUTE` (`ERROR`, `cvat_issue_type=None`): Thiếu khóa bắt buộc / `None` / `""`.
  - `INVALID_ATTRIBUTE_VALUE` (`ERROR`, `cvat_issue_type=None`): Sai kiểu hoặc ngoài tập enum hợp lệ (giá trị hợp lệ theo schema như `"undefined"` / `"none"` không bị báo lỗi).
  - `TRUNCATED_BOUNDARY_MISMATCH` (`WARNING`, `cvat_issue_type="ATTRIBUTE_CHECK"`): Cạnh BBox chạm biên trong `<= boundary_touch_px` (`2.0 px`) mà `truncated == False`.

### FR-05: Polygon tự giao cắt, vượt biên & Polyline vạch kẻ đường *(Cốt lõi N2-04A)*
- **`qc_category`:** `Geometry` · **`guideline_ref`:** `BBox/Polygon Guideline V1 §Geometry`
- **Mã lỗi:** `POLYGON_INVALID_COORDS` (`ERROR`), `POLYGON_TOO_FEW_VERTICES` (`ERROR`), `POLYGON_SELF_INTERSECTION` (`ERROR`), `POLYGON_ZERO_AREA` (`ERROR`), `GEOMETRY_OUT_OF_BOUNDS` (`ERROR`/`WARNING`), `POLYGON_REPEATED_VERTICES` (`WARNING`), `POLYLINE_INVALID` (`ERROR`/`WARNING`).
- **Kỹ thuật Shapely 2.x bắt buộc:**
  1. Lọc `NaN`/`Inf` và `< 3` đỉnh **trước** khi gọi Shapely.
  2. Rời rạc hóa đường cong Bezier `'C'` (BDD100K) trước khi dựng `Polygon`.
  3. Gọi `shapely.validation.explain_validity(geom)` để trích tọa độ `(x, y)` điểm tự cắt lưu vào `location["point"]`.
  4. **Không** kiểm tra `area == 0` trước khi sửa thử và **cấm** dùng `buffer(0)`; dùng `shapely.make_valid(geom, method="structure", keep_collapsed=False)` để đo diện tích thật & tạo `repair_preview` (chỉ hiển thị xem trước, không ghi đè file gốc).

### FR-06: Mask / Polygon lệch đáng kể so với BBox tương ứng *(Cốt lõi N2-04A)*
- **`qc_category`:** `Geometry` · **`guideline_ref`:** `BDD100K / N2-04A §Mask-BBox Alignment`
- **Mã lỗi:** `MASK_EMPTY` (`ERROR`), `MASK_BBOX_MISALIGNED` (`ERROR` / `WARNING`).
- **Thuật toán:** Đồng bộ tọa độ (`+left, +top` cho CVAT `<mask>`), hợp nhất đa mảnh (`unary_union`), áp dụng **tiêu chí kép (`IoU` + độ lệch cạnh $\Delta_{\max}$)**:
  $$\Delta_{\max} = \max(|x_{\min}^m - x_{\min}^b|,\; |y_{\min}^m - y_{\min}^b|,\; |x_{\max}^m - x_{\max}^b|,\; |y_{\max}^m - y_{\max}^b|)$$
  - **Vật nhỏ (`area <= 1024 px²`):** Chỉ báo khi đồng thời không đạt `IoU` **VÀ** $\Delta_{\max} > 3.0\text{ px}$ (tránh nhiễu raster 1–2 px).
  - **Vật vừa/lớn:** `IoU < 0.70` **HOẶC** $\Delta_{\max} > 12.0\text{ px}$ → `ERROR`; giữa ngưỡng `error` và `warning` → `WARNING` (`cvat_issue_type="UNCERTAIN_BOUNDARY"`). Lưu cả `bbox` và `mask_bbox` trong `location`.

### FR-07: Quy tắc chuyên biệt Semantic Segmentation *(Guideline Semantic Seg V1)*
- **`qc_category`:** `Instance_Overlap` / `Geometry` · **`guideline_ref`:** `Semantic Seg Guideline V1 §Overlap & Coverage`
- **Mã lỗi:**
  - `SEMSEG_CLASS_OVERLAP` (`ERROR`): Khi `respect_z_order: true`, rasterize các hình theo `z_order` trước để tránh báo giả hàng loạt trên polygon CVAT xếp lớp; chỉ báo lỗi khi 2 class khác nhau chồng lấn cùng tầng `z_order` có diện tích `> overlap_area_error_px2` (`25 px²`).
  - `INSTANCE_OVERLAP_OR_DUPLICATE` (`WARNING` / `ERROR`, `cvat_issue_type="UNCERTAIN_BOUNDARY"`): Hai polygon cùng class chồng lấn bất thường tại cùng `z_order`.
  - `SEMSEG_UNLABELED_GAPS` (`WARNING`, `annotation_id="FRAME"`): Tỷ lệ pixel chưa gán nhãn vượt `unlabeled_ratio_warning` (`5%`).

### FR-08: Chuẩn hóa Báo cáo lỗi, Xuất CSV / JSON & Lối ra cho `HOLD`
- **`errors.csv` (UTF-8-SIG):** `frame_id, annotation_id, related_annotation_id, class_name, error_type, severity, qc_category, guideline_ref, cvat_issue_type, message, loc_x_min, loc_y_min, loc_x_max, loc_y_max, loc_point_x, loc_point_y, metrics_json`.
- **`errors.json`:** Chứa `schema_version`, `generated_at_utc`, `profile`, `dataset_format`, `config_sha256`, `summary` (`total_frames`, `total_annotations`, `frames_with_errors`, `total_findings`, `error_count`, `warning_count`, `by_error_type`, `execution_time_sec`, `gate_decision`) và mảng `errors[]`.
- **Lối ra cho `HOLD` (`reports/reviewed_warnings.json`):** Lưu các `WARNING` được xác nhận *"đã xem, giữ nguyên"* kèm `reason` và `reviewed_at`, khóa theo `(frame_id, annotation_id, error_type)`. Khi tính `warn_ratio` để quyết định `HOLD` vs `RELEASE`, các cảnh báo đã duyệt được loại trừ mà **không bao giờ chạm dữ liệu gốc**.

### FR-09: Chạy dòng lệnh một bước (CLI) & Mã thoát cổng QC
- Lệnh chuẩn:
  `python -m qc_engine.cli --input <duong_dan_nhan> --images <thu_muc_anh> [--ins-seg-dir <thu_muc_ins_seg>] --format <cvat_xml|bdd100k> --profile <cvat_bbox_polygon_polyline|cvat_semantic_seg|bdd100k> --config configs/qc_config.yaml --out reports/`
- **Mã thoát (Exit Code):** `0` (`RELEASE`), `10` (`HOLD`), `20` (`REWORK`), `1` (`RUNTIME_ERROR`).

### FR-10: Giao diện Web App (Auto-QC Web App & Streamlit dự phòng)
Giao diện chính thức là **Auto-QC Web App** (`app/orca_server.py` + `app/web/`, khởi chạy bằng `python scripts/run_demo.py` tại `http://127.0.0.1:8000`), thiết kế theo hệ thống **Cartographic Survey Plate** trong [DESIGN.md](./DESIGN.md):
1. **Top Command Bar & Settings Drawer (`360px`):** Chọn Profile, Format, tải file/ZIP hoặc chọn **1-click Demo/Mentor Presets**; thanh trượt ngưỡng gom trong drawer có chỉ báo dirty-state (`setSettingsDirty`) và nút **Run QC**; chuyển đổi **Light / OLED Dark Mode** và **song ngữ VN/EN**.
2. **Dataset Overview & Gate Verdict Plate:** Ghim rõ quyết định cổng (`REWORK` / `HOLD` / `RELEASE`), 4 chỉ số Telemetry (`Frames`, `Annotations`, `Blocking Errors`, `Open Warnings`) và lưới **2×2 Preset Survey Ledger**.
3. **Analysis & Clickable Queue Drilldown:** Biểu đồ `By Rule` và `By Class` cho phép bấm trực tiếp để nhảy sang màn hình Inspect đã lọc sẵn.
4. **Inspect Workbench (Desktop-first `1280 × 720`):**
   - Sân khấu soi ảnh tối cố định (`#10151F`) với overlay OpenCV (đỏ = lỗi/điểm tự cắt `+`, xanh lá = repair preview, cyan = `mask_bbox`), pan/zoom/`Fit`, **Frame Loupe** (kính lúp soi chi tiết) và **Spatial Map Canvas** (bản đồ phân bố không gian lỗi).
   - Cột Triage với danh sách lỗi lọc được, Inspector dock, nút **Copy** nội dung CVAT Issue, **Warning Sign-off** (đơn lẻ & hàng loạt `Acknowledge`/`Undo` ghi vào `reports/reviewed_warnings.json`) và **Export CSV / Export JSON**.
5. **An toàn triển khai:** Cơ chế **Path Sandboxing** (`ALLOWED_DATA_ROOTS = tests/fixtures/, private/`, trả `403` nếu truy cập ngoài phạm vi) và chế độ `ORCA_UPLOAD_ONLY=1` (khóa hoàn toàn nhập đường dẫn phía server, dùng trong `Dockerfile` & `render.yaml`).
6. *(Dự phòng)* Bản Streamlit tại `app/streamlit_app.py` (cache theo `(file_hash, config_sha256)`, `st.form`, `st.session_state`, vẽ overlay on-demand).

### FR-11: Thống kê so sánh nhất quán giữa các Job (Cross-Job Consistency) *(P2 — Đang thảo luận)*
- **Mục đích:** So sánh nhiều job đã export theo phân bố nhãn/ảnh (`labels_per_frame`, Z-score `> count_zscore_warning`), diện tích trung vị theo class (`area_drift_ratio_warning > 50%`) và tỷ lệ thuộc tính (`occluded`/`truncated` lệch `> 25%`); phát cảnh báo `JOB_STAT_OUTLIER` (`WARNING`, `qc_category="Consistency"`).
- **Trạng thái hiện tại:** Đã cấu hình khối `job_stats` trong `configs/qc_config.yaml` và có tab `Consistency` trên UI; phần rule backend `src/qc_engine/rules/job_stats.py` đang ở trạng thái **P2 — chờ chốt phạm vi triển khai**.

---

## 6. Yêu cầu Phi chức năng (NFRs)

| Hạng mục | Yêu cầu cụ thể | Cách xác minh |
| :--- | :--- | :--- |
| **Bất biến dữ liệu gốc** | Tuyệt đối không ghi đè hay chỉnh sửa thư mục ảnh/nhãn gốc. | Test tự động so sánh SHA-256 trước và sau khi chạy QC (`TC-X01`). |
| **Tính tái lập (Determinism)** | Chạy 2 lần trên cùng đầu vào và cấu hình phải ra `errors.csv` giống hệt từng byte. | Bài test E2E chạy lặp 2 lần trong `pytest` (`TC-X04`). |
| **Hiệu năng** | Xử lý `≥ 100` ảnh `1280 × 720` (`~1.500–2.000` annotation) trong `< 10 giây` trên CPU laptop thường. | Đo thời gian thực tế và hiển thị trên thanh KPI. |
| **Chống sập (Fault Tolerance)** | File JSON/XML hỏng, thiếu ảnh, tọa độ `NaN`, polygon 2 điểm phải báo lỗi rõ ràng, không crash cả lô. | Bộ test malformed input trong `pytest`. |
| **An toàn & Sandbox** | API Web không đọc đường dẫn ngoài `tests/fixtures/` & `private/`; hỗ trợ `ORCA_UPLOAD_ONLY=1`. | `tests/test_orca_server.py` kiểm tra mã `403`. |
| **Đa nền tảng** | Chạy mượt trên **Windows (PowerShell)** và **Linux/macOS** (`pathlib.Path`, UTF-8). | Chạy `pytest` và `scripts/run_demo.py` trên cả Windows & Linux. |
| **Không ghi cứng ngưỡng** | 100% ngưỡng & danh sách class đọc từ `configs/qc_config.yaml`. | Unit test thay đổi ngưỡng YAML và kiểm chứng kết quả đổi tương ứng. |

---

## 7. Cấu trúc Repository & Phân chia Hợp đồng 4 Vai trò

### 7.1 Cấu trúc thư mục mã nguồn thực tế
```text
T022/
├── PROJECT_CONTEXT.md              # Ngữ cảnh nhanh & quy tắc kỹ thuật cốt lõi
├── PROJECT_REQUIREMENTS.md         # Tài liệu đặc tả nguồn (File này)
├── PROJECT_REQUIREMENTS.html       # Bản HTML trực quan của đặc tả
├── PRODUCT.md                      # Hồ sơ sản phẩm (Users, Purpose, Operating Context)
├── DESIGN.md                       # Hệ thống thiết kế UI (Cartographic Survey Plate)
├── README.md                       # Hướng dẫn cài đặt, chạy Web App, CLI & Kiểm thử
├── requirements.txt                # Danh sách thư viện Python
├── Dockerfile / render.yaml        # Đóng gói & deploy (ORCA_UPLOAD_ONLY=1)
├── .streamlit/config.toml          # Theme dự phòng cho Streamlit
├── configs/
│   └── qc_config.yaml              # Cấu hình 3 Profile, Color Map & toàn bộ ngưỡng QC
├── src/
│   └── qc_engine/
│       ├── __init__.py
│       ├── models.py               # FrameRecord, AnnotationRecord, ErrorRecord
│       ├── config.py               # Bộ nạp & kiểm tra cấu hình YAML
│       ├── parsers/                # [Người 1 – Data & Parser]
│       │   ├── base.py
│       │   ├── cvat_xml_parser.py  # CVAT XML 1.1 (box, polygon, polyline, RLE mask, meta colors)
│       │   ├── bdd100k_parser.py   # BDD100K det_20 JSON + poly2d Bezier + ins_seg bitmask
│       │   └── normalizer.py       # Chuẩn hóa tọa độ, alias map, ghép cặp ID
│       ├── rules/
│       │   ├── base.py             # Interface chung BaseRule
│       │   ├── taxonomy_rules.py   # [Người 1/2] FR-00: Class chuẩn, Shape, Image spec, Color map
│       │   ├── bbox_rules.py       # [Người 2] FR-01..03: Ngoài ảnh, tọa độ, nhỏ, trùng lặp
│       │   ├── attribute_rules.py  # [Người 2] FR-04: Thuộc tính bắt buộc & chéo truncated
│       │   ├── polygon_rules.py    # [Người 3] FR-05: Shapely polygon, tự cắt, polyline lane
│       │   ├── mask_bbox_rules.py  # [Người 3] FR-06: Mask/Polygon lệch BBox (IoU + delta)
│       │   └── semseg_rules.py     # [Người 3] FR-07: Chồng lấn z_order, hở pixel, trùng instance
│       ├── engine.py               # [Người 4] Bộ điều phối chạy rule & đánh giá Gate
│       ├── reporter.py             # [Người 4] Xuất errors.csv & errors.json + thống kê
│       ├── visualizer.py           # [Người 4] Vẽ overlay OpenCV (headless)
│       └── cli.py                  # [Người 4] Giao diện dòng lệnh 1 bước
├── app/
│   ├── orca_server.py              # [Người 4] FastAPI backend, presets API & path sandboxing
│   ├── web/                        # [Người 4] Auto-QC Web App (index.html, app.js, styles.css)
│   └── streamlit_app.py            # [Người 4] Giao diện Streamlit dự phòng
├── scripts/
│   ├── run_demo.py                 # Khởi chạy Web App 1 lệnh (http://127.0.0.1:8000)
│   └── create_demo_sample.py       # Sinh bộ mẫu demo tích hợp
├── private/
│   └── mentor_test/                # Bộ UAT độc lập 3 Profile (A01–A09) + HUONG_DAN_MENTOR_TEST.md
├── tests/                          # 12 file Pytest (parsers, rules, visualizer, server, UI, E2E, real scenarios)
└── docs/
    ├── DEMO_SCRIPT_4MIN.md         # Kịch bản thuyết trình Demo Day 4 phút
    ├── DEMO_GUIDE.md               # Hướng dẫn demo chi tiết
    ├── UI_CHANGELOG.md             # Ghi chép thay đổi giao diện UI
    └── plans/                      # Kế hoạch triển khai theo từng giai đoạn
```

### 7.2 Phân chia công việc & Hợp đồng giao diện giữa các Vai trò

| Vai trò | Module phụ trách | Đầu vào bắt buộc | Đầu ra cam kết |
| :--- | :--- | :--- | :--- |
| **Người 1 – Data & Parser** | `models.py`, `config.py`, `parsers/*`, chuẩn bị dữ liệu MVP | Ảnh + file annotation (`CVAT XML` / `BDD100K`) + `qc_config.yaml` | `list[FrameRecord]` chuẩn hóa tọa độ, `(W, H)`, `frame_id`/`annotation_id`, rời rạc hóa Bezier, dịch offset CVAT mask |
| **Người 2 – BBox QC** | `taxonomy_rules.py`, `bbox_rules.py`, `attribute_rules.py` | `FrameRecord` + `QCConfig` | `list[ErrorRecord]` cho Taxonomy, Shape, BBox ngoài ảnh/nhỏ/trùng lặp, thiếu thuộc tính & chéo `truncated` |
| **Người 3 – Segmentation QC** | `polygon_rules.py`, `mask_bbox_rules.py`, `semseg_rules.py` | `FrameRecord` + `QCConfig` | `list[ErrorRecord]` cho Polygon tự cắt/ngoài ảnh, Polyline, Mask lệch BBox, SemSeg `z_order` & hở pixel |
| **Người 4 – UI & Integration** | `engine.py`, `reporter.py`, `visualizer.py`, `cli.py`, `app/orca_server.py`, `app/web/` | `list[FrameRecord]` + các rule + `QCConfig` | CLI 1 lệnh, báo cáo CSV/JSON tái lập 100%, Auto-QC Web App theo `DESIGN.md`, 1-click presets & sandbox |
| **Cả nhóm – Testing & Pilot** | `tests/*`, `private/mentor_test/`, Pilot & Demo Day | Mẫu sạch + bộ UAT độc lập + QC Engine | `Pytest` xanh 100%, UAT Mentor (`T022-UAT-001`), số liệu Pilot chống thiên lệch & Demo 4 phút |

---

## 8. Chiến lược Kiểm thử Lỗi giả lập & Đánh giá Pilot

### 8.1 Ma trận Ca dương & Ca âm khó

| Nhóm Quy tắc | Ca dương — Lỗi bắt buộc phát hiện | Ca âm khó — Nhãn hợp lệ (KHÔNG báo nhầm) |
| :--- | :--- | :--- |
| **Taxonomy & Shape** | Class `person` trong Profile A (`pedestrian`); `car` vẽ bằng `polygon`; `building` sai màu `#999999` | Đủ 20 class đúng shape ở Profile A; đủ 19 class đúng màu ở Profile B |
| **BBox Biên & Tọa độ** | `x_min = -15`; `x_max = 1315 > 1280`; đảo `x_min > x_max`; tọa độ `NaN` | Box chạm đúng mép `(0, 0, W, H)`; lệch sub-pixel `<= 1.0 px` (chỉ WARNING) |
| **BBox Quá nhỏ** | Box nhiễu `2.0 × 1.5 px` (`ERROR`); box `car` `5 × 5 px` (`WARNING`) | `traffic light` `6 × 10 px` hợp lệ theo ngưỡng riêng class |
| **BBox Trùng lặp** | Copy-paste box `car` (`IoU > 0.90`, `occluded=0`); trùng `track_id` cùng frame | 2 xe chồng lấn có `occluded=1` & khác `z_order` (hạ xuống `WARNING`); `rider` chồng trên `motorcycle` |
| **Thuộc tính & `truncated`** | Thiếu `occluded`; `weather="stormy"`; `traffic light` thiếu `trafficLightColor`; `bus` chạm mép trái `truncated=false` (`WARNING`) | `car` không có `trafficLightColor`; `weather="undefined"` (BDD100K) |
| **Polygon & Polyline** | Polygon hình nơ (bowtie) tự cắt tại `(420, 510)`; `< 3` đỉnh; vượt biên; Polyline `< 2` đỉnh | Polygon chữ L lõm hợp lệ; Polygon có lỗ hợp lệ; Polyline `lane/single white` hở; Bezier `'C'` BDD100K |
| **Mask ↔ BBox & SemSeg** | Mask lệch BBox `30 px`; vật lớn `200×200` `IoU ~ 0.92` lệch cạnh `16 px`; `road` & `sidewalk` đè nhau cùng `z=0` (`>25 px²`); hở pixel `>5%` | Mask khít BBox; vật nhỏ `20×20` lệch `1 px` (bỏ qua); `<mask>` `car` ở `z=1` đè lên `road` ở `z=0` (`respect_z_order=true`) |

### 8.2 Chỉ số đánh giá Pilot & Quy trình đo chống thiên lệch
- **Tách tập bắt buộc:** Tách riêng **Tập hiệu chỉnh (Calibration Set)** dùng để tinh chỉnh ngưỡng và **Tập đo mù (Blind Test Set)** (`MANIFEST.csv` do thành viên không tham gia chỉnh ngưỡng giữ). Kết hợp bộ UAT độc lập 3 Profile tại [private/mentor_test/HUONG_DAN_MENTOR_TEST.md](./private/mentor_test/HUONG_DAN_MENTOR_TEST.md).

| # | Chỉ số Pilot | Cách đo chống thiên lệch | Mục tiêu MVP |
| :---: | :--- | :--- | :--- |
| **1** | **Recall (Lỗi quy tắc & hình học)** | $\text{TP} / (\text{TP} + \text{FN})$ trên tập chèn mù, tách khỏi tập chỉnh ngưỡng; báo riêng từng `error_type` | `≥ 95%` |
| **2** | **Precision** | $\text{TP} / (\text{TP} + \text{FP})$; báo thêm số báo giả (FP) trên ca âm khó và trên job thật chưa chèn lỗi | `≥ 90%` (`ERROR`), `≥ 80%` (gồm `WARNING`) |
| **3** | **Thời gian QC** | Bấm giờ cùng một lô, **2 lượt chéo người** (thủ công vs. Auto-QC + duyệt lỗi lọc sẵn) | Giảm `≥ 5 lần` |
| **4** | **Số vòng bị trả lại (`rejected`) / job** | Lấy baseline thực tế từ các job tuần trước của nhóm trên CVAT `cohort-5a`; so sánh sau khi áp dụng Auto-QC trước *Finish the job* | Giảm rõ rệt |
| **5** | **Độ phủ lỗi thật (Real Defect Coverage)** | Tỷ lệ `%` trong tổng số Issue mà Reviewer đã mở thật trên CVAT `cohort-5a` mà Auto-QC bắt được trước | Báo cáo minh bạch để trả lời câu hỏi về giới hạn Rule-Based |
| **6** | **Tốc độ xử lý** | Thời gian chạy thực tế trên CPU laptop thường, hiển thị trực tiếp trên thanh KPI lúc demo | `100 ảnh < 10 giây` |

---

## 9. Kế hoạch triển khai 03 Tuần & Kịch bản Demo 4 phút

### 9.1 Tuần 1 — Luồng chủ lực E2E & UI tối giản
- Chốt `models.py`, `qc_config.yaml`, triển khai Parser `CVAT XML 1.1` + Profile `cvat_bbox_polygon_polyline` + `FR-00..FR-04` + báo cáo CSV/JSON + **UI tối giản ngay cuối Tuần 1** + ghi nhận baseline số vòng `rejected` thật từ CVAT `cohort-5a`.

### 9.2 Tuần 2 — Segmentation, Mask–BBox & Pilot lần đầu
- Triển khai `FR-05..FR-07` (Polygon, Polyline, Semantic Seg có `respect_z_order`) + Parser `BDD100K` (`10K ins_seg` + `det_20`) cho `FR-06` + tách tập chỉnh ngưỡng & tập đo mù + **chạy Pilot nhỏ lần 1 ngay cuối Tuần 2 trên job thật**.

### 9.3 Tuần 3 — Hoàn thiện Web App, UAT Mentor & Pilot đầy đủ
- Hoàn thiện **Auto-QC Web App** theo [DESIGN.md](./DESIGN.md), luồng `Warning Sign-off` (`HOLD → RELEASE`), 1-click Presets, Path Sandboxing, bộ UAT độc lập (`private/mentor_test/`), Pilot đầy đủ và diễn tập Demo Day. *(Các hạng mục P2 như `COCO 1.0` và backend `FR-11` cân nhắc theo quỹ thời gian.)*

### 9.4 Kịch bản Demo 4 phút & 3 Điều cần tránh
Chi tiết lời thoại xem tại [docs/DEMO_SCRIPT_4MIN.md](./docs/DEMO_SCRIPT_4MIN.md):
- **`0:00 – 0:30` (30 giây):** Một job thật của nhóm trên CVAT `cohort-5a` bị `rejected` vì lỗi kỹ thuật gì, tốn bao lâu.
- **`0:30 – 2:30` (2 phút):** Mở **Auto-QC Web App** (`python scripts/run_demo.py`) → chọn Preset 1 chạm → Gate báo `REWORK` → bấm lỗi xem overlay, dấu `+` đỏ & repair preview (Read-Only), copy Issue payload, duyệt `WARNING` → chứng minh thêm Profile B (`z_order`) & Profile C (`10K ins_seg`).
- **`2:30 – 3:30` (1 phút):** Bảng số liệu Pilot (Recall, Precision, Thời gian QC, Số vòng `rejected`) và chỉ số **Độ phủ lỗi thật**.
- **`3:30 – 4:00` (30 giây):** Giới hạn hiện tại (*"máy kiểm quy tắc, người kiểm ý nghĩa"*) và hướng phát triển sau MVP (lớp model pre-check phát hiện sót vật thể / sai class, đẩy CVAT Issue qua API).

**3 điều tuyệt đối tránh:** (1) Dàn trải làm đều mọi thứ khiến không luồng nào trọn vẹn; (2) Cho phép công cụ ghi đè dữ liệu gốc hoặc upload annotation lên CVAT; (3) Tuyên bố bắt được lỗi ngữ nghĩa.

---

## 10. Quản trị Rủi ro & Phương án Dự phòng

| Mã | Rủi ro | Mức độ | Biện pháp kiểm soát & Dự phòng |
| :--- | :--- | :---: | :--- |
| **R1** | BDD100K `100K det_20` không có instance mask; CVAT Task 2 không có BBox đi kèm | Cao | Dùng `10K ins_seg` + `det_20` cho luật `FR-06` (`MASK_BBOX_MISALIGNED`); nêu rõ ranh giới dữ liệu khi trình bày. |
| **R2** | Lệch tên class giữa BDD100K (`person`/`motor`/`bike`), Task 1 (`pedestrian`/`traffic light`) và Task 2 (`person`/`traffic_light`) | Cao | Tách 3 Profile trong `configs/qc_config.yaml` cho Taxonomy; chỉ dùng `class_alias_map` khi đối chiếu chéo. |
| **R3** | Báo giả (FP) cao ở lỗi trùng lặp BBox trên đường phố đông xe | Cao | Dùng tổ hợp `IoU` + `d_norm` + `r_area` + `occluded`/`z_order`/`track_id` và hiệu chỉnh trên Calibration Set. |
| **R4** | Lệch tọa độ khi đọc CVAT XML `<mask>` RLE hoặc đường cong Bezier `'C'` BDD100K | Trung bình | Cộng dịch `(+left, +top)` tại Parser; rời rạc hóa Bezier trước Shapely; có unit test & ca UAT riêng (`TC-B01`, `TC-C01`). |
| **R5** | Shapely `buffer(0)` xóa cánh bowtie hoặc `make_valid` crash khi gặp `NaN` | Trung bình | Lọc `NaN`/`Inf` và `< 3` đỉnh trước; chỉ đo diện tích sau `make_valid(method="structure", keep_collapsed=False)`. |
| **R6** | Sa đà làm đẹp giao diện làm chậm tiến độ lõi QC Engine | Trung bình | Khóa ổn định lõi `qc_engine` & bộ test trước; tách rõ `PRODUCT.md` & `DESIGN.md`. |
| **R7** | Chỉnh ngưỡng và đo Pilot trên cùng một tập gây Recall/Precision đẹp giả | Cao | Tách **Calibration Set** và **Blind Test Set**; người giữ `MANIFEST.csv` độc lập. |
| **R8** | Báo giả hàng loạt ở `SEMSEG_CLASS_OVERLAP` do polygon CVAT vẽ đè nhau theo lớp | Cao | Bật `respect_z_order: true` để rasterize theo `z_order` trước khi kiểm tra chồng lấn (`TC-B01`). |
| **R9** | Giao diện Web bị giật hoặc lộ file hệ thống khi demo từ xa | Cao | Dùng FastAPI backend cache phiên (`_SESSION_CACHE`), vẽ overlay on-demand từng frame, áp **Path Sandboxing** (`403`) & `ORCA_UPLOAD_ONLY=1`. |
| **R10** | Ground truth Pilot do nhóm tự soi tay bị thiên lệch theo rule | Trung bình | Lấy thêm Issue thật mà Reviewer đã mở trên CVAT `cohort-5a` làm nguồn đối chiếu độc lập. |
| **R11** | Bị hỏi *"Rule-based không bắt được sai class, sót vật thể"* hoặc trễ Pilot ở ngày 13–14 | Cao | Báo cáo minh bạch **Độ phủ lỗi thật** trên tổng Issue CVAT, nêu lớp model đối chiếu ở hướng sau MVP, và chạy Pilot nhỏ từ cuối Tuần 2. |

---

## 11. Công nghệ & Thư viện (`requirements.txt`)

| Thư viện | Vai trò trong dự án | Phiên bản tối thiểu | Mức độ |
| :--- | :--- | :---: | :---: |
| `python` | Ngôn ngữ lập trình chính | `>= 3.10` | Bắt buộc |
| `numpy` | Xử lý mảng tọa độ, tính IoU, thao tác mask nhị phân | `>= 1.26` | Bắt buộc |
| `opencv-python-headless` | Đọc ảnh, xử lý mask, vẽ overlay lỗi | `>= 4.9` | Bắt buộc |
| `shapely` | Kiểm tra Polygon hợp lệ, tự giao cắt (`explain_validity`, `make_valid`) | `>= 2.1` | Bắt buộc |
| `pillow` | Giải mã an toàn bitmask RGBA PNG & đọc kích thước ảnh | `>= 10.0` | Bắt buộc |
| `pandas` | Tổng hợp bảng thống kê, lọc lỗi và xuất CSV/JSON | `>= 2.2` | Bắt buộc |
| `pyyaml` | Nạp và kiểm tra cấu hình `configs/qc_config.yaml` | `>= 6.0` | Bắt buộc |
| `fastapi` & `uvicorn` | Backend REST API & server cục bộ cho **Auto-QC Web App** (`app/orca_server.py`) | `>= 0.110` / `>= 0.30` | Bắt buộc |
| `python-multipart` | Hỗ trợ upload file annotation/ZIP qua FastAPI | `>= 0.0.9` | Bắt buộc |
| `httpx` | Kiểm thử API FastAPI trong `pytest` | `>= 0.27` | Bắt buộc |
| `streamlit` | Giao diện Web Demo dự phòng (`app/streamlit_app.py`) | `>= 1.35` | Tùy chọn |
| `pytest` | Kiểm thử đơn vị, lỗi giả lập, API và E2E | `>= 8.0` | Bắt buộc |


## Current deployment note

The current production path is FastAPI `app/orca_server.py` serving `app/web/`, configured by `render.yaml`. The former Streamlit fallback and Dockerfile are no longer part of the deployment.
