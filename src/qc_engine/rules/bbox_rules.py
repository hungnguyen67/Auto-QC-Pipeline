from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, BBox, ErrorRecord, FrameRecord
from qc_engine.rules.base import BaseRule, annotation_location


def _has_valid_coords(bbox: BBox) -> bool:
    """Return True if all box coordinates are finite and x_min < x_max, y_min < y_max."""
    coords = (bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max)
    return all(math.isfinite(c) for c in coords) and bbox.x_min < bbox.x_max and bbox.y_min < bbox.y_max


def _is_occluded_pair(ann_a: AnnotationRecord, ann_b: AnnotationRecord) -> bool:
    """Return True if either annotation is occluded or they occupy distinct z-order planes."""
    if ann_a.attributes.get("occluded") is True or ann_b.attributes.get("occluded") is True:
        return True
    return ann_a.z_order is not None and ann_b.z_order is not None and ann_a.z_order != ann_b.z_order


def _pair_geometry_metrics(bbox_a: BBox, bbox_b: BBox) -> tuple[float, float, float]:
    """Compute (iou, normalized_center_distance, area_ratio) for two valid bounding boxes."""
    inter_w = max(0.0, min(bbox_a.x_max, bbox_b.x_max) - max(bbox_a.x_min, bbox_b.x_min))
    inter_h = max(0.0, min(bbox_a.y_max, bbox_b.y_max) - max(bbox_a.y_min, bbox_b.y_min))
    inter_area = inter_w * inter_h

    area_a = bbox_a.area
    area_b = bbox_b.area
    union_area = area_a + area_b - inter_area
    iou = inter_area / union_area if union_area > 0.0 else 0.0

    cx_a = 0.5 * (bbox_a.x_min + bbox_a.x_max)
    cy_a = 0.5 * (bbox_a.y_min + bbox_a.y_max)
    cx_b = 0.5 * (bbox_b.x_min + bbox_b.x_max)
    cy_b = 0.5 * (bbox_b.y_min + bbox_b.y_max)
    center_dist = math.hypot(cx_a - cx_b, cy_a - cy_b)

    max_diag = max(math.hypot(bbox_a.width, bbox_a.height), math.hypot(bbox_b.width, bbox_b.height))
    d_norm = center_dist / max_diag if max_diag > 0.0 else 0.0

    max_area = max(area_a, area_b)
    r_area = min(area_a, area_b) / max_area if max_area > 0.0 else 0.0

    return iou, d_norm, r_area


class BBoxRule(BaseRule):
    """FR-01, FR-02, FR-03: Validate bbox coordinates, bounds, size, and same-class duplicates."""

    rule_id = "FR-01..03"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Evaluate all enabled bbox geometry rules on a single normalized frame."""
        errors: list[ErrorRecord] = []
        bbox_anns = [
            ann for ann in frame.annotations if ann.shape_type == "bbox" and ann.bbox is not None
        ]
        if not bbox_anns:
            return errors

        bounds_cfg = config.get_rule("bbox_bounds")
        if bounds_cfg.get("enabled") is True:
            self._evaluate_bounds(frame, bbox_anns, bounds_cfg, errors)

        tiny_cfg = config.get_rule("bbox_tiny")
        if tiny_cfg.get("enabled") is True:
            self._evaluate_tiny(bbox_anns, tiny_cfg, errors)

        dup_cfg = config.get_rule("bbox_duplicate")
        if dup_cfg.get("enabled") is True:
            self._evaluate_duplicates(bbox_anns, dup_cfg, errors)

        return errors

    def _evaluate_bounds(
        self,
        frame: FrameRecord,
        bbox_anns: list[AnnotationRecord],
        bounds_cfg: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        tolerance_px = float(bounds_cfg["tolerance_px"])

        for ann in bbox_anns:
            bbox = ann.bbox
            assert bbox is not None
            location = annotation_location(ann)

            if not _has_valid_coords(bbox):
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="BBOX_INVALID_COORDS",
                        severity="ERROR",
                        message=(
                            f"Invalid bbox coordinates ({bbox.x_min}, {bbox.y_min}, "
                            f"{bbox.x_max}, {bbox.y_max})"
                        ),
                        location=location,
                        qc_category="Geometry",
                        guideline_ref="BBox Coords",
                        cvat_issue_type=None,
                    )
                )
                continue

            overshoot = max(
                0.0,
                -bbox.x_min,
                -bbox.y_min,
                bbox.x_max - frame.width,
                bbox.y_max - frame.height,
            )
            if overshoot <= 0.0:
                continue

            if overshoot > tolerance_px:
                severity = "ERROR"
                cvat_issue_type = None
            else:
                severity = "WARNING"
                cvat_issue_type = "UNCERTAIN_BOUNDARY"

            errors.append(
                ErrorRecord(
                    frame_id=frame.frame_id,
                    annotation_id=ann.annotation_id,
                    class_name=ann.class_name,
                    error_type="BBOX_OUT_OF_BOUNDS",
                    severity=severity,
                    message=f"BBox exceeds frame bounds by {overshoot:.2f} px",
                    location=location,
                    qc_category="Geometry",
                    guideline_ref="BBox Bounds",
                    cvat_issue_type=cvat_issue_type,
                    metrics={"overshoot_px": overshoot},
                )
            )

    def _evaluate_tiny(
        self,
        bbox_anns: list[AnnotationRecord],
        tiny_cfg: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        default_min_w = float(tiny_cfg["min_width_px"])
        default_min_h = float(tiny_cfg["min_height_px"])
        default_min_area = float(tiny_cfg["min_area_px2"])
        hard_noise_px = float(tiny_cfg["hard_noise_px"])
        per_class_overrides: dict[str, dict[str, Any]] = tiny_cfg.get("per_class_overrides", {})

        for ann in bbox_anns:
            bbox = ann.bbox
            assert bbox is not None
            if not _has_valid_coords(bbox):
                continue

            override = per_class_overrides.get(ann.class_name, {})
            min_w = float(override.get("min_width_px", default_min_w))
            min_h = float(override.get("min_height_px", default_min_h))
            min_area = float(override.get("min_area_px2", default_min_area))

            metrics = {"width": bbox.width, "height": bbox.height, "area": bbox.area}
            if bbox.width <= hard_noise_px or bbox.height <= hard_noise_px:
                errors.append(
                    ErrorRecord(
                        frame_id=ann.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="BBOX_TOO_SMALL",
                        severity="ERROR",
                        message=f"BBox size {bbox.width:.1f}x{bbox.height:.1f} px is click noise",
                        location=annotation_location(ann),
                        qc_category="Geometry",
                        guideline_ref="BBox Size",
                        cvat_issue_type=None,
                        metrics=metrics,
                    )
                )
            elif bbox.width < min_w or bbox.height < min_h or bbox.area < min_area:
                errors.append(
                    ErrorRecord(
                        frame_id=ann.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="BBOX_TOO_SMALL",
                        severity="WARNING",
                        message=(
                            f"BBox {bbox.width:.1f}x{bbox.height:.1f} px "
                            f"(area {bbox.area:.1f}) below minimum threshold"
                        ),
                        location=annotation_location(ann),
                        qc_category="Geometry",
                        guideline_ref="BBox Size",
                        cvat_issue_type="LOW_VISIBILITY",
                        metrics=metrics,
                    )
                )

    def _evaluate_duplicates(
        self,
        bbox_anns: list[AnnotationRecord],
        dup_cfg: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        iou_err = float(dup_cfg["iou_error_threshold"])
        iou_warn = float(dup_cfg["iou_warning_threshold"])
        max_center_dist_ratio = float(dup_cfg["max_center_dist_ratio"])
        min_area_ratio = float(dup_cfg["min_area_ratio"])
        ignore_if_distinct_track_id = bool(dup_cfg.get("ignore_if_distinct_track_id", True))
        downgrade_if_occluded = bool(dup_cfg.get("downgrade_if_occluded", True))

        by_class: dict[str, list[AnnotationRecord]] = defaultdict(list)
        for ann in bbox_anns:
            assert ann.bbox is not None
            if _has_valid_coords(ann.bbox):
                by_class[ann.class_name].append(ann)

        for class_anns in by_class.values():
            n = len(class_anns)
            for i in range(n):
                ann_a = class_anns[i]
                assert ann_a.bbox is not None
                for j in range(i + 1, n):
                    ann_b = class_anns[j]
                    assert ann_b.bbox is not None

                    if ann_a.track_id is not None and ann_b.track_id is not None:
                        if ann_a.track_id == ann_b.track_id:
                            errors.append(
                                ErrorRecord(
                                    frame_id=ann_a.frame_id,
                                    annotation_id=ann_a.annotation_id,
                                    class_name=ann_a.class_name,
                                    error_type="DUPLICATE_TRACK_ID_IN_FRAME",
                                    severity="ERROR",
                                    message=(
                                        f"Duplicate track_id {ann_a.track_id!r} in frame "
                                        f"with annotation {ann_b.annotation_id!r}"
                                    ),
                                    location=annotation_location(ann_a),
                                    qc_category="Instance_Overlap",
                                    guideline_ref="Duplicate Track ID",
                                    related_annotation_id=ann_b.annotation_id,
                                    cvat_issue_type=None,
                                )
                            )
                        elif ignore_if_distinct_track_id:
                            continue

                    iou, d_norm, r_area = _pair_geometry_metrics(ann_a.bbox, ann_b.bbox)
                    metrics = {
                        "iou": round(iou, 4),
                        "center_dist_ratio": round(d_norm, 4),
                        "area_ratio": round(r_area, 4),
                    }

                    if (
                        iou >= iou_err
                        and d_norm <= max_center_dist_ratio
                        and r_area >= min_area_ratio
                    ):
                        occluded = downgrade_if_occluded and _is_occluded_pair(ann_a, ann_b)
                        errors.append(
                            ErrorRecord(
                                frame_id=ann_a.frame_id,
                                annotation_id=ann_a.annotation_id,
                                class_name=ann_a.class_name,
                                error_type="BBOX_DUPLICATE_SAME_CLASS",
                                severity="WARNING" if occluded else "ERROR",
                                message=(
                                    f"Duplicate same-class bbox with {ann_b.annotation_id!r} "
                                    f"(IoU={iou:.3f})"
                                ),
                                location=annotation_location(ann_a),
                                qc_category="Instance_Overlap",
                                guideline_ref="Duplicate BBox",
                                related_annotation_id=ann_b.annotation_id,
                                cvat_issue_type="UNCERTAIN_BOUNDARY" if occluded else None,
                                metrics=metrics,
                            )
                        )
                    elif (
                        iou >= iou_warn
                        and d_norm <= 1.5 * max_center_dist_ratio
                        and r_area >= 0.85 * min_area_ratio
                    ):
                        errors.append(
                            ErrorRecord(
                                frame_id=ann_a.frame_id,
                                annotation_id=ann_a.annotation_id,
                                class_name=ann_a.class_name,
                                error_type="BBOX_DUPLICATE_SAME_CLASS",
                                severity="WARNING",
                                message=(
                                    f"Near-duplicate same-class bbox with {ann_b.annotation_id!r} "
                                    f"(IoU={iou:.3f})"
                                ),
                                location=annotation_location(ann_a),
                                qc_category="Instance_Overlap",
                                guideline_ref="Duplicate BBox",
                                related_annotation_id=ann_b.annotation_id,
                                cvat_issue_type="UNCERTAIN_BOUNDARY",
                                metrics=metrics,
                            )
                        )
