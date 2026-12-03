"""Core AutoQC data models, configuration loader, engine, and reporter."""

from qc_engine.config import QCConfig, load_config
from qc_engine.engine import QCRunResult, run_qc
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
from qc_engine.reporter import write_reports

__all__ = [
    "AnnotationRecord",
    "BBox",
    "ErrorRecord",
    "FrameRecord",
    "MaskGeometry",
    "PolygonGeometry",
    "QCCategory",
    "QCConfig",
    "QCRunResult",
    "Severity",
    "ShapeType",
    "load_config",
    "run_qc",
    "write_reports",
]
