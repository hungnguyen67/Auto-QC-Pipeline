from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Any

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord


def empty_location() -> dict[str, Any]:
    """Return a default empty error location payload."""
    return {"bbox": None, "mask_bbox": None, "point": None}


def annotation_location(ann: AnnotationRecord) -> dict[str, Any]:
    """Build a standard error location payload from an annotation's geometry."""
    if ann.bbox is not None:
        coords = (ann.bbox.x_min, ann.bbox.y_min, ann.bbox.x_max, ann.bbox.y_max)
        if not all(math.isfinite(c) for c in coords):
            return empty_location()
        return {
            "bbox": list(coords),
            "mask_bbox": None,
            "point": None,
        }
    if ann.polygons and ann.polygons[0].exterior:
        first_pt = ann.polygons[0].exterior[0]
        if not (math.isfinite(first_pt[0]) and math.isfinite(first_pt[1])):
            return empty_location()
        return {
            "bbox": None,
            "mask_bbox": None,
            "point": [first_pt[0], first_pt[1]],
        }
    return empty_location()


class BaseRule(ABC):
    """Abstract base class for AutoQC validation rules."""

    rule_id: str

    @abstractmethod
    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Evaluate the rule against a single normalized frame."""
        raise NotImplementedError
