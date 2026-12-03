from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional

import numpy as np

Severity = Literal["ERROR", "WARNING"]
ShapeType = Literal["bbox", "polygon", "polyline", "mask"]
QCCategory = Literal[
    "Taxonomy",
    "Geometry",
    "Attributes",
    "Instance_Overlap",
    "Consistency",
]


@dataclass(frozen=True)
class BBox:
    """Axis-aligned 2D bounding box in pixel coordinates."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def width(self) -> float:
        """Signed horizontal span (negative when x_max < x_min)."""
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        """Signed vertical span (negative when y_max < y_min)."""
        return self.y_max - self.y_min

    @property
    def area(self) -> float:
        """Non-negative area, clamping inverted dimensions to zero."""
        return max(0.0, self.width) * max(0.0, self.height)


@dataclass
class PolygonGeometry:
    """2D polygon or polyline geometry with optional interior holes."""

    exterior: list[tuple[float, float]]
    holes: list[list[tuple[float, float]]] = field(default_factory=list)
    closed: bool = True
    has_bezier: bool = False


@dataclass
class MaskGeometry:
    """Raster mask geometry with optional crop origin and full-frame size."""

    mask: Optional[np.ndarray] = None
    origin_xy: tuple[int, int] = (0, 0)
    full_size_wh: tuple[int, int] = (0, 0)


@dataclass
class AnnotationRecord:
    """Normalized annotation record independent of source format."""

    frame_id: str
    annotation_id: str
    class_name: str
    shape_type: ShapeType
    bbox: Optional[BBox] = None
    polygons: list[PolygonGeometry] = field(default_factory=list)
    mask: Optional[MaskGeometry] = None
    attributes: dict[str, Any] = field(default_factory=dict)
    track_id: Optional[str] = None
    group_id: Optional[str] = None
    z_order: Optional[int] = None
    color_hex: Optional[str] = None
    source_format: str = "cvat_xml"
    canonical_class_name: Optional[str] = None


@dataclass
class FrameRecord:
    """Normalized frame metadata and its associated annotations."""

    frame_id: str
    image_path: Optional[str]
    width: int
    height: int
    frame_attributes: dict[str, Any] = field(default_factory=dict)
    annotations: list[AnnotationRecord] = field(default_factory=list)
    image_load_error: Optional[str] = None
    actual_size_wh: Optional[tuple[int, int]] = None


@dataclass
class ErrorRecord:
    """Single QC finding emitted by a validation rule."""

    frame_id: str
    annotation_id: str
    class_name: str
    error_type: str
    severity: Severity
    message: str
    location: dict[str, Any]
    qc_category: str = "Geometry"
    guideline_ref: Optional[str] = None
    related_annotation_id: Optional[str] = None
    cvat_issue_type: Optional[str] = None
    metrics: dict[str, Any] = field(default_factory=dict)
