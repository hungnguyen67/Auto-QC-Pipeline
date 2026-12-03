from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Optional

import cv2
import numpy as np

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord
from qc_engine.rules.base import BaseRule, annotation_location, empty_location


def _rasterize_polygon(ann: AnnotationRecord, h: int, w: int) -> Optional[np.ndarray]:
    """Rasterize an annotation's polygon exteriors onto an (h, w) boolean mask."""
    if not ann.polygons:
        return None
    canvas = np.zeros((h, w), dtype=np.uint8)
    for poly in ann.polygons:
        pts = [
            (x, y)
            for x, y in poly.exterior
            if math.isfinite(x) and math.isfinite(y)
        ]
        if len(pts) >= 3:
            arr = np.round(np.array(pts, dtype=np.float64)).astype(np.int32)
            cv2.fillPoly(canvas, [arr], 1)
    if not np.any(canvas):
        return None
    return canvas > 0


def _rasterize_mask(ann: AnnotationRecord, h: int, w: int) -> Optional[np.ndarray]:
    """Place a cropped raster mask at origin_xy clipped safely to [0, w) x [0, h)."""
    if ann.mask is None or ann.mask.mask is None:
        return None
    raw_mask = ann.mask.mask
    if raw_mask.ndim != 2 or raw_mask.shape[0] == 0 or raw_mask.shape[1] == 0:
        return None

    mh, mw = raw_mask.shape
    left, top = int(ann.mask.origin_xy[0]), int(ann.mask.origin_xy[1])

    dst_x0 = max(0, left)
    dst_y0 = max(0, top)
    dst_x1 = min(w, left + mw)
    dst_y1 = min(h, top + mh)
    if dst_x0 >= dst_x1 or dst_y0 >= dst_y1:
        return None

    src_x0 = dst_x0 - left
    src_y0 = dst_y0 - top
    src_x1 = dst_x1 - left
    src_y1 = dst_y1 - top

    canvas = np.zeros((h, w), dtype=bool)
    canvas[dst_y0:dst_y1, dst_x0:dst_x1] = raw_mask[src_y0:src_y1, src_x0:src_x1] > 0
    if not np.any(canvas):
        return None
    return canvas


def _rasterize_annotation(ann: AnnotationRecord, h: int, w: int) -> Optional[np.ndarray]:
    """Rasterize a polygon or mask annotation onto an (h, w) boolean mask."""
    if ann.shape_type == "polygon":
        return _rasterize_polygon(ann, h, w)
    if ann.shape_type == "mask":
        return _rasterize_mask(ann, h, w)
    return None


class SemSegRule(BaseRule):
    """FR-07 & COLOR_MAP_MISMATCH: Validate semantic segmentation color map, overlaps, and coverage."""

    rule_id = "semseg"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Evaluate semantic segmentation QC rules on a single normalized frame."""
        profile = config.get_profile(profile_name)
        seg_cfg = config.get_rule("semantic_seg_rules")
        color_map_hex = profile.get("color_map_hex")

        if not seg_cfg.get("enabled", True) or not color_map_hex:
            return []

        respect_z_order = bool(seg_cfg.get("respect_z_order", True))
        overlap_area_error_px2 = float(seg_cfg.get("overlap_area_error_px2", 25.0))
        unlabeled_ratio_warning = float(seg_cfg.get("unlabeled_ratio_warning", 0.05))
        check_color_map = bool(seg_cfg.get("check_color_map", True))

        errors: list[ErrorRecord] = []

        if check_color_map:
            self._check_color_map(frame, color_map_hex, errors)

        h, w = frame.height, frame.width
        if w <= 0 or h <= 0:
            return errors

        rasterized: list[tuple[AnnotationRecord, np.ndarray]] = []
        for ann in frame.annotations:
            mask = _rasterize_annotation(ann, h, w)
            if mask is not None:
                rasterized.append((ann, mask))

        self._check_overlaps(
            frame,
            rasterized,
            respect_z_order,
            overlap_area_error_px2,
            errors,
        )
        self._check_unlabeled_gaps(
            frame,
            rasterized,
            h,
            w,
            unlabeled_ratio_warning,
            errors,
        )

        return errors

    def _check_color_map(
        self,
        frame: FrameRecord,
        color_map_hex: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        for ann in frame.annotations:
            if ann.color_hex is None or ann.class_name not in color_map_hex:
                continue
            expected_raw = color_map_hex[ann.class_name]
            if ann.color_hex.strip().upper() != str(expected_raw).strip().upper():
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="COLOR_MAP_MISMATCH",
                        severity="WARNING",
                        message=(
                            f"Color {ann.color_hex!r} for class {ann.class_name!r} "
                            f"does not match expected {expected_raw!r}"
                        ),
                        location=annotation_location(ann),
                        qc_category="Taxonomy",
                        guideline_ref="Semantic Seg V1: Color Map",
                        cvat_issue_type=None,
                        metrics={
                            "actual_color_hex": ann.color_hex,
                            "expected_color_hex": expected_raw,
                        },
                    )
                )

    def _check_overlaps(
        self,
        frame: FrameRecord,
        rasterized: list[tuple[AnnotationRecord, np.ndarray]],
        respect_z_order: bool,
        overlap_area_error_px2: float,
        errors: list[ErrorRecord],
    ) -> None:
        if respect_z_order:
            layers: dict[int, list[tuple[AnnotationRecord, np.ndarray]]] = defaultdict(list)
            for ann, mask in rasterized:
                z = ann.z_order if ann.z_order is not None else 0
                layers[z].append((ann, mask))
            groups = list(layers.values())
        else:
            groups = [rasterized]

        for group in groups:
            n = len(group)
            for i in range(n):
                ann_a, mask_a = group[i]
                for j in range(i + 1, n):
                    ann_b, mask_b = group[j]
                    overlap_px2 = float(np.count_nonzero(mask_a & mask_b))
                    if overlap_px2 <= overlap_area_error_px2:
                        continue

                    if ann_a.class_name != ann_b.class_name:
                        z_val = ann_a.z_order if ann_a.z_order is not None else 0
                        errors.append(
                            ErrorRecord(
                                frame_id=frame.frame_id,
                                annotation_id=ann_a.annotation_id,
                                class_name=ann_a.class_name,
                                error_type="SEMSEG_CLASS_OVERLAP",
                                severity="ERROR",
                                message=(
                                    f"Semantic class overlap of {overlap_px2:.1f} px² between "
                                    f"{ann_a.class_name!r} and {ann_b.class_name!r}"
                                ),
                                location=annotation_location(ann_a),
                                qc_category="Instance_Overlap",
                                guideline_ref="Semantic Seg V1: Không chồng lấn",
                                related_annotation_id=ann_b.annotation_id,
                                cvat_issue_type=None,
                                metrics={
                                    "overlap_area_px2": overlap_px2,
                                    "z_order": z_val,
                                },
                            )
                        )
                    else:
                        errors.append(
                            ErrorRecord(
                                frame_id=frame.frame_id,
                                annotation_id=ann_a.annotation_id,
                                class_name=ann_a.class_name,
                                error_type="INSTANCE_OVERLAP_OR_DUPLICATE",
                                severity="WARNING",
                                message=(
                                    f"Same-class overlap of {overlap_px2:.1f} px² for "
                                    f"class {ann_a.class_name!r}"
                                ),
                                location=annotation_location(ann_a),
                                qc_category="Instance_Overlap",
                                guideline_ref="Semantic Seg V1: Instance Overlap",
                                related_annotation_id=ann_b.annotation_id,
                                cvat_issue_type="UNCERTAIN_BOUNDARY",
                                metrics={
                                    "overlap_area_px2": overlap_px2,
                                },
                            )
                        )

    def _check_unlabeled_gaps(
        self,
        frame: FrameRecord,
        rasterized: list[tuple[AnnotationRecord, np.ndarray]],
        h: int,
        w: int,
        unlabeled_ratio_warning: float,
        errors: list[ErrorRecord],
    ) -> None:
        union_mask = np.zeros((h, w), dtype=bool)
        for _, mask in rasterized:
            union_mask |= mask

        total_px = h * w
        unlabeled_px = total_px - int(np.count_nonzero(union_mask))
        unlabeled_ratio = unlabeled_px / total_px

        if unlabeled_ratio > unlabeled_ratio_warning:
            errors.append(
                ErrorRecord(
                    frame_id=frame.frame_id,
                    annotation_id="FRAME",
                    class_name="FRAME",
                    error_type="SEMSEG_UNLABELED_GAPS",
                    severity="WARNING",
                    message=(
                        f"Frame has {unlabeled_ratio * 100:.2f}% unlabeled pixels "
                        f"({unlabeled_px}/{total_px})"
                    ),
                    location=empty_location(),
                    qc_category="Geometry",
                    guideline_ref="Semantic Seg V1: Không bỏ sót pixel",
                    cvat_issue_type="UNCERTAIN_SCOPE",
                    metrics={
                        "unlabeled_ratio": round(unlabeled_ratio, 4),
                        "unlabeled_pixels": unlabeled_px,
                        "total_pixels": total_px,
                    },
                )
            )
