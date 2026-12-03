"""Headless OpenCV overlay renderer for QC Engine findings."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord
from qc_engine.rules.polygon_rules import compute_repair_preview

# BGR colors matching UI design tokens (--error, --warn, --pass, --accent, --muted)
BGR_ERROR = (38, 38, 220)      # #DC2626
BGR_WARN = (6, 119, 217)       # #D97706
BGR_PASS = (74, 163, 22)       # #16A34A
BGR_ACCENT = (235, 99, 37)     # #2563EB
BGR_CYAN = (212, 182, 6)       # #06B6D4
BGR_MUTED = (184, 163, 148)    # #94A3B8
BGR_BG_FALLBACK = (26, 20, 15) # #0F172A


def _is_finite_bbox(bbox: list[float]) -> bool:
    return len(bbox) == 4 and all(math.isfinite(float(v)) for v in bbox)


def _hex_to_bgr(hex_str: Optional[str]) -> Optional[tuple[int, int, int]]:
    """Convert a '#RRGGBB' hex string into an OpenCV (B, G, R) tuple."""
    if not hex_str:
        return None
    cleaned = hex_str.strip().lstrip("#")
    if len(cleaned) != 6:
        return None
    try:
        r = int(cleaned[0:2], 16)
        g = int(cleaned[2:4], 16)
        b = int(cleaned[4:6], 16)
    except ValueError:
        return None
    return (b, g, r)


def _draw_label_tag(
    canvas: np.ndarray,
    text: str,
    x: int,
    y: int,
    bg_color: tuple[int, int, int],
) -> None:
    """Draw a high-contrast pill label near (x, y) clamped inside the canvas."""
    h_img, w_img = canvas.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = 0.5
    thickness = 1
    (tw, th), baseline = cv2.getTextSize(text, font, scale, thickness)
    pad_x, pad_y = 6, 4
    bx1 = max(0, min(w_img - tw - 2 * pad_x, x))
    by2 = max(th + 2 * pad_y, min(h_img, y))
    by1 = max(0, by2 - th - 2 * pad_y)
    bx2 = min(w_img, bx1 + tw + 2 * pad_x)
    cv2.rectangle(canvas, (bx1, by1), (bx2, by2), bg_color, -1)
    cv2.putText(
        canvas,
        text,
        (bx1 + pad_x, by2 - pad_y),
        font,
        scale,
        (248, 250, 252),
        thickness,
        cv2.LINE_AA,
    )


def _draw_annotation(
    canvas: np.ndarray,
    ann: AnnotationRecord,
    color: tuple[int, int, int],
    thickness: int,
    label: Optional[str] = None,
    color_map_hex: Optional[dict[str, str]] = None,
) -> None:
    """Draw a single AnnotationRecord (bbox, polygon, polyline, or mask) onto canvas."""
    if ann.shape_type == "bbox" and ann.bbox is not None:
        coords = [ann.bbox.x_min, ann.bbox.y_min, ann.bbox.x_max, ann.bbox.y_max]
        if _is_finite_bbox(coords):
            x1, y1, x2, y2 = (int(round(v)) for v in coords)
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness)
            if label:
                _draw_label_tag(canvas, label, x1, max(22, y1 - 4), color)
        return

    if ann.shape_type in ("polygon", "polyline") and ann.polygons:
        is_closed = ann.shape_type == "polygon"
        for poly in ann.polygons:
            finite_pts = [
                (int(round(x)), int(round(y)))
                for x, y in poly.exterior
                if math.isfinite(x) and math.isfinite(y)
            ]
            if len(finite_pts) >= 2:
                pts_arr = np.array(finite_pts, dtype=np.int32).reshape((-1, 1, 2))
                cv2.polylines(canvas, [pts_arr], isClosed=is_closed, color=color, thickness=thickness)
                if label:
                    _draw_label_tag(canvas, label, finite_pts[0][0], max(22, finite_pts[0][1] - 6), color)
        return

    if ann.shape_type == "mask" and ann.mask is not None and ann.mask.mask is not None:
        raw_mask = ann.mask.mask
        if raw_mask.ndim != 2 or raw_mask.shape[0] == 0 or raw_mask.shape[1] == 0:
            return
        h_img, w_img = canvas.shape[:2]
        mh, mw = raw_mask.shape[:2]
        left, top = int(ann.mask.origin_xy[0]), int(ann.mask.origin_xy[1])
        dst_x0 = max(0, left)
        dst_y0 = max(0, top)
        dst_x1 = min(w_img, left + mw)
        dst_y1 = min(h_img, top + mh)
        if dst_x0 >= dst_x1 or dst_y0 >= dst_y1:
            return

        src_x0 = dst_x0 - left
        src_y0 = dst_y0 - top
        src_x1 = dst_x1 - left
        src_y1 = dst_y1 - top

        mask_bgr = (
            _hex_to_bgr(ann.color_hex)
            or (_hex_to_bgr(color_map_hex.get(ann.class_name)) if color_map_hex else None)
            or color
        )
        region_mask = raw_mask[src_y0:src_y1, src_x0:src_x1] > 0
        if np.any(region_mask):
            roi = canvas[dst_y0:dst_y1, dst_x0:dst_x1]
            fill = np.array(mask_bgr, dtype=np.float32)
            blended = 0.6 * roi[region_mask].astype(np.float32) + 0.4 * fill
            roi[region_mask] = np.clip(np.round(blended), 0, 255).astype(np.uint8)
        if label:
            cv2.rectangle(canvas, (dst_x0, dst_y0), (dst_x1 - 1, dst_y1 - 1), color, thickness)
            _draw_label_tag(canvas, label, dst_x0, max(22, dst_y0 - 4), color)


def _compute_crop_bounds(
    canvas_shape: tuple[int, ...],
    error: ErrorRecord,
    target_ann: Optional[AnnotationRecord],
    pad: int = 96,
) -> Optional[tuple[int, int, int, int]]:
    h_img, w_img = canvas_shape[:2]
    loc = error.location or {}
    xs: list[float] = []
    ys: list[float] = []

    for key in ("bbox", "mask_bbox"):
        box = loc.get(key)
        if isinstance(box, list) and _is_finite_bbox(box):
            xs.extend([float(box[0]), float(box[2])])
            ys.extend([float(box[1]), float(box[3])])

    pt = loc.get("point")
    if isinstance(pt, list) and len(pt) == 2 and all(math.isfinite(float(v)) for v in pt):
        xs.append(float(pt[0]))
        ys.append(float(pt[1]))

    if not xs and target_ann is not None:
        if target_ann.bbox is not None:
            b = target_ann.bbox
            if _is_finite_bbox([b.x_min, b.y_min, b.x_max, b.y_max]):
                xs.extend([b.x_min, b.x_max])
                ys.extend([b.y_min, b.y_max])
        for poly in target_ann.polygons:
            for px, py in poly.exterior:
                if math.isfinite(px) and math.isfinite(py):
                    xs.append(px)
                    ys.append(py)
        if (
            target_ann.shape_type == "mask"
            and target_ann.mask is not None
            and target_ann.mask.mask is not None
            and target_ann.mask.mask.ndim == 2
        ):
            mh, mw = target_ann.mask.mask.shape[:2]
            if mh > 0 and mw > 0:
                ox, oy = float(target_ann.mask.origin_xy[0]), float(target_ann.mask.origin_xy[1])
                xs.extend([ox, ox + mw])
                ys.extend([oy, oy + mh])

    if not xs or not ys:
        return None

    cx1 = max(0, int(math.floor(min(xs))) - pad)
    cy1 = max(0, int(math.floor(min(ys))) - pad)
    cx2 = min(w_img, int(math.ceil(max(xs))) + pad)
    cy2 = min(h_img, int(math.ceil(max(ys))) + pad)
    if cx2 <= cx1 or cy2 <= cy1:
        return None
    return (cx1, cy1, cx2, cy2)


def draw_overlay(
    image_path: Optional[Path],
    frame: FrameRecord,
    error: ErrorRecord,
    show_all: bool = True,
    show_repair: bool = True,
    zoom_crop: bool = False,
    color_map_hex: Optional[dict[str, str]] = None,
) -> np.ndarray:
    """Render an RGB OpenCV overlay highlighting the selected QC finding."""
    canvas: Optional[np.ndarray] = None
    if image_path is not None and image_path.is_file():
        canvas = cv2.imread(str(image_path), cv2.IMREAD_COLOR)

    if canvas is None:
        w = frame.width if frame.width > 0 else 1280
        h = frame.height if frame.height > 0 else 720
        canvas = np.full((h, w, 3), BGR_BG_FALLBACK, dtype=np.uint8)
        cv2.putText(
            canvas,
            f"Image unavailable: {frame.frame_id}",
            (32, 48),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            BGR_MUTED,
            2,
            cv2.LINE_AA,
        )

    target_ann = next(
        (a for a in frame.annotations if a.annotation_id == error.annotation_id),
        None,
    )
    related_ann = (
        next((a for a in frame.annotations if a.annotation_id == error.related_annotation_id), None)
        if error.related_annotation_id
        else None
    )

    if show_all:
        skip_ids = {error.annotation_id, error.related_annotation_id}
        for ann in frame.annotations:
            if ann.annotation_id not in skip_ids:
                _draw_annotation(
                    canvas,
                    ann,
                    BGR_MUTED,
                    thickness=1,
                    label=None,
                    color_map_hex=color_map_hex,
                )

    if related_ann is not None:
        _draw_annotation(
            canvas,
            related_ann,
            BGR_CYAN,
            thickness=2,
            label=f"related: {related_ann.class_name}",
            color_map_hex=color_map_hex,
        )

    primary_color = BGR_ERROR if error.severity == "ERROR" else BGR_WARN
    if target_ann is not None:
        _draw_annotation(
            canvas,
            target_ann,
            primary_color,
            thickness=3,
            label=f"{error.class_name} | {error.error_type}",
            color_map_hex=color_map_hex,
        )
        if show_repair and target_ann.shape_type == "polygon":
            for poly in target_ann.polygons:
                for ring in compute_repair_preview(poly):
                    pts_arr = np.array(
                        [(int(round(x)), int(round(y))) for x, y in ring],
                        dtype=np.int32,
                    ).reshape((-1, 1, 2))
                    if len(pts_arr) >= 3:
                        cv2.polylines(canvas, [pts_arr], isClosed=True, color=BGR_PASS, thickness=2)

    loc = error.location or {}
    mask_box = loc.get("mask_bbox")
    if isinstance(mask_box, list) and _is_finite_bbox(mask_box):
        mx1, my1, mx2, my2 = (int(round(v)) for v in mask_box)
        cv2.rectangle(canvas, (mx1, my1), (mx2, my2), BGR_CYAN, 2)

    pt = loc.get("point")
    if isinstance(pt, list) and len(pt) == 2 and all(math.isfinite(float(v)) for v in pt):
        px, py = int(round(float(pt[0]))), int(round(float(pt[1])))
        cv2.drawMarker(
            canvas,
            (px, py),
            BGR_ERROR,
            markerType=cv2.MARKER_CROSS,
            markerSize=26,
            thickness=3,
            line_type=cv2.LINE_AA,
        )

    if zoom_crop:
        bounds = _compute_crop_bounds(canvas.shape, error, target_ann)
        if bounds is not None:
            cx1, cy1, cx2, cy2 = bounds
            canvas = canvas[cy1:cy2, cx1:cx2]

    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
