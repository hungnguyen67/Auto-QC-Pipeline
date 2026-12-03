from __future__ import annotations

from typing import Any

from qc_engine.config import QCConfig
from qc_engine.models import FrameRecord


def _coerce_bool(value: Any) -> Any:
    """Coerce case-insensitive 'true'/'false' strings to Python bool."""
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered == "true":
            return True
        if lowered == "false":
            return False
    return value


def _normalize_attr_dict(attrs: dict[str, Any]) -> dict[str, Any]:
    """Lowercase all attribute keys and coerce boolean string values."""
    return {str(k).lower(): _coerce_bool(v) for k, v in attrs.items()}


def normalize_frames(frames: list[FrameRecord], config: QCConfig) -> list[FrameRecord]:
    """Normalize frame/annotation attributes and resolve canonical class names."""
    alias_map = config.class_alias_map
    for frame in frames:
        frame.frame_attributes = _normalize_attr_dict(frame.frame_attributes)
        for ann in frame.annotations:
            ann.attributes = _normalize_attr_dict(ann.attributes)
            ann.canonical_class_name = alias_map.get(ann.class_name, ann.class_name)
    return frames
