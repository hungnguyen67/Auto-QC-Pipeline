from __future__ import annotations

import math
import re
from typing import Any

import shapely
from shapely.geometry import GeometryCollection, MultiPolygon
from shapely.geometry import Polygon as ShapelyPolygon
from shapely.geometry.base import BaseGeometry
from shapely.validation import explain_validity

from qc_engine.config import QCConfig
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord, PolygonGeometry
from qc_engine.rules.base import BaseRule, annotation_location, empty_location

_VALIDITY_POINT_RE = re.compile(
    r"\[([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\]"
)


def _is_finite_point(pt: tuple[float, float]) -> bool:
    return math.isfinite(pt[0]) and math.isfinite(pt[1])


def _all_finite(points: list[tuple[float, float]]) -> bool:
    return all(_is_finite_point(pt) for pt in points)


def _has_repeated_consecutive(points: list[tuple[float, float]]) -> bool:
    return any(points[i] == points[i + 1] for i in range(len(points) - 1))


def _deduplicate_consecutive(
    points: list[tuple[float, float]], *, strip_closing: bool
) -> list[tuple[float, float]]:
    dedup: list[tuple[float, float]] = []
    for pt in points:
        if not dedup or pt != dedup[-1]:
            dedup.append(pt)
    if strip_closing and len(dedup) > 1 and dedup[0] == dedup[-1]:
        dedup.pop()
    return dedup


def _parse_validity_point(reason: str) -> list[float] | None:
    match = _VALIDITY_POINT_RE.search(reason)
    if match is None:
        return None
    return [float(match.group(1)), float(match.group(2))]


def _extract_polygon_rings(geom: BaseGeometry) -> list[list[tuple[float, float]]]:
    if geom.is_empty:
        return []
    if isinstance(geom, ShapelyPolygon):
        return [[(float(x), float(y)) for x, y in geom.exterior.coords]]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        rings: list[list[tuple[float, float]]] = []
        for sub in geom.geoms:
            if isinstance(sub, ShapelyPolygon) and not sub.is_empty:
                rings.append([(float(x), float(y)) for x, y in sub.exterior.coords])
        return rings
    return []


def compute_repair_preview(poly: PolygonGeometry) -> list[list[tuple[float, float]]]:
    """Repair a PolygonGeometry via Shapely structure method without mutating the input."""
    finite_ext = [pt for pt in poly.exterior if _is_finite_point(pt)]
    dedup_ext = _deduplicate_consecutive(finite_ext, strip_closing=True)
    if len(dedup_ext) < 3 or len(set(dedup_ext)) < 3:
        return []

    valid_holes: list[list[tuple[float, float]]] = []
    for hole in poly.holes:
        finite_hole = [pt for pt in hole if _is_finite_point(pt)]
        dedup_hole = _deduplicate_consecutive(finite_hole, strip_closing=True)
        if len(dedup_hole) >= 3 and len(set(dedup_hole)) >= 3:
            valid_holes.append(dedup_hole)

    geom = ShapelyPolygon(dedup_ext, valid_holes)
    repaired = shapely.make_valid(geom, method="structure", keep_collapsed=False)
    return _extract_polygon_rings(repaired)


def _poly_location(poly: PolygonGeometry, ann: AnnotationRecord) -> dict[str, Any]:
    if poly.exterior and _is_finite_point(poly.exterior[0]):
        return {"bbox": None, "mask_bbox": None, "point": [poly.exterior[0][0], poly.exterior[0][1]]}
    if poly.exterior:
        return empty_location()
    return annotation_location(ann)


def _check_bounds(
    frame: FrameRecord,
    ann: AnnotationRecord,
    rings: list[list[tuple[float, float]]],
    tolerance_px: float,
    location: dict[str, Any],
    guideline_ref: str,
    errors: list[ErrorRecord],
    *,
    ignore_px: float = 0.0,
) -> None:
    overshoot = 0.0
    for ring in rings:
        for x, y in ring:
            overshoot = max(overshoot, -x, -y, x - frame.width, y - frame.height)

    if overshoot <= max(0.0, ignore_px):
        return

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
            error_type="GEOMETRY_OUT_OF_BOUNDS",
            severity=severity,
            message=f"Geometry exceeds frame bounds by {overshoot:.2f} px",
            location=location,
            qc_category="Geometry",
            guideline_ref=guideline_ref,
            cvat_issue_type=cvat_issue_type,
            metrics={"overshoot_px": overshoot},
        )
    )


class PolygonRule(BaseRule):
    """FR-05: Validate polygon and polyline geometry, bounds, self-intersection, and area."""

    rule_id = "FR-05"

    def evaluate(
        self,
        frame: FrameRecord,
        config: QCConfig,
        profile_name: str,
    ) -> list[ErrorRecord]:
        """Evaluate polygon and polyline geometry rules on a single normalized frame."""
        errors: list[ErrorRecord] = []
        poly_cfg = config.get_rule("polygon_validity")
        line_cfg = config.get_rule("polyline_validity")

        for ann in frame.annotations:
            if ann.shape_type == "polygon" and poly_cfg.get("enabled") is True:
                self._evaluate_polygon_ann(frame, ann, poly_cfg, errors)
            elif ann.shape_type == "polyline" and line_cfg.get("enabled") is True:
                bounds_tol = float(poly_cfg.get("bounds_tolerance_px", 1.0))
                bounds_ignore = float(poly_cfg.get("bounds_ignore_px", 0.0))
                self._evaluate_polyline_ann(frame, ann, line_cfg, bounds_tol, bounds_ignore, errors)

        return errors

    def _evaluate_polygon_ann(
        self,
        frame: FrameRecord,
        ann: AnnotationRecord,
        poly_cfg: dict[str, Any],
        errors: list[ErrorRecord],
    ) -> None:
        bounds_tol = float(poly_cfg["bounds_tolerance_px"])
        bounds_ignore = float(poly_cfg.get("bounds_ignore_px", 0.0))
        min_area_px2 = float(poly_cfg["min_polygon_area_px2"])
        flag_repeated = bool(poly_cfg.get("flag_repeated_consecutive_vertices", True))

        for poly in ann.polygons:
            loc = _poly_location(poly, ann)
            all_rings = [poly.exterior, *poly.holes]

            if not all(_all_finite(ring) for ring in all_rings):
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_INVALID_COORDS",
                        severity="ERROR",
                        message="Polygon contains non-finite (NaN or Inf) coordinates",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Coords",
                        cvat_issue_type=None,
                    )
                )
                continue

            if flag_repeated and any(_has_repeated_consecutive(ring) for ring in all_rings):
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_REPEATED_VERTICES",
                        severity="WARNING",
                        message="Polygon contains repeated consecutive vertices",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Vertices",
                        cvat_issue_type=None,
                    )
                )

            dedup_ext = _deduplicate_consecutive(poly.exterior, strip_closing=True)
            if len(dedup_ext) < 3 or len(set(dedup_ext)) < 3:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_TOO_FEW_VERTICES",
                        severity="ERROR",
                        message="Polygon has fewer than 3 distinct vertices",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Vertices",
                        cvat_issue_type=None,
                    )
                )
                continue

            _check_bounds(
                frame,
                ann,
                all_rings,
                bounds_tol,
                loc,
                "Polygon Bounds",
                errors,
                ignore_px=bounds_ignore,
            )

            valid_holes: list[list[tuple[float, float]]] = []
            for hole in poly.holes:
                dedup_hole = _deduplicate_consecutive(hole, strip_closing=True)
                if len(dedup_hole) >= 3 and len(set(dedup_hole)) >= 3:
                    valid_holes.append(dedup_hole)

            geom = ShapelyPolygon(dedup_ext, valid_holes)
            if not geom.is_valid:
                reason = explain_validity(geom)
                intersection_pt = _parse_validity_point(reason)
                self_int_loc = {
                    "bbox": None,
                    "mask_bbox": None,
                    "point": intersection_pt if intersection_pt is not None else loc["point"],
                }
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_SELF_INTERSECTION",
                        severity="ERROR",
                        message=f"Invalid polygon geometry: {reason}",
                        location=self_int_loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Validity",
                        cvat_issue_type="UNCERTAIN_BOUNDARY",
                    )
                )

            # Repair first via structure method before measuring area so bowties are not
            # misclassified as zero-area due to signed ring cancellation.
            repaired = shapely.make_valid(geom, method="structure", keep_collapsed=False)
            repaired_area = float(repaired.area)
            if repaired_area <= 0.0 or repaired_area < min_area_px2:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_ZERO_AREA",
                        severity="ERROR",
                        message=(
                            f"Polygon repaired area {repaired_area:.2f} px^2 is below "
                            f"minimum {min_area_px2:.2f} px^2"
                        ),
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Area",
                        cvat_issue_type=None,
                        metrics={"repaired_area_px2": repaired_area},
                    )
                )

    def _evaluate_polyline_ann(
        self,
        frame: FrameRecord,
        ann: AnnotationRecord,
        line_cfg: dict[str, Any],
        bounds_tol: float,
        bounds_ignore: float,
        errors: list[ErrorRecord],
    ) -> None:
        min_length_px = float(line_cfg["min_length_px"])
        max_jump_ratio = float(line_cfg["max_segment_jump_ratio"])

        for poly in ann.polygons:
            loc = _poly_location(poly, ann)

            if not _all_finite(poly.exterior):
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYGON_INVALID_COORDS",
                        severity="ERROR",
                        message="Polyline contains non-finite (NaN or Inf) coordinates",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polygon Coords",
                        cvat_issue_type=None,
                    )
                )
                continue

            _check_bounds(
                frame,
                ann,
                [poly.exterior],
                bounds_tol,
                loc,
                "Polyline Bounds",
                errors,
                ignore_px=bounds_ignore,
            )

            if poly.closed:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYLINE_INVALID",
                        severity="ERROR",
                        message="Polyline lane annotation must not be closed",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polyline Lane",
                        cvat_issue_type=None,
                    )
                )

            dedup = _deduplicate_consecutive(poly.exterior, strip_closing=False)
            if len(dedup) < 2 or len(set(dedup)) < 2:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYLINE_INVALID",
                        severity="ERROR",
                        message="Polyline has fewer than 2 distinct vertices",
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polyline Lane",
                        cvat_issue_type=None,
                    )
                )
                continue

            seg_lengths = [
                math.hypot(dedup[i + 1][0] - dedup[i][0], dedup[i + 1][1] - dedup[i][1])
                for i in range(len(dedup) - 1)
            ]
            total_length = sum(seg_lengths)
            if total_length < min_length_px:
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYLINE_INVALID",
                        severity="ERROR",
                        message=(
                            f"Polyline length {total_length:.2f} px is below "
                            f"minimum {min_length_px:.2f} px"
                        ),
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polyline Lane",
                        cvat_issue_type=None,
                        metrics={"total_length_px": total_length},
                    )
                )

            max_seg_px = max(seg_lengths)
            if frame.width > 0 and max_seg_px > max_jump_ratio * frame.width:
                ratio = max_seg_px / frame.width
                errors.append(
                    ErrorRecord(
                        frame_id=frame.frame_id,
                        annotation_id=ann.annotation_id,
                        class_name=ann.class_name,
                        error_type="POLYLINE_INVALID",
                        severity="WARNING",
                        message=(
                            f"Polyline segment length {max_seg_px:.2f} px exceeds "
                            f"{max_jump_ratio:.2f} * frame width"
                        ),
                        location=loc,
                        qc_category="Geometry",
                        guideline_ref="Polyline Lane",
                        cvat_issue_type="UNCERTAIN_BOUNDARY",
                        metrics={"max_segment_px": max_seg_px, "ratio": ratio},
                    )
                )
