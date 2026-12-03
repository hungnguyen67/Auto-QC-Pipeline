from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional

from qc_engine.config import QCConfig
from qc_engine.models import ErrorRecord, FrameRecord
from qc_engine.rules import (
    AttributeRule,
    BaseRule,
    BBoxRule,
    MaskBBoxRule,
    PolygonRule,
    SemSegRule,
    TaxonomyRule,
)

GateDecision = Literal["RELEASE", "HOLD", "REWORK"]


@dataclass
class QCRunResult:
    """Aggregated outcome of a QC engine run including findings and gate status."""

    profile: str
    dataset_format: str
    config_sha256: str
    summary: dict[str, Any]
    errors: list[ErrorRecord]
    gate_decision: GateDecision
    exit_code: int


def load_reviewed_warnings(path: Optional[Path]) -> set[tuple[str, str, str]]:
    """Load reviewed warning keys (frame_id, annotation_id, error_type) from JSON."""
    if path is None or not path.exists():
        return set()

    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict) and isinstance(payload.get("reviewed"), list):
        items = payload["reviewed"]
    else:
        raise ValueError(
            f"Invalid reviewed warnings format in {path}: expected list or {{'reviewed': [...]}}"
        )

    reviewed: set[tuple[str, str, str]] = set()
    for item in items:
        reviewed.add(
            (str(item["frame_id"]), str(item["annotation_id"]), str(item["error_type"]))
        )
    return reviewed


def run_qc(
    frames: list[FrameRecord],
    config: QCConfig,
    profile_name: Optional[str] = None,
    dataset_format: Optional[str] = None,
    rules: Optional[list[BaseRule]] = None,
    reviewed_warnings_path: Optional[Path] = None,
) -> QCRunResult:
    """Execute QC validation rules over normalized frames and compute the gate decision."""
    resolved_profile = (
        profile_name if profile_name is not None else str(config.dataset["profile"])
    )
    config.get_profile(resolved_profile)
    resolved_format = (
        dataset_format
        if dataset_format is not None
        else str(config.dataset.get("format", "cvat_xml"))
    )
    active_rules: list[BaseRule] = (
        rules
        if rules is not None
        else [
            TaxonomyRule(),
            AttributeRule(),
            BBoxRule(),
            MaskBBoxRule(),
            PolygonRule(),
            SemSegRule(),
        ]
    )

    t0 = time.perf_counter()
    errors: list[ErrorRecord] = []

    for frame in frames:
        for rule in active_rules:
            try:
                errors.extend(rule.evaluate(frame, config, resolved_profile))
            except Exception as exc:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id="FRAME",
                        class_name="FRAME",
                        error_type="RULE_EXECUTION_ERROR",
                        severity="ERROR",
                        message=str(exc),
                        location={"bbox": None, "mask_bbox": None, "point": None},
                        qc_category="Consistency",
                    )
                )

    errors.sort(key=lambda e: (e.frame_id, e.annotation_id, e.error_type, e.message))

    reviewed_keys = load_reviewed_warnings(reviewed_warnings_path)

    total_frames = len(frames)
    total_annotations = sum(len(f.annotations) for f in frames)
    frames_with_errors = len({e.frame_id for e in errors})
    total_findings = len(errors)
    error_count = sum(1 for e in errors if e.severity == "ERROR")
    warning_count = sum(1 for e in errors if e.severity == "WARNING")
    unreviewed_warning_count = sum(
        1
        for e in errors
        if e.severity == "WARNING"
        and (e.frame_id, e.annotation_id, e.error_type) not in reviewed_keys
    )

    raw_counts: dict[str, int] = {}
    for err in errors:
        raw_counts[err.error_type] = raw_counts.get(err.error_type, 0) + 1
    by_error_type = {key: raw_counts[key] for key in sorted(raw_counts)}

    warn_ratio_hold = float(config.gate.get("warn_ratio_hold", 0.10))
    unreviewed_warning_frames = len(
        {
            e.frame_id
            for e in errors
            if e.severity == "WARNING"
            and (e.frame_id, e.annotation_id, e.error_type) not in reviewed_keys
        }
    )
    unreviewed_warn_ratio = unreviewed_warning_frames / max(1, total_frames)

    if error_count > 0:
        gate_decision: GateDecision = "REWORK"
        exit_code = 20
    elif unreviewed_warn_ratio >= warn_ratio_hold:
        gate_decision = "HOLD"
        exit_code = 10
    else:
        gate_decision = "RELEASE"
        exit_code = 0

    execution_time_sec = round(time.perf_counter() - t0, 6)

    summary: dict[str, Any] = {
        "total_frames": total_frames,
        "total_annotations": total_annotations,
        "frames_with_errors": frames_with_errors,
        "total_findings": total_findings,
        "error_count": error_count,
        "warning_count": warning_count,
        "unreviewed_warning_count": unreviewed_warning_count,
        "by_error_type": by_error_type,
        "execution_time_sec": execution_time_sec,
        "gate_decision": gate_decision,
    }

    return QCRunResult(
        profile=resolved_profile,
        dataset_format=resolved_format,
        config_sha256=config.config_sha256,
        summary=summary,
        errors=errors,
        gate_decision=gate_decision,
        exit_code=exit_code,
    )
