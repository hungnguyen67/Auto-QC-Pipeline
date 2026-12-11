from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image

from qc_engine.models import (
    AnnotationRecord,
    BBox,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)
from qc_engine.parsers.base import BaseParser
from qc_engine.parsers.cvat_xml_parser import _inspect_image, _parse_coord


def _parse_dim(val: Any, default: int) -> int:
    """Parse an image dimension into a positive integer, falling back to default."""
    if val is None or isinstance(val, bool):
        return default
    try:
        dim = int(val)
        return dim if dim > 0 else default
    except (TypeError, ValueError):
        return default


def _parse_optional_int(val: Any) -> Optional[int]:
    """Parse an integer identifier if possible, returning None otherwise."""
    if val is None or isinstance(val, bool):
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _parse_vertex(raw_vertex: Any) -> tuple[float, float]:
    """Parse a [x, y] vertex pair into finite floats or NaN."""
    if not isinstance(raw_vertex, (list, tuple)) or len(raw_vertex) < 2:
        return (float("nan"), float("nan"))
    return (_parse_coord(raw_vertex[0]), _parse_coord(raw_vertex[1]))


def _sample_cubic_bezier(
    p0: tuple[float, float],
    c1: tuple[float, float],
    c2: tuple[float, float],
    p3: tuple[float, float],
    num_samples: int,
) -> list[tuple[float, float]]:
    """Sample points along cubic Bezier B(t) for t in linspace(0, 1, num_samples + 1)[1:]."""
    steps = max(1, num_samples)
    ts = np.linspace(0.0, 1.0, steps + 1)[1:]
    points: list[tuple[float, float]] = []
    for t in ts:
        tf = float(t)
        u = 1.0 - tf
        b0 = u * u * u
        b1 = 3.0 * u * u * tf
        b2 = 3.0 * u * tf * tf
        b3 = tf * tf * tf
        x = b0 * p0[0] + b1 * c1[0] + b2 * c2[0] + b3 * p3[0]
        y = b0 * p0[1] + b1 * c1[1] + b2 * c2[1] + b3 * p3[1]
        points.append((float(x), float(y)))
    return points


def _discretize_poly2d(poly_obj: dict[str, Any], bezier_samples: int) -> PolygonGeometry:
    """Convert a BDD100K poly2d dict ('L' and cubic Bezier 'C' segments) to PolygonGeometry."""
    raw_vertices = poly_obj.get("vertices") or []
    vertices = [_parse_vertex(v) for v in raw_vertices]
    types = str(poly_obj.get("types") or "")
    closed = bool(poly_obj.get("closed", True))
    has_bezier = "C" in types

    n_verts = len(vertices)
    if n_verts == 0:
        return PolygonGeometry(exterior=[], closed=closed, has_bezier=has_bezier)

    if not types:
        return PolygonGeometry(exterior=vertices, closed=closed, has_bezier=False)

    exterior: list[tuple[float, float]] = []
    n_types = len(types)
    idx = 0

    while idx < n_verts:
        seg_type = types[idx] if idx < n_types else "L"
        if seg_type == "C" and exterior:
            can_wrap = closed and (idx + 2 == n_verts)
            if idx + 2 < n_verts or can_wrap:
                p0 = exterior[-1]
                c1 = vertices[idx]
                c2 = vertices[idx + 1]
                p3 = vertices[0] if can_wrap else vertices[idx + 2]
                exterior.extend(_sample_cubic_bezier(p0, c1, c2, p3, bezier_samples))
                idx += 3
                continue
        exterior.append(vertices[idx])
        idx += 1

    return PolygonGeometry(exterior=exterior, closed=closed, has_bezier=has_bezier)


def _find_ins_seg_png(
    ins_seg_dir: Path,
    frame_id: str,
    path_by_stem: Optional[dict[str, Path]] = None,
) -> Optional[Path]:
    """Locate <stem>.png in ins_seg_dir using case-insensitive filename matching."""
    if not ins_seg_dir.is_dir():
        return None
    target_stem = Path(frame_id).stem.lower()
    if path_by_stem is not None:
        return path_by_stem.get(target_stem)
    for entry in sorted(ins_seg_dir.iterdir()):
        if not entry.is_file():
            continue
        if entry.suffix.lower() == ".png" and entry.stem.lower() == target_stem:
            return entry
    return None


def _decode_ins_seg_masks(
    ins_seg_dir: Path,
    frame_id: str,
    category_map: Optional[dict[int, str]] = None,
    path_by_stem: Optional[dict[str, Path]] = None,
) -> list[AnnotationRecord]:
    """Decode BDD100K 10K ins_seg RGBA bitmask PNG into mask AnnotationRecords."""
    png_path = _find_ins_seg_png(ins_seg_dir, frame_id, path_by_stem)
    if png_path is None:
        return []

    try:
        with Image.open(png_path) as img:
            rgba = np.asarray(img.convert("RGBA"), dtype=np.uint8)
    except Exception:
        return []

    height, width = rgba.shape[:2]
    # BDD stores category, instance high byte, and instance low byte in R, B, A.
    # Encode that tuple once so pixels can be grouped without scanning the full
    # image separately for every instance.
    encoded = (
        (rgba[:, :, 0].astype(np.uint32) << 16)
        | (rgba[:, :, 2].astype(np.uint32) << 8)
        | rgba[:, :, 3].astype(np.uint32)
    )
    flat_indices = np.flatnonzero(rgba[:, :, 0].ravel())
    if flat_indices.size == 0:
        return []
    instance_keys, inverse = np.unique(encoded.ravel()[flat_indices], return_inverse=True)

    # Aggregate each instance's extents in one pass over foreground pixels.
    x_coords = flat_indices % width
    y_coords = flat_indices // width
    x_min = np.full(instance_keys.size, width, dtype=np.int32)
    y_min = np.full(instance_keys.size, height, dtype=np.int32)
    x_max = np.full(instance_keys.size, -1, dtype=np.int32)
    y_max = np.full(instance_keys.size, -1, dtype=np.int32)
    np.minimum.at(x_min, inverse, x_coords)
    np.minimum.at(y_min, inverse, y_coords)
    np.maximum.at(x_max, inverse, x_coords)
    np.maximum.at(y_max, inverse, y_coords)

    records: list[AnnotationRecord] = []
    for key, left, top, right, bottom in zip(
        instance_keys, x_min, y_min, x_max, y_max
    ):
        key_int = int(key)
        r_int = (key_int >> 16) & 0xFF
        b_int = (key_int >> 8) & 0xFF
        a_int = key_int & 0xFF
        ins_id = (b_int << 8) | a_int
        left_i, top_i = int(left), int(top)
        right_i, bottom_i = int(right) + 1, int(bottom) + 1
        bin_mask = (encoded[top_i:bottom_i, left_i:right_i] == key).astype(np.uint8)
        class_name = (category_map or {}).get(r_int, f"cat_{r_int}")
        records.append(
            AnnotationRecord(
                frame_id=frame_id,
                annotation_id=f"{frame_id}::ins_seg_{r_int}_{ins_id}",
                class_name=class_name,
                shape_type="mask",
                mask=MaskGeometry(
                    mask=bin_mask,
                    origin_xy=(left_i, top_i),
                    full_size_wh=(width, height),
                ),
                group_id=f"ins_{ins_id}",
                source_format="bdd100k",
            )
        )
    return records


class BDD100KParser(BaseParser):
    """Parser for BDD100K/Scalabel JSON annotations and optional 10K ins_seg PNGs."""

    def __init__(
        self,
        bezier_samples: int = 8,
        ins_seg_dir: Optional[Path] = None,
        ins_seg_category_map: Optional[dict[int, str]] = None,
    ) -> None:
        self.bezier_samples = bezier_samples
        self.ins_seg_dir = Path(ins_seg_dir) if ins_seg_dir is not None else None
        self.ins_seg_category_map: dict[int, str] = (
            {int(k): str(v) for k, v in ins_seg_category_map.items()}
            if ins_seg_category_map
            else {}
        )
        self._ins_seg_path_by_stem: Optional[dict[str, Path]] = None
        if self.ins_seg_dir is not None and self.ins_seg_dir.is_dir():
            self._ins_seg_path_by_stem = {
                path.stem.casefold(): path
                for path in self.ins_seg_dir.iterdir()
                if path.is_file() and path.suffix.casefold() == ".png"
            }

    def parse(
        self,
        annotation_path: Path,
        images_dir: Optional[Path] = None,
    ) -> list[FrameRecord]:
        """Parse a BDD100K JSON file (list of frames or single frame dict) into FrameRecords."""
        raw_payload = json.loads(Path(annotation_path).read_text(encoding="utf-8"))
        frame_objs = raw_payload if isinstance(raw_payload, list) else [raw_payload]
        mask_records_by_frame: Optional[list[list[AnnotationRecord]]] = None
        if self.ins_seg_dir is not None and self._ins_seg_path_by_stem is not None:
            frame_ids = [
                str(frame_obj.get("name") or f"frame_{frame_idx}")
                if isinstance(frame_obj, dict)
                else f"frame_{frame_idx}"
                for frame_idx, frame_obj in enumerate(frame_objs)
            ]
            # PNG decoding and NumPy mask grouping release the GIL; a small
            # worker pool overlaps that work without saturating the service.
            with ThreadPoolExecutor(max_workers=2) as pool:
                mask_records_by_frame = list(
                    pool.map(
                        _decode_ins_seg_masks,
                        repeat(self.ins_seg_dir),
                        frame_ids,
                        repeat(self.ins_seg_category_map),
                        repeat(self._ins_seg_path_by_stem),
                    )
                )

        frames: list[FrameRecord] = []
        for frame_idx, frame_obj in enumerate(frame_objs):
            if not isinstance(frame_obj, dict):
                continue
            frame_id = str(frame_obj.get("name") or f"frame_{frame_idx}")
            width = _parse_dim(frame_obj.get("width"), 1280)
            height = _parse_dim(frame_obj.get("height"), 720)
            frame_attributes = dict(frame_obj.get("attributes") or {})

            annotations: list[AnnotationRecord] = []
            for idx, label in enumerate(frame_obj.get("labels") or []):
                if not isinstance(label, dict):
                    continue
                label_key = (
                    str(label["id"]) if label.get("id") is not None else f"shape_{idx}"
                )
                ann_id = f"{frame_id}::{label_key}"
                class_name = str(label.get("category", "")).strip()
                attributes = dict(label.get("attributes") or {})

                has_box2d = "box2d" in label and isinstance(label["box2d"], dict)
                polys = (
                    [
                        _discretize_poly2d(p, self.bezier_samples)
                        for p in label["poly2d"]
                        if isinstance(p, dict)
                    ]
                    if "poly2d" in label and isinstance(label["poly2d"], list)
                    else []
                )
                has_poly2d = len(polys) > 0

                pair_group_id: Optional[str] = None
                if has_box2d and has_poly2d:
                    pair_group_id = f"label_{label_key}"

                box_group_id = pair_group_id
                if box_group_id is None and has_box2d:
                    inst_id = _parse_optional_int(attributes.get("instance_id"))
                    if inst_id is not None:
                        box_group_id = f"ins_{inst_id}"
                    elif self.ins_seg_dir is not None:
                        label_int_id = _parse_optional_int(label.get("id"))
                        if label_int_id is not None:
                            box_group_id = f"ins_{label_int_id}"

                if has_box2d:
                    box = label["box2d"]
                    annotations.append(
                        AnnotationRecord(
                            frame_id=frame_id,
                            annotation_id=ann_id,
                            class_name=class_name,
                            shape_type="bbox",
                            bbox=BBox(
                                x_min=_parse_coord(box.get("x1")),
                                y_min=_parse_coord(box.get("y1")),
                                x_max=_parse_coord(box.get("x2")),
                                y_max=_parse_coord(box.get("y2")),
                            ),
                            attributes=attributes,
                            group_id=box_group_id,
                            source_format="bdd100k",
                        )
                    )
                if has_poly2d:
                    is_closed = any(p.closed for p in polys)
                    poly_ann_id = f"{ann_id}::poly2d" if has_box2d else ann_id
                    annotations.append(
                        AnnotationRecord(
                            frame_id=frame_id,
                            annotation_id=poly_ann_id,
                            class_name=class_name,
                            shape_type="polygon" if is_closed else "polyline",
                            polygons=polys,
                            attributes=attributes,
                            group_id=pair_group_id,
                            source_format="bdd100k",
                        )
                    )

            if mask_records_by_frame is not None:
                annotations.extend(mask_records_by_frame[frame_idx])

            frame = FrameRecord(
                frame_id=frame_id,
                image_path=None,
                width=width,
                height=height,
                frame_attributes=frame_attributes,
                annotations=annotations,
            )
            if images_dir is not None:
                _inspect_image(frame, Path(images_dir))
            frames.append(frame)

        return frames
