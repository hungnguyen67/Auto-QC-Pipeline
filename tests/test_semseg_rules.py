from __future__ import annotations

import copy
import math
from pathlib import Path

import numpy as np
import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import (
    AnnotationRecord,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)
from qc_engine.rules import BaseRule, SemSegRule
from qc_engine.rules.base import empty_location

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "qc_config.yaml"
PROFILE_A = "cvat_bbox_polygon_polyline"
PROFILE_B = "cvat_semantic_seg"


@pytest.fixture
def qc_config() -> QCConfig:
    return load_config(CONFIG_PATH)


def _make_frame(
    annotations: list[AnnotationRecord] | None = None,
    *,
    width: int = 100,
    height: int = 100,
) -> FrameRecord:
    return FrameRecord(
        frame_id="frame_0001",
        image_path="frame_0001.png",
        width=width,
        height=height,
        annotations=annotations or [],
    )


def _rect_poly(x0: float, y0: float, x1: float, y1: float) -> PolygonGeometry:
    return PolygonGeometry(
        exterior=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        closed=True,
    )


def _make_poly_ann(
    ann_id: str,
    class_name: str,
    polygons: list[PolygonGeometry],
    *,
    z_order: int | None = 0,
    color_hex: str | None = None,
) -> AnnotationRecord:
    return AnnotationRecord(
        frame_id="frame_0001",
        annotation_id=ann_id,
        class_name=class_name,
        shape_type="polygon",
        polygons=polygons,
        z_order=z_order,
        color_hex=color_hex,
    )


def _make_mask_ann(
    ann_id: str,
    class_name: str,
    mask: np.ndarray,
    *,
    origin_xy: tuple[int, int] = (0, 0),
    z_order: int | None = 0,
    color_hex: str | None = None,
    full_size_wh: tuple[int, int] = (100, 100),
) -> AnnotationRecord:
    return AnnotationRecord(
        frame_id="frame_0001",
        annotation_id=ann_id,
        class_name=class_name,
        shape_type="mask",
        mask=MaskGeometry(mask=mask, origin_xy=origin_xy, full_size_wh=full_size_wh),
        z_order=z_order,
        color_hex=color_hex,
    )


def test_semseg_rule_skips_profile_a(qc_config: QCConfig) -> None:
    rule = SemSegRule()
    assert isinstance(rule, BaseRule)
    assert rule.rule_id == "semseg"

    a1 = _make_poly_ann("p1", "road", [_rect_poly(0, 0, 50, 50)], color_hex="#000000")
    a2 = _make_poly_ann("p2", "sidewalk", [_rect_poly(0, 0, 50, 50)], color_hex="#111111")
    frame = _make_frame([a1, a2], width=100, height=100)

    assert rule.evaluate(frame, qc_config, PROFILE_A) == []

    disabled_cfg = copy.deepcopy(qc_config)
    disabled_cfg.rules["semantic_seg_rules"]["enabled"] = False
    assert rule.evaluate(frame, disabled_cfg, PROFILE_B) == []


def test_color_map_mismatch_warning_and_case_insensitive_pass(qc_config: QCConfig) -> None:
    full_road = _make_poly_ann(
        "road_ok",
        "road",
        [_rect_poly(0, 0, 100, 100)],
        color_hex=" #804080 ",
    )
    sidewalk_lower = _make_poly_ann(
        "sw_ok",
        "sidewalk",
        [_rect_poly(0, 0, 100, 100)],
        z_order=1,
        color_hex="#f423e8",
    )
    bad_car = _make_poly_ann(
        "car_bad",
        "car",
        [_rect_poly(10, 10, 20, 20)],
        z_order=2,
        color_hex="#FFFFFF",
    )
    frame = _make_frame([full_road, sidewalk_lower, bad_car], width=100, height=100)

    errors = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    color_errors = [e for e in errors if e.error_type == "COLOR_MAP_MISMATCH"]

    assert len(color_errors) == 1
    err = color_errors[0]
    assert err.annotation_id == "car_bad"
    assert err.class_name == "car"
    assert err.severity == "WARNING"
    assert err.qc_category == "Taxonomy"
    assert err.guideline_ref == "Semantic Seg V1: Color Map"
    assert err.cvat_issue_type is None
    assert err.metrics == {
        "actual_color_hex": "#FFFFFF",
        "expected_color_hex": "#00008E",
    }


def test_semseg_class_overlap_same_z_order_error(qc_config: QCConfig) -> None:
    road = _make_poly_ann("r1", "road", [_rect_poly(0, 0, 60, 100)], z_order=0)
    sidewalk = _make_poly_ann("s1", "sidewalk", [_rect_poly(40, 0, 100, 100)], z_order=0)
    frame = _make_frame([road, sidewalk], width=100, height=100)

    errors = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    overlaps = [e for e in errors if e.error_type == "SEMSEG_CLASS_OVERLAP"]

    assert len(overlaps) == 1
    err = overlaps[0]
    assert err.severity == "ERROR"
    assert err.annotation_id == "r1"
    assert err.related_annotation_id == "s1"
    assert err.qc_category == "Instance_Overlap"
    assert err.cvat_issue_type is None
    assert err.guideline_ref == "Semantic Seg V1: Không chồng lấn"
    assert err.metrics["overlap_area_px2"] > 25.0
    assert err.metrics["z_order"] == 0


def test_semseg_class_overlap_different_z_order_respect_z_order_true_vs_false(
    qc_config: QCConfig,
) -> None:
    road = _make_poly_ann("r1", "road", [_rect_poly(0, 0, 100, 100)], z_order=0)
    car = _make_poly_ann("c1", "car", [_rect_poly(20, 20, 60, 60)], z_order=1)
    frame = _make_frame([road, car], width=100, height=100)

    errors_respect = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    assert [e for e in errors_respect if e.error_type == "SEMSEG_CLASS_OVERLAP"] == []

    cfg_no_z = copy.deepcopy(qc_config)
    cfg_no_z.rules["semantic_seg_rules"]["respect_z_order"] = False
    errors_ignore = SemSegRule().evaluate(frame, cfg_no_z, PROFILE_B)
    overlaps = [e for e in errors_ignore if e.error_type == "SEMSEG_CLASS_OVERLAP"]
    assert len(overlaps) == 1
    assert overlaps[0].severity == "ERROR"
    assert overlaps[0].metrics["overlap_area_px2"] > 25.0


def test_semseg_mask_with_offset_overlap(qc_config: QCConfig) -> None:
    mask_a = np.ones((30, 30), dtype=np.uint8)
    mask_b = np.ones((30, 30), dtype=np.uint8)
    mask_oob = np.ones((20, 20), dtype=np.uint8)

    # Overlap region: x in [20, 35), y in [20, 35) -> 15x15 = 225 px2 > 25
    ann_a = _make_mask_ann("m1", "road", mask_a, origin_xy=(5, 5), z_order=0)
    ann_b = _make_mask_ann("m2", "car", mask_b, origin_xy=(20, 20), z_order=0)
    # Clipped negative and overflowing masks should not raise
    ann_neg = _make_mask_ann("m_neg", "sky", mask_oob, origin_xy=(-10, -10), z_order=1)
    ann_over = _make_mask_ann("m_over", "building", mask_oob, origin_xy=(90, 90), z_order=2)
    ann_far = _make_mask_ann("m_far", "fence", mask_oob, origin_xy=(200, 200), z_order=3)

    frame = _make_frame([ann_a, ann_b, ann_neg, ann_over, ann_far], width=100, height=100)
    errors = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    overlaps = [e for e in errors if e.error_type == "SEMSEG_CLASS_OVERLAP"]

    assert len(overlaps) == 1
    assert overlaps[0].annotation_id == "m1"
    assert overlaps[0].related_annotation_id == "m2"
    assert overlaps[0].metrics["overlap_area_px2"] == 225.0


def test_instance_overlap_or_duplicate_same_class(qc_config: QCConfig) -> None:
    car1 = _make_poly_ann("c1", "car", [_rect_poly(10, 10, 50, 50)], z_order=0)
    car2 = _make_poly_ann("c2", "car", [_rect_poly(30, 30, 70, 70)], z_order=0)
    frame = _make_frame([car1, car2], width=100, height=100)

    errors = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    inst_overlaps = [e for e in errors if e.error_type == "INSTANCE_OVERLAP_OR_DUPLICATE"]
    class_overlaps = [e for e in errors if e.error_type == "SEMSEG_CLASS_OVERLAP"]

    assert class_overlaps == []
    assert len(inst_overlaps) == 1
    err = inst_overlaps[0]
    assert err.severity == "WARNING"
    assert err.annotation_id == "c1"
    assert err.related_annotation_id == "c2"
    assert err.qc_category == "Instance_Overlap"
    assert err.cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert err.guideline_ref == "Semantic Seg V1: Instance Overlap"
    assert err.metrics["overlap_area_px2"] > 25.0


def test_semseg_unlabeled_gaps_warning_and_empty_frame(qc_config: QCConfig) -> None:
    empty_frame = _make_frame([], width=100, height=100)
    errors = SemSegRule().evaluate(empty_frame, qc_config, PROFILE_B)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "SEMSEG_UNLABELED_GAPS"
    assert err.severity == "WARNING"
    assert err.annotation_id == "FRAME"
    assert err.class_name == "FRAME"
    assert err.qc_category == "Geometry"
    assert err.cvat_issue_type == "UNCERTAIN_SCOPE"
    assert err.guideline_ref == "Semantic Seg V1: Không bỏ sót pixel"
    assert err.location == empty_location()
    assert err.metrics == {
        "unlabeled_ratio": 1.0,
        "unlabeled_pixels": 10000,
        "total_pixels": 10000,
    }

    full_frame = _make_frame(
        [_make_poly_ann("r1", "road", [_rect_poly(0, 0, 100, 100)])],
        width=100,
        height=100,
    )
    full_errors = SemSegRule().evaluate(full_frame, qc_config, PROFILE_B)
    assert [e for e in full_errors if e.error_type == "SEMSEG_UNLABELED_GAPS"] == []


def test_semseg_non_finite_polygon_skipped_safely(qc_config: QCConfig) -> None:
    bad_poly = PolygonGeometry(
        exterior=[(math.nan, 0.0), (10.0, 0.0), (20.0, 20.0), (0.0, 20.0)],
        closed=True,
    )
    ann = _make_poly_ann("bad", "road", [bad_poly])
    frame = _make_frame([ann], width=100, height=100)

    errors = SemSegRule().evaluate(frame, qc_config, PROFILE_B)
    # Any non-finite vertex skips the entire polygon; frame remains unlabeled -> SEMSEG_UNLABELED_GAPS
    assert [e.error_type for e in errors] == ["SEMSEG_UNLABELED_GAPS"]
