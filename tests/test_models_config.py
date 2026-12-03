from __future__ import annotations

import hashlib
from dataclasses import FrozenInstanceError
from pathlib import Path

import numpy as np
import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import (
    AnnotationRecord,
    BBox,
    ErrorRecord,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)


def test_bbox_normal_and_frozen() -> None:
    bbox = BBox(x_min=10.0, y_min=20.0, x_max=50.0, y_max=80.0)
    assert bbox.width == pytest.approx(40.0)
    assert bbox.height == pytest.approx(60.0)
    assert bbox.area == pytest.approx(2400.0)

    with pytest.raises(FrozenInstanceError):
        bbox.x_min = 0.0  # type: ignore[misc]


@pytest.mark.parametrize(
    ("x_min", "y_min", "x_max", "y_max", "exp_w", "exp_h", "exp_area"),
    [
        (50.0, 20.0, 10.0, 80.0, -40.0, 60.0, 0.0),
        (10.0, 80.0, 50.0, 20.0, 40.0, -60.0, 0.0),
        (50.0, 80.0, 10.0, 20.0, -40.0, -60.0, 0.0),
        (10.0, 20.0, 10.0, 80.0, 0.0, 60.0, 0.0),
    ],
)
def test_bbox_inverted_and_degenerate(
    x_min: float,
    y_min: float,
    x_max: float,
    y_max: float,
    exp_w: float,
    exp_h: float,
    exp_area: float,
) -> None:
    bbox = BBox(x_min=x_min, y_min=y_min, x_max=x_max, y_max=y_max)
    assert bbox.width == pytest.approx(exp_w)
    assert bbox.height == pytest.approx(exp_h)
    assert bbox.area == pytest.approx(exp_area)


def test_geometry_and_record_defaults_isolated() -> None:
    p1 = PolygonGeometry(exterior=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)])
    p2 = PolygonGeometry(exterior=[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0)])
    p1.holes.append([(2.0, 2.0), (3.0, 2.0), (3.0, 3.0)])
    assert p1.closed is True
    assert p1.has_bezier is False
    assert p2.holes == []

    mask_arr = np.zeros((4, 4), dtype=np.uint8)
    mask_geom = MaskGeometry(mask=mask_arr, origin_xy=(10, 20), full_size_wh=(1280, 720))
    assert mask_geom.mask is mask_arr
    assert mask_geom.origin_xy == (10, 20)
    assert mask_geom.full_size_wh == (1280, 720)
    assert MaskGeometry().origin_xy == (0, 0)
    assert MaskGeometry().full_size_wh == (0, 0)

    a1 = AnnotationRecord(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(0.0, 0.0, 10.0, 10.0),
    )
    a2 = AnnotationRecord(
        frame_id="frame_001.jpg",
        annotation_id="ann_2",
        class_name="person",
        shape_type="bbox",
    )
    a1.attributes["occluded"] = True
    assert a1.source_format == "cvat_xml"
    assert a2.attributes == {}
    assert a2.polygons == []

    f1 = FrameRecord(frame_id="frame_001.jpg", image_path="img/frame_001.jpg", width=1280, height=720)
    f2 = FrameRecord(frame_id="frame_002.jpg", image_path=None, width=1280, height=720)
    f1.annotations.append(a1)
    assert f2.annotations == []
    assert f2.frame_attributes == {}

    e1 = ErrorRecord(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        class_name="car",
        error_type="bbox_out_of_bounds",
        severity="ERROR",
        message="BBox out of bounds",
        location={"x_min": -5.0},
    )
    e2 = ErrorRecord(
        frame_id="frame_001.jpg",
        annotation_id="ann_2",
        class_name="car",
        error_type="bbox_tiny",
        severity="WARNING",
        message="Tiny bbox",
        location={"width": 4.0},
    )
    e1.metrics["overflow_px"] = 5.0
    assert e1.qc_category == "Geometry"
    assert e2.metrics == {}


def test_load_repo_qc_config() -> None:
    config_path = Path("configs/qc_config.yaml")
    expected_sha = hashlib.sha256(config_path.read_bytes()).hexdigest()

    cfg = load_config("configs/qc_config.yaml")
    assert isinstance(cfg, QCConfig)
    assert cfg.config_sha256 == expected_sha
    assert len(cfg.config_sha256) == 64
    assert all(ch in "0123456789abcdef" for ch in cfg.config_sha256)

    assert len(cfg.profiles) == 3
    assert set(cfg.profiles.keys()) == {
        "cvat_bbox_polygon_polyline",
        "cvat_semantic_seg",
        "bdd100k",
    }

    default_profile = cfg.get_profile()
    assert len(default_profile["allowed_shapes_by_class"]) == 20
    assert cfg.get_profile("cvat_bbox_polygon_polyline") == default_profile
    assert "weather" in cfg.get_profile("bdd100k")["required_attributes"]["frame_required"]

    with pytest.raises((KeyError, ValueError)):
        cfg.get_profile("unknown_profile")

    assert cfg.get_rule("bbox_bounds")["enabled"] is True
    assert cfg.get_rule("nonexistent_rule") == {}


def test_load_config_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.yaml"
    with pytest.raises(FileNotFoundError):
        load_config(missing)


@pytest.mark.parametrize(
    "yaml_content",
    [
        "",
        "- just\n- a\n- list\n",
        "dataset:\n  profile: p\ngate: {}\nprofiles: {}\n",  # missing rules
        "dataset: {}\ngate: {}\nrules: {}\n",  # missing profiles
        "dataset: {}\nprofiles: {}\nrules: {}\n",  # missing gate
        "gate: {}\nprofiles: {}\nrules: {}\n",  # missing dataset
        "dataset: []\ngate: {}\nprofiles: {}\nrules: {}\n",  # invalid section type
        "dataset: {\n  unclosed: [1, 2\n",  # invalid YAML syntax
    ],
)
def test_load_config_invalid_raises_value_error(tmp_path: Path, yaml_content: str) -> None:
    bad_cfg = tmp_path / "bad_config.yaml"
    bad_cfg.write_text(yaml_content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_config(bad_cfg)
