"""Core AutoQC data models and configuration loader."""

from qc_engine.config import QCConfig, load_config
from qc_engine.models import (
    AnnotationRecord,
    BBox,
    ErrorRecord,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
    QCCategory,
    Severity,
    ShapeType,
)

__all__ = [
    "AnnotationRecord",
    "BBox",
    "ErrorRecord",
    "FrameRecord",
    "MaskGeometry",
    "PolygonGeometry",
    "QCCategory",
    "QCConfig",
    "Severity",
    "ShapeType",
    "load_config",
]
