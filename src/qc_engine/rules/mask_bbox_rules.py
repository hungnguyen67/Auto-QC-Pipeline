from __future__ import annotations

import math
from collections import defaultdict
from typing import Optional

import numpy as np
import shapely
from shapely.geometry import Polygon as ShapelyPolygon
from shapely.geometry.base import BaseGeometry

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, BBox, ErrorRecord, FrameRecord
from qc_engine.rules.base import BaseRule


def _is_valid_finite_bbox(bbox: Optional[BBox]) -> bool:
    """Return True if bbox is present, all coordinates are finite, and dimensions are positive."""
    if bbox is None:
        return False
    coords = (bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max)
    return (
        all(math.isfinite(c) for c in coords)
        and bbox.x_min < bbox.x_max
        and bbox.y_min < bbox.y_max
    )


def _is_finite_ring(ring: list[tuple[float, float]]) -> bool:
    """Return True if a polygon ring has at least 3 finite (x, y) vertices."""
    return len(ring) >= 3 and all(
        math.isfinite(pt[0]) and math.isfinite(pt[1]) for pt in ring
    )


def _collect_pairs(
    annotations: list[AnnotationRecord],
) -> list[tuple[AnnotationRecord, list[AnnotationRecord]]]:
    """Identify (bbox_ann, geom_anns) pairs within a single frame."""
    geom_by_group: dict[str, list[AnnotationRecord]] = defaultdict(list)
    for ann in annotations:
        if ann.group_id and ann.shape_type in ("polygon", "mask"):
            geom_by_group[ann.group_id].append(ann)

    pairs: list[tuple[AnnotationRecord, list[AnnotationRecord]]] = []
    for ann in annotations:
        if not _is_valid_finite_bbox(ann.bbox):
            continue
        if ann.mask is not None or ann.polygons:
            pairs.append((ann, [ann]))
        elif ann.shape_type == "bbox" and ann.group_id:
            grouped = [g for g in geom_by_group.get(ann.group_id, ()) if g is not ann]
            if grouped:
                pairs.append((ann, grouped))
    return pairs


def _compute_mask_union_bbox(geom_anns: list[AnnotationRecord]) -> Optional[BBox]:
    """Compute union bounding box across all non-empty MaskGeometry fragments."""
    bounds: Optional[list[float]] = None
    for ann in geom_anns:
        if ann.mask is None or ann.mask.mask is None or ann.mask.mask.ndim != 2:
            continue
        ys, xs = np.where(ann.mask.mask > 0)
        if xs.size == 0:
            continue
        ox, oy = ann.mask.origin_xy
        x1 = float(xs.min() + ox)
        y1 = float(ys.min() + oy)
        x2 = float(xs.max() + 1 + ox)
        y2 = float(ys.max() + 1 + oy)
        if bounds is None:
            bounds = [x1, y1, x2, y2]
        else:
            bounds[0] = min(bounds[0], x1)
            bounds[1] = min(bounds[1], y1)
            bounds[2] = max(bounds[2], x2)
            bounds[3] = max(bounds[3], y2)
    return BBox(*bounds) if bounds is not None else None


def _compute_polygon_union_bbox(geom_anns: list[AnnotationRecord]) -> Optional[BBox]:
    """Repair and merge valid finite polygon fragments, returning their union bounding box."""
    geoms: list[BaseGeometry] = []
    for ann in geom_anns:
        for poly in ann.polygons:
            if not _is_finite_ring(poly.exterior):
                continue
            holes = [h for h in poly.holes if _is_finite_ring(h)]
            geom: BaseGeometry = ShapelyPolygon(poly.exterior, holes)
            if not geom.is_valid:
                geom = shapely.make_valid(geom, method="structure", keep_collapsed=False)
            if not geom.is_empty:
                geoms.append(geom)

    if not geoms:
        return None
    merged = shapely.unary_union(geoms)
    if merged.is_empty:
        return None
    minx, miny, maxx, maxy = merged.bounds
    return BBox(float(minx), float(miny), float(maxx), float(maxy))


def _compute_combined_mask_bbox(geom_anns: list[AnnotationRecord]) -> Optional[BBox]:
    """Return the combined union bounding box across mask and polygon fragments."""
    mask_box = _compute_mask_union_bbox(geom_anns)
    poly_box = _compute_polygon_union_bbox(geom_anns)
    if mask_box is None:
        return poly_box
    if poly_box is None:
        return mask_box
    return BBox(
        min(mask_box.x_min, poly_box.x_min),
        min(mask_box.y_min, poly_box.y_min),
        max(mask_box.x_max, poly_box.x_max),
        max(mask_box.y_max, poly_box.y_max),
    )


def _bbox_iou_and_edge_delta(b: BBox, mb: BBox) -> tuple[float, float]:
    """Compute axis-aligned IoU and maximum edge delta (in pixels) between two boxes."""
    inter_w = max(0.0, min(b.x_max, mb.x_max) - max(b.x_min, mb.x_min))
    inter_h = max(0.0, min(b.y_max, mb.y_max) - max(b.y_min, mb.y_min))
    inter_area = inter_w * inter_h
    union_area = b.area + mb.area - inter_area
    iou = inter_area / union_area if union_area > 0.0 else 0.0
    delta_max = max(
        abs(mb.x_min - b.x_min),
        abs(mb.y_min - b.y_min),
        abs(mb.x_max - b.x_max),
        abs(mb.y_max - b.y_max),
    )
    return iou, delta_max


class MaskBBoxRule(BaseRule):
    """FR-06: Validate alignment between bounding boxes and paired masks/polygons."""

    rule_id = "mask_bbox_alignment"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Evaluate mask/polygon to bbox alignment for all paired annotations in a frame."""
        rule_cfg = config.get_rule("mask_bbox_alignment")
        if not rule_cfg.get("enabled", True):
            return []

        pairs = _collect_pairs(frame.annotations)
        if not pairs:
            return []

        iou_error_threshold = float(rule_cfg.get("iou_error_threshold", 0.70))
        iou_warning_threshold = float(rule_cfg.get("iou_warning_threshold", 0.85))
        max_edge_delta_px_error = float(rule_cfg.get("max_edge_delta_px_error", 12.0))
        max_edge_delta_px_warn = float(rule_cfg.get("max_edge_delta_px_warn", 5.0))
        small_object_area_px2 = float(rule_cfg.get("small_object_area_px2", 1024.0))
        small_object_min_delta_px = float(rule_cfg.get("small_object_min_delta_px", 3.0))

        errors: list[ErrorRecord] = []
        for bbox_ann, geom_anns in pairs:
            b = bbox_ann.bbox
            assert b is not None
            b_coords = [b.x_min, b.y_min, b.x_max, b.y_max]

            mb = _compute_combined_mask_bbox(geom_anns)
            if mb is None:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=bbox_ann.annotation_id,
                        class_name=bbox_ann.class_name,
                        error_type="MASK_EMPTY",
                        severity="ERROR",
                        message=(
                            f"Annotation {bbox_ann.annotation_id!r} has a bounding box "
                            "but its paired mask/polygon geometry is empty."
                        ),
                        location={"bbox": b_coords, "mask_bbox": None, "point": None},
                        qc_category="Geometry",
                        guideline_ref="FR-06: Mask Empty",
                        cvat_issue_type=None,
                    )
                )
                continue

            iou, delta_max = _bbox_iou_and_edge_delta(b, mb)
            severity: Optional[str] = None
            if b.area <= small_object_area_px2:
                if iou < iou_error_threshold and delta_max > small_object_min_delta_px:
                    severity = "ERROR"
                elif iou < iou_warning_threshold and delta_max > small_object_min_delta_px:
                    severity = "WARNING"
            else:
                if iou < iou_error_threshold or delta_max > max_edge_delta_px_error:
                    severity = "ERROR"
                elif iou < iou_warning_threshold or delta_max > max_edge_delta_px_warn:
                    severity = "WARNING"

            if severity is None:
                continue

            errors.append(
                ErrorRecord(
                    frame_id=frame.frame_id,
                    annotation_id=bbox_ann.annotation_id,
                    class_name=bbox_ann.class_name,
                    error_type="MASK_BBOX_MISALIGNED",
                    severity=severity,  # type: ignore[arg-type]
                    message=(
                        f"Mask/polygon bounds diverge from bbox for {bbox_ann.annotation_id!r} "
                        f"(IoU={iou:.4f}, max_edge_delta={delta_max:.2f}px)."
                    ),
                    location={
                        "bbox": b_coords,
                        "mask_bbox": [mb.x_min, mb.y_min, mb.x_max, mb.y_max],
                        "point": None,
                    },
                    qc_category="Geometry",
                    guideline_ref="FR-06: Mask-BBox Alignment",
                    cvat_issue_type="UNCERTAIN_BOUNDARY",
                    metrics={
                        "iou": round(iou, 4),
                        "max_edge_delta_px": round(delta_max, 2),
                    },
                )
            )

        return errors
