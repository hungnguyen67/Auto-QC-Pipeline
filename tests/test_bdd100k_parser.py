from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from qc_engine.models import BBox
from qc_engine.parsers.base import BaseParser
from qc_engine.parsers.bdd100k_parser import BDD100KParser


def _write_json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_bdd100k_parser_inherits_base_parser() -> None:
    assert issubclass(BDD100KParser, BaseParser)
    parser = BDD100KParser()
    assert isinstance(parser, BaseParser)
    assert parser.bezier_samples == 8
    assert parser.ins_seg_dir is None


def test_parse_box2d_and_frame_attributes(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    Image.new("RGB", (1280, 720), color=(10, 20, 30)).save(images_dir / "b1c66a42-6f7d68ca.JPG")

    ann_path = _write_json(
        tmp_path / "det_20.json",
        [
            {
                "name": "b1c66a42-6f7d68ca.jpg",
                "attributes": {
                    "weather": "clear",
                    "scene": "city street",
                    "timeofday": "daytime",
                },
                "labels": [
                    {
                        "id": "0",
                        "category": "car",
                        "attributes": {"occluded": False, "truncated": False},
                        "box2d": {"x1": 100.5, "y1": 200.0, "x2": 350.25, "y2": 420.5},
                    },
                    {
                        "category": "traffic light",
                        "attributes": {"trafficLightColor": "green"},
                        "box2d": {"x1": 500, "y1": 50, "x2": 530, "y2": 110},
                    },
                ],
            }
        ],
    )

    parser = BDD100KParser()
    frames = parser.parse(ann_path, images_dir=images_dir)

    assert len(frames) == 1
    frame = frames[0]
    assert frame.frame_id == "b1c66a42-6f7d68ca.jpg"
    assert frame.width == 1280
    assert frame.height == 720
    assert frame.frame_attributes == {
        "weather": "clear",
        "scene": "city street",
        "timeofday": "daytime",
    }
    assert frame.image_load_error is None
    assert frame.actual_size_wh == (1280, 720)
    assert frame.image_path is not None

    assert len(frame.annotations) == 2
    ann0, ann1 = frame.annotations

    assert ann0.annotation_id == "b1c66a42-6f7d68ca.jpg::0"
    assert ann0.class_name == "car"
    assert ann0.shape_type == "bbox"
    assert ann0.bbox == BBox(x_min=100.5, y_min=200.0, x_max=350.25, y_max=420.5)
    assert ann0.attributes == {"occluded": False, "truncated": False}
    assert ann0.source_format == "bdd100k"

    assert ann1.annotation_id == "b1c66a42-6f7d68ca.jpg::shape_1"
    assert ann1.class_name == "traffic light"
    assert ann1.shape_type == "bbox"
    assert ann1.source_format == "bdd100k"


def test_parse_poly2d_with_bezier_c_tessellation(tmp_path: Path) -> None:
    p0 = (0.0, 0.0)
    c1 = (0.0, 100.0)
    c2 = (100.0, 100.0)
    p3 = (100.0, 0.0)

    ann_path = _write_json(
        tmp_path / "poly.json",
        {
            "name": "frame_001.jpg",
            "width": 1280,
            "height": 720,
            "labels": [
                {
                    "id": "10",
                    "category": "lane",
                    "poly2d": [
                        {
                            "vertices": [list(p0), list(c1), list(c2), list(p3)],
                            "types": "LCCC",
                            "closed": True,
                        }
                    ],
                },
                {
                    "id": "11",
                    "category": "drivable area",
                    "poly2d": [
                        {
                            "vertices": [[10.0, 10.0], [50.0, 10.0], [50.0, 50.0]],
                            "types": "LLL",
                            "closed": False,
                        }
                    ],
                },
            ],
        },
    )

    parser = BDD100KParser(bezier_samples=8)
    frames = parser.parse(ann_path)

    assert len(frames) == 1
    anns = frames[0].annotations
    assert len(anns) == 2

    bez_ann = anns[0]
    assert bez_ann.shape_type == "polygon"
    assert bez_ann.source_format == "bdd100k"
    assert len(bez_ann.polygons) == 1
    poly = bez_ann.polygons[0]
    assert poly.has_bezier is True
    assert poly.closed is True
    assert len(poly.exterior) > 4

    # Exact cubic Bezier midpoint at t=0.5:
    # B(0.5) = 0.125*P0 + 0.375*C1 + 0.375*C2 + 0.125*P3 = (50.0, 75.0)
    expected_mid = (
        0.125 * p0[0] + 0.375 * c1[0] + 0.375 * c2[0] + 0.125 * p3[0],
        0.125 * p0[1] + 0.375 * c1[1] + 0.375 * c2[1] + 0.125 * p3[1],
    )
    assert any(
        math.isclose(pt[0], expected_mid[0], rel_tol=1e-6, abs_tol=1e-6)
        and math.isclose(pt[1], expected_mid[1], rel_tol=1e-6, abs_tol=1e-6)
        for pt in poly.exterior
    )

    line_ann = anns[1]
    assert line_ann.shape_type == "polyline"
    assert line_ann.polygons[0].has_bezier is False
    assert line_ann.polygons[0].closed is False
    assert line_ann.polygons[0].exterior == [(10.0, 10.0), (50.0, 10.0), (50.0, 50.0)]


def test_parse_ins_seg_rgba_bitmask_instances(tmp_path: Path) -> None:
    ins_seg_dir = tmp_path / "ins_seg"
    ins_seg_dir.mkdir()

    # Build a 20x30 RGBA mask:
    # - Background: R=0 everywhere else
    # - Instance 1: R=13, G=0, B=0, A=1 -> ins_id = 1 (4x4 = 16 pixels)
    # - Instance 2: R=13, G=2, B=1, A=2 -> ins_id = (1 << 8) | 2 = 258 (3x5 = 15 pixels)
    rgba = np.zeros((20, 30, 4), dtype=np.uint8)
    rgba[2:6, 3:7] = [13, 0, 0, 1]
    rgba[10:13, 15:20] = [13, 2, 1, 2]
    Image.fromarray(rgba).save(ins_seg_dir / "sample_frame.PNG")

    ann_path = _write_json(
        tmp_path / "labels.json",
        [{"name": "sample_frame.jpg", "width": 30, "height": 20, "labels": []}],
    )

    parser = BDD100KParser(ins_seg_dir=ins_seg_dir)
    frames = parser.parse(ann_path)

    assert len(frames) == 1
    anns = frames[0].annotations
    assert len(anns) == 2

    by_id = {ann.annotation_id: ann for ann in anns}
    assert "sample_frame.jpg::ins_seg_13_1" in by_id
    assert "sample_frame.jpg::ins_seg_13_258" in by_id

    ann1 = by_id["sample_frame.jpg::ins_seg_13_1"]
    assert ann1.shape_type == "mask"
    assert ann1.class_name == "cat_13"
    assert ann1.group_id == "ins_1"
    assert ann1.source_format == "bdd100k"
    assert ann1.mask is not None
    assert ann1.mask.origin_xy == (0, 0)
    assert ann1.mask.full_size_wh == (30, 20)
    assert ann1.mask.mask is not None
    assert ann1.mask.mask.dtype == np.uint8
    assert int(ann1.mask.mask.sum()) == 16

    ann2 = by_id["sample_frame.jpg::ins_seg_13_258"]
    assert ann2.shape_type == "mask"
    assert ann2.class_name == "cat_13"
    assert ann2.group_id == "ins_258"
    assert ann2.mask is not None
    assert int(ann2.mask.mask.sum()) == 15


def test_bdd100k_fault_tolerance_nan_and_malformed_poly2d(tmp_path: Path) -> None:
    ann_path = _write_json(
        tmp_path / "faulty.json",
        [
            {
                "name": "faulty.jpg",
                "labels": [
                    {
                        "id": "bad_box",
                        "category": "car",
                        "box2d": {
                            "x1": "NaN",
                            "y1": "inf",
                            "x2": "not_a_num",
                            "y2": 100.0,
                        },
                    },
                    {
                        "id": "mismatch_types",
                        "category": "lane",
                        "poly2d": [
                            {
                                "vertices": [[0, 0], [10, 10], [20, 0]],
                                "types": "LCCCC",
                                "closed": False,
                            }
                        ],
                    },
                    {
                        "id": "short_bezier",
                        "category": "lane",
                        "poly2d": [
                            {
                                "vertices": [[0, 0], [10, 10]],
                                "types": "LC",
                                "closed": True,
                            }
                        ],
                    },
                ],
            }
        ],
    )

    parser = BDD100KParser()
    frames = parser.parse(ann_path)

    assert len(frames) == 1
    anns = frames[0].annotations
    assert len(anns) == 3

    bad_box = anns[0].bbox
    assert bad_box is not None
    assert math.isnan(bad_box.x_min)
    assert math.isnan(bad_box.y_min)
    assert math.isnan(bad_box.x_max)
    assert bad_box.y_max == 100.0

    # Malformed poly2d records should parse without IndexError/ValueError
    assert anns[1].shape_type == "polyline"
    assert anns[1].polygons[0].has_bezier is True
    assert anns[2].shape_type == "polygon"
    assert anns[2].polygons[0].has_bezier is True


def test_parse_box2d_and_poly2d_same_label_share_group_id(tmp_path: Path) -> None:
    ann_path = _write_json(
        tmp_path / "both.json",
        [
            {
                "name": "both_001.jpg",
                "width": 1280,
                "height": 720,
                "labels": [
                    {
                        "id": "42",
                        "category": "car",
                        "attributes": {"occluded": False, "truncated": False},
                        "box2d": {"x1": 100.0, "y1": 100.0, "x2": 200.0, "y2": 200.0},
                        "poly2d": [
                            {
                                "vertices": [[100.0, 100.0], [200.0, 100.0], [200.0, 200.0], [100.0, 200.0]],
                                "types": "LLLL",
                                "closed": True,
                            }
                        ],
                    }
                ],
            }
        ],
    )

    frames = BDD100KParser().parse(ann_path)
    assert len(frames) == 1
    anns = frames[0].annotations
    assert len(anns) == 2
    assert anns[0].shape_type == "bbox"
    assert anns[1].shape_type == "polygon"
    assert anns[0].group_id == "label_42"
    assert anns[1].group_id == "label_42"
    assert anns[0].annotation_id != anns[1].annotation_id


def test_bdd100k_malformed_frame_corrupt_ins_seg_and_missing_image(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    images_dir.mkdir()
    ins_seg_dir = tmp_path / "ins_seg"
    ins_seg_dir.mkdir()
    (ins_seg_dir / "frame_0.png").write_bytes(b"not_a_valid_png_header")

    ann_path = _write_json(
        tmp_path / "malformed.json",
        [
            {
                "width": None,
                "height": "bad_int",
                "labels": [],
            }
        ],
    )

    parser = BDD100KParser(ins_seg_dir=ins_seg_dir)
    frames = parser.parse(ann_path, images_dir=images_dir)

    assert len(frames) == 1
    frame = frames[0]
    assert frame.frame_id == "frame_0"
    assert frame.width == 1280
    assert frame.height == 720
    assert frame.annotations == []
    assert frame.image_load_error is not None
