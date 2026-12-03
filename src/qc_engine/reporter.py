from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from qc_engine.engine import QCRunResult
from qc_engine.models import ErrorRecord

CSV_COLUMNS: list[str] = [
    "frame_id",
    "annotation_id",
    "related_annotation_id",
    "class_name",
    "error_type",
    "severity",
    "qc_category",
    "cvat_issue_type",
    "guideline_ref",
    "message",
    "loc_x_min",
    "loc_y_min",
    "loc_x_max",
    "loc_y_max",
    "loc_point_x",
    "loc_point_y",
    "metrics_json",
]


def _sanitize_json_value(value: Any) -> Any:
    """Recursively replace non-finite floats (NaN, Inf, -Inf) with None for RFC-8259 JSON."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json_value(v) for v in value]
    return value


def _to_finite_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _extract_bbox_coords(
    location: dict[str, Any],
) -> tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
    bbox = location.get("bbox")
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        coords = tuple(_to_finite_float(v) for v in bbox)
        if all(c is not None for c in coords):
            return coords  # type: ignore[return-value]
    return (None, None, None, None)


def _extract_point_coords(
    location: dict[str, Any],
) -> tuple[Optional[float], Optional[float]]:
    point = location.get("point")
    if isinstance(point, (list, tuple)) and len(point) == 2:
        coords = (_to_finite_float(point[0]), _to_finite_float(point[1]))
        if coords[0] is not None and coords[1] is not None:
            return coords
    return (None, None)


def _error_to_csv_row(err: ErrorRecord) -> dict[str, Any]:
    loc_x_min, loc_y_min, loc_x_max, loc_y_max = _extract_bbox_coords(err.location)
    loc_point_x, loc_point_y = _extract_point_coords(err.location)
    sanitized_metrics = _sanitize_json_value(err.metrics)
    return {
        "frame_id": err.frame_id,
        "annotation_id": err.annotation_id,
        "related_annotation_id": err.related_annotation_id,
        "class_name": err.class_name,
        "error_type": err.error_type,
        "severity": err.severity,
        "qc_category": err.qc_category,
        "cvat_issue_type": err.cvat_issue_type,
        "guideline_ref": err.guideline_ref,
        "message": err.message,
        "loc_x_min": loc_x_min,
        "loc_y_min": loc_y_min,
        "loc_x_max": loc_x_max,
        "loc_y_max": loc_y_max,
        "loc_point_x": loc_point_x,
        "loc_point_y": loc_point_y,
        "metrics_json": json.dumps(
            sanitized_metrics, sort_keys=True, ensure_ascii=False, allow_nan=False
        ),
    }


def _error_to_json_dict(err: ErrorRecord) -> dict[str, Any]:
    return {
        "frame_id": err.frame_id,
        "annotation_id": err.annotation_id,
        "related_annotation_id": err.related_annotation_id,
        "class_name": err.class_name,
        "error_type": err.error_type,
        "severity": err.severity,
        "qc_category": err.qc_category,
        "cvat_issue_type": err.cvat_issue_type,
        "guideline_ref": err.guideline_ref,
        "message": err.message,
        "location": _sanitize_json_value(err.location),
        "metrics": _sanitize_json_value(err.metrics),
    }


def write_reports(result: QCRunResult, out_dir: Path) -> tuple[Path, Path]:
    """Write deterministic errors.csv (UTF-8-SIG) and errors.json (UTF-8) reports."""
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = out_dir / "errors.csv"
    rows = [_error_to_csv_row(err) for err in result.errors]
    df = pd.DataFrame(rows, columns=CSV_COLUMNS)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig", lineterminator="\n")

    json_path = out_dir / "errors.json"
    generated_at_utc = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    payload = {
        "schema_version": "1.0.0",
        "generated_at_utc": generated_at_utc,
        "profile": result.profile,
        "dataset_format": result.dataset_format,
        "config_sha256": result.config_sha256,
        "summary": _sanitize_json_value(result.summary),
        "errors": [_error_to_json_dict(err) for err in result.errors],
    }
    json_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )

    return (csv_path, json_path)
