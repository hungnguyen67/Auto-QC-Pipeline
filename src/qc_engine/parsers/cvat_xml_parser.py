from __future__ import annotations

import math
import xml.etree.ElementTree as ET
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

_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png"})
_SHAPE_TAGS: frozenset[str] = frozenset({"box", "polygon", "polyline", "mask"})


def _parse_coord(value: Optional[str]) -> float:
    """Parse a float coordinate, returning NaN for non-numeric or non-finite values."""
    if value is None:
        return float("nan")
    try:
        num = float(value)
    except (ValueError, TypeError):
        return float("nan")
    if not math.isfinite(num):
        return float("nan")
    return num


def _parse_int(value: Optional[str], default: Optional[int] = None) -> Optional[int]:
    """Parse an integer attribute, returning default when missing or invalid."""
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def _parse_points(points_str: Optional[str]) -> list[tuple[float, float]]:
    """Parse CVAT semicolon-separated 'x,y;...' point strings."""
    if not points_str:
        return []
    points: list[tuple[float, float]] = []
    for token in points_str.split(";"):
        token = token.strip()
        if not token:
            continue
        parts = token.split(",")
        if len(parts) != 2:
            points.append((float("nan"), float("nan")))
            continue
        points.append((_parse_coord(parts[0].strip()), _parse_coord(parts[1].strip())))
    return points


def _parse_attributes(elem: ET.Element) -> dict[str, Any]:
    """Extract child <attribute> elements and optional XML 'occluded' flag."""
    attrs: dict[str, Any] = {}
    for child in elem.findall("attribute"):
        name = child.attrib.get("name")
        if name is not None:
            attrs[name] = (child.text or "").strip()

    if "occluded" in elem.attrib and not any(k.lower() == "occluded" for k in attrs):
        raw_occ = elem.attrib["occluded"].strip()
        if raw_occ == "1":
            attrs["occluded"] = True
        elif raw_occ == "0":
            attrs["occluded"] = False
        else:
            attrs["occluded"] = raw_occ
    return attrs


def _decode_cvat_rle(rle_str: str, width: int, height: int) -> np.ndarray:
    """Decode CVAT RLE (alternating run lengths starting with 0-run) into a 2D uint8 mask."""
    if width <= 0 or height <= 0:
        return np.zeros((max(0, height), max(0, width)), dtype=np.uint8)

    total_pixels = width * height
    flat = np.zeros(total_pixels, dtype=np.uint8)
    tokens = [tok.strip() for tok in rle_str.split(",") if tok.strip()]
    if not tokens:
        return flat.reshape((height, width))

    pos = 0
    val = 0
    for tok in tokens:
        run_len = int(tok)
        if run_len > 0 and pos < total_pixels:
            end = min(pos + run_len, total_pixels)
            if val == 1:
                flat[pos:end] = 1
            pos = end
        val = 1 - val
        if pos >= total_pixels:
            break

    return flat.reshape((height, width))


def _match_in_dir(directory: Path, target_name: str) -> Optional[Path]:
    """Find a file matching target_name exactly or by stem + supported image extension."""
    if not directory.is_dir():
        return None

    target_path = Path(target_name)
    target_stem = target_path.stem
    target_suffix = target_path.suffix.lower()

    # Prefer exact filename, then stem + matching suffix (case-insensitive), then any image ext.
    suffix_match: Optional[Path] = None
    fallback: Optional[Path] = None
    for entry in sorted(directory.iterdir()):
        if not entry.is_file():
            continue
        if entry.name == target_name:
            return entry
        suffix_lower = entry.suffix.lower()
        if entry.stem == target_stem and suffix_lower in _IMAGE_EXTENSIONS:
            if target_suffix and suffix_lower == target_suffix and suffix_match is None:
                suffix_match = entry
            elif fallback is None:
                fallback = entry
    return suffix_match if suffix_match is not None else fallback


def _find_image_file(images_dir: Path, frame_id: str) -> Optional[Path]:
    """Locate an image file for frame_id using relative subpath or basename fallback."""
    rel_path = Path(frame_id)
    found = _match_in_dir(images_dir / rel_path.parent, rel_path.name)
    if found is not None:
        return found
    if rel_path.parent != Path("."):
        return _match_in_dir(images_dir, rel_path.name)
    return None


def _inspect_image(frame: FrameRecord, images_dir: Path) -> None:
    """Populate image_path, actual_size_wh, or image_load_error on a FrameRecord."""
    found_path = _find_image_file(images_dir, frame.frame_id)
    if found_path is None:
        frame.image_load_error = f"Image not found for frame '{frame.frame_id}' in '{images_dir}'"
        return

    frame.image_path = str(found_path)
    try:
        with Image.open(found_path) as img:
            w, h = img.size
        frame.actual_size_wh = (int(w), int(h))
    except Exception as exc:
        frame.image_load_error = f"Failed to load image '{found_path}': {exc}"


def _parse_label_colors(root: ET.Element) -> dict[str, str]:
    """Extract label name -> hex color mapping from CVAT <meta> label definitions."""
    colors: dict[str, str] = {}
    for meta_elem in root.findall(".//meta"):
        for label_elem in meta_elem.findall(".//labels/label"):
            name_elem = label_elem.find("name")
            color_elem = label_elem.find("color")
            if name_elem is None or color_elem is None:
                continue
            name = (name_elem.text or "").strip()
            color = (color_elem.text or "").strip()
            if name and color:
                colors[name] = color
    return colors


def _parse_shape(
    elem: ET.Element,
    frame_id: str,
    idx: int,
    img_w: int,
    img_h: int,
    label_colors: Optional[dict[str, str]] = None,
) -> AnnotationRecord:
    """Parse a CVAT shape element (<box>, <polygon>, <polyline>, <mask>) into AnnotationRecord."""
    tag = elem.tag
    class_name = elem.attrib.get("label", "")
    annotation_id = f"{frame_id}::shape_{idx}"
    attributes = _parse_attributes(elem)
    z_order = _parse_int(elem.attrib.get("z_order"))
    group_id = elem.attrib.get("group_id")
    track_id = elem.attrib.get("track_id") or None
    shape_color = (elem.attrib.get("color") or "").strip()
    color_hex = shape_color or (label_colors.get(class_name) if label_colors else None)

    bbox: Optional[BBox] = None
    polygons: list[PolygonGeometry] = []
    mask_geom: Optional[MaskGeometry] = None

    if tag == "box":
        shape_type = "bbox"
        bbox = BBox(
            x_min=_parse_coord(elem.attrib.get("xtl")),
            y_min=_parse_coord(elem.attrib.get("ytl")),
            x_max=_parse_coord(elem.attrib.get("xbr")),
            y_max=_parse_coord(elem.attrib.get("ybr")),
        )
    elif tag == "polygon":
        shape_type = "polygon"
        polygons = [PolygonGeometry(exterior=_parse_points(elem.attrib.get("points")), closed=True)]
    elif tag == "polyline":
        shape_type = "polyline"
        polygons = [PolygonGeometry(exterior=_parse_points(elem.attrib.get("points")), closed=False)]
    elif tag == "mask":
        shape_type = "mask"
        left = _parse_int(elem.attrib.get("left"), 0) or 0
        top = _parse_int(elem.attrib.get("top"), 0) or 0
        mask_w = _parse_int(elem.attrib.get("width"), 0) or 0
        mask_h = _parse_int(elem.attrib.get("height"), 0) or 0
        mask_arr = _decode_cvat_rle(elem.attrib.get("rle", ""), mask_w, mask_h)
        mask_geom = MaskGeometry(
            mask=mask_arr,
            origin_xy=(left, top),
            full_size_wh=(img_w, img_h),
        )
    else:
        raise ValueError(f"Unsupported CVAT shape tag: {tag!r}")

    return AnnotationRecord(
        frame_id=frame_id,
        annotation_id=annotation_id,
        class_name=class_name,
        shape_type=shape_type,  # type: ignore[arg-type]
        bbox=bbox,
        polygons=polygons,
        mask=mask_geom,
        attributes=attributes,
        track_id=track_id,
        group_id=group_id,
        z_order=z_order,
        color_hex=color_hex,
        source_format="cvat_xml",
    )


class CVATXMLParser(BaseParser):
    """Parser for CVAT for Images 1.1 XML annotation exports."""

    def parse(
        self,
        annotation_path: Path,
        images_dir: Optional[Path] = None,
    ) -> list[FrameRecord]:
        """Parse a CVAT XML 1.1 file into a list of FrameRecord objects."""
        tree = ET.parse(annotation_path)
        root = tree.getroot()
        label_colors = _parse_label_colors(root)

        frames: list[FrameRecord] = []
        for image_elem in root.findall("image"):
            frame_id = image_elem.attrib.get("name") or image_elem.attrib.get("id", "")
            width = _parse_int(image_elem.attrib.get("width"), 0) or 0
            height = _parse_int(image_elem.attrib.get("height"), 0) or 0
            frame_attrs = _parse_attributes(image_elem)

            annotations: list[AnnotationRecord] = []
            shape_idx = 0
            for child in image_elem:
                if child.tag in _SHAPE_TAGS:
                    annotations.append(
                        _parse_shape(
                            child,
                            frame_id,
                            shape_idx,
                            width,
                            height,
                            label_colors=label_colors,
                        )
                    )
                    shape_idx += 1

            frame = FrameRecord(
                frame_id=frame_id,
                image_path=None,
                width=width,
                height=height,
                frame_attributes=frame_attrs,
                annotations=annotations,
            )
            if images_dir is not None:
                _inspect_image(frame, images_dir)
            frames.append(frame)

        return frames
