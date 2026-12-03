from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import (
    AnnotationRecord,
    BBox,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)
from qc_engine.rules import BaseRule, MaskBBoxRule

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "qc_config.yaml"
PROFILE_C = "bdd100k_det_seg"


@pytest.fixture
def qc_config() -> QCConfig:
    return load_config(CONFIG_PATH)


def _make_frame(
    annotations: list[AnnotationRecord] | None = None,
    *,
    width: int = 1280,
    height: int = 720,
) -> FrameRecord:
    return FrameRecord(
        frame_id="frame_0001",
        image_path="frame_0001.jpg",
        width=width,
        height=height,
        annotations=annotations or [],
    )


def _rect_polygon(x1: float, y1: float, x2: float, y2: float) -> PolygonGeometry:
    return PolygonGeometry(
        exterior=[(x1, y1), (x2, y1), (x2, y2), (x1, y2)],
    )


def test_mask_bbox_rule_skips_when_no_pairs_or_disabled(qc_config: QCConfig) -> None:
    rule = MaskBBoxRule()
    assert isinstance(rule, BaseRule)
    assert rule.rule_id == "mask_bbox_alignment"

    # BBox-only frame (det_20)
    bbox_only = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="b1",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(10.0, 10.0, 100.0, 100.0),
    )
    assert rule.evaluate(_make_frame([bbox_only]), qc_config, PROFILE_C) == []

    # Mask-only frame (cvat_semantic_seg)
    mask_arr = np.ones((20, 20), dtype=np.uint8)
    mask_only = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="m1",
        class_name="road",
        shape_type="mask",
        mask=MaskGeometry(mask=mask_arr, origin_xy=(0, 0), full_size_wh=(1280, 720)),
    )
    assert rule.evaluate(_make_frame([mask_only]), qc_config, PROFILE_C) == []

    # Polygon-only frame without bbox or group_id
    poly_only = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="p1",
        class_name="car",
        shape_type="polygon",
        polygons=[_rect_polygon(10.0, 10.0, 100.0, 100.0)],
    )
    assert rule.evaluate(_make_frame([poly_only]), qc_config, PROFILE_C) == []

    # Disabled rule skips even a misaligned pair
    misaligned = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="pair_1",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(10.0, 10.0, 110.0, 110.0),
        polygons=[_rect_polygon(50.0, 50.0, 150.0, 150.0)],
    )
    qc_config.rules["mask_bbox_alignment"] = {
        **qc_config.rules.get("mask_bbox_alignment", {}),
        "enabled": False,
    }
    assert rule.evaluate(_make_frame([misaligned]), qc_config, PROFILE_C) == []


def test_mask_empty_emits_error(qc_config: QCConfig) -> None:
    rule = MaskBBoxRule()

    # Case A: single annotation with bbox and all-zero mask
    empty_mask_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ann_empty_mask",
        class_name="car",
        shape_type="mask",
        bbox=BBox(10.0, 20.0, 110.0, 120.0),
        mask=MaskGeometry(mask=np.zeros((100, 100), dtype=np.uint8), origin_xy=(10, 20)),
    )
    errors = rule.evaluate(_make_frame([empty_mask_ann]), qc_config, PROFILE_C)
    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "MASK_EMPTY"
    assert err.severity == "ERROR"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "FR-06: Mask Empty"
    assert err.cvat_issue_type is None
    assert err.annotation_id == "ann_empty_mask"
    assert err.location == {
        "bbox": [10.0, 20.0, 110.0, 120.0],
        "mask_bbox": None,
        "point": None,
    }

    # Case B: bbox paired via group_id with degenerate (<3 vertices) polygon
    bbox_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="bbox_g1",
        class_name="person",
        shape_type="bbox",
        bbox=BBox(50.0, 50.0, 90.0, 130.0),
        group_id="g1",
    )
    empty_poly_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="poly_g1",
        class_name="person",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(50.0, 50.0), (90.0, 50.0)])],
        group_id="g1",
    )
    errors_b = rule.evaluate(_make_frame([bbox_ann, empty_poly_ann]), qc_config, PROFILE_C)
    assert len(errors_b) == 1
    assert errors_b[0].error_type == "MASK_EMPTY"
    assert errors_b[0].annotation_id == "bbox_g1"


def test_mask_bbox_misaligned_error_and_warning_by_iou_and_edge_delta(
    qc_config: QCConfig,
) -> None:
    rule = MaskBBoxRule()

    # 1. Aligned large object (200x200) -> no error
    aligned = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="aligned",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 300.0, 300.0),
        polygons=[_rect_polygon(102.0, 101.0, 299.0, 298.0)],
    )
    assert rule.evaluate(_make_frame([aligned]), qc_config, PROFILE_C) == []

    # 2. WARNING by edge delta (> 5.0 px, <= 12.0 px) even though IoU >= 0.85
    # 200x200 bbox, polygon shifted right by 8 px -> inter=192*200, union=208*200 -> IoU=0.9231
    warn_by_delta = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="warn_delta",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 300.0, 300.0),
        polygons=[_rect_polygon(108.0, 100.0, 308.0, 300.0)],
    )
    errs_wd = rule.evaluate(_make_frame([warn_by_delta]), qc_config, PROFILE_C)
    assert len(errs_wd) == 1
    assert errs_wd[0].error_type == "MASK_BBOX_MISALIGNED"
    assert errs_wd[0].severity == "WARNING"
    assert errs_wd[0].qc_category == "Geometry"
    assert errs_wd[0].cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert errs_wd[0].guideline_ref == "FR-06: Mask-BBox Alignment"
    assert errs_wd[0].location == {
        "bbox": [100.0, 100.0, 300.0, 300.0],
        "mask_bbox": [108.0, 100.0, 308.0, 300.0],
        "point": None,
    }
    assert errs_wd[0].metrics["max_edge_delta_px"] == 8.0
    assert errs_wd[0].metrics["iou"] > 0.85

    # 3. ERROR by edge delta (> 12.0 px) even though IoU >= 0.85
    # 200x200 bbox, polygon shifted right by 15 px -> IoU=185/215=0.8605 >= 0.85, delta=15.0 > 12.0
    err_by_delta = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="err_delta",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 300.0, 300.0),
        polygons=[_rect_polygon(115.0, 100.0, 315.0, 300.0)],
    )
    errs_ed = rule.evaluate(_make_frame([err_by_delta]), qc_config, PROFILE_C)
    assert len(errs_ed) == 1
    assert errs_ed[0].error_type == "MASK_BBOX_MISALIGNED"
    assert errs_ed[0].severity == "ERROR"
    assert errs_ed[0].metrics["max_edge_delta_px"] == 15.0

    # 4. WARNING by IoU (< 0.85, >= 0.70) with small edge delta (<= 5.0 px)
    # 40x40 bbox (area=1600 > 1024), polygon inset by 2.5px on all sides -> 35x35=1225, IoU=1225/1600=0.7656
    warn_by_iou = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="warn_iou",
        class_name="traffic sign",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 140.0, 140.0),
        polygons=[_rect_polygon(102.5, 102.5, 137.5, 137.5)],
    )
    errs_wi = rule.evaluate(_make_frame([warn_by_iou]), qc_config, PROFILE_C)
    assert len(errs_wi) == 1
    assert errs_wi[0].severity == "WARNING"
    assert errs_wi[0].metrics["iou"] == pytest.approx(0.7656, abs=1e-4)
    assert errs_wi[0].metrics["max_edge_delta_px"] == 2.5

    # 5. ERROR by IoU (< 0.70)
    # 40x40 bbox, polygon 30x30 inside -> IoU = 900/1600 = 0.5625 < 0.70
    err_by_iou = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="err_iou",
        class_name="traffic sign",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 140.0, 140.0),
        polygons=[_rect_polygon(105.0, 105.0, 135.0, 135.0)],
    )
    errs_ei = rule.evaluate(_make_frame([err_by_iou]), qc_config, PROFILE_C)
    assert len(errs_ei) == 1
    assert errs_ei[0].severity == "ERROR"
    assert errs_ei[0].metrics["iou"] == pytest.approx(0.5625, abs=1e-4)


def test_small_object_pixel_jitter_ignored_vs_large_shift_flagged(
    qc_config: QCConfig,
) -> None:
    rule = MaskBBoxRule()

    # Small object (10x10 = 100 px^2 <= 1024): 2px jitter -> IoU=64/100=0.64 (< 0.70), delta=2.0 <= 3.0 -> ignored
    jitter_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="small_jitter",
        class_name="traffic light",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 110.0, 110.0),
        polygons=[_rect_polygon(102.0, 102.0, 110.0, 110.0)],
    )
    assert rule.evaluate(_make_frame([jitter_ann]), qc_config, PROFILE_C) == []

    # Small object (20x20 = 400 px^2 <= 1024): IoU=0.825 (< 0.85, >= 0.70), delta=3.5 > 3.0 -> WARNING
    small_warn = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="small_warn",
        class_name="traffic light",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 120.0, 120.0),
        polygons=[_rect_polygon(103.5, 100.0, 120.0, 120.0)],
    )
    errs_sw = rule.evaluate(_make_frame([small_warn]), qc_config, PROFILE_C)
    assert len(errs_sw) == 1
    assert errs_sw[0].severity == "WARNING"

    # Small object (10x10 = 100 px^2 <= 1024): 4px shift -> IoU=60/140=0.4286 < 0.70, delta=4.0 > 3.0 -> ERROR
    large_shift = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="small_shift",
        class_name="traffic light",
        shape_type="bbox",
        bbox=BBox(100.0, 100.0, 110.0, 110.0),
        polygons=[_rect_polygon(104.0, 100.0, 114.0, 110.0)],
    )
    errs_ls = rule.evaluate(_make_frame([large_shift]), qc_config, PROFILE_C)
    assert len(errs_ls) == 1
    assert errs_ls[0].error_type == "MASK_BBOX_MISALIGNED"
    assert errs_ls[0].severity == "ERROR"


def test_multi_fragment_polygon_and_mask_union_matches_bbox(
    qc_config: QCConfig,
) -> None:
    rule = MaskBBoxRule()

    # Multi-fragment polygon union via group_id (occluded car split into two halves)
    bbox_poly_group = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="car_bbox",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(10.0, 10.0, 50.0, 30.0),
        group_id="grp_poly",
    )
    frag_left = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="car_poly_1",
        class_name="car",
        shape_type="polygon",
        polygons=[_rect_polygon(10.0, 10.0, 25.0, 30.0)],
        group_id="grp_poly",
    )
    frag_right = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="car_poly_2",
        class_name="car",
        shape_type="polygon",
        polygons=[_rect_polygon(35.0, 10.0, 50.0, 30.0)],
        group_id="grp_poly",
    )

    # Multi-fragment mask union via group_id with origin_xy offsets
    bbox_mask_group = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ped_bbox",
        class_name="person",
        shape_type="bbox",
        bbox=BBox(100.0, 200.0, 140.0, 230.0),
        group_id="grp_mask",
    )
    mask_top = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ped_mask_1",
        class_name="person",
        shape_type="mask",
        mask=MaskGeometry(
            mask=np.ones((10, 40), dtype=np.uint8),
            origin_xy=(100, 200),
            full_size_wh=(1280, 720),
        ),
        group_id="grp_mask",
    )
    mask_bottom = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ped_mask_2",
        class_name="person",
        shape_type="mask",
        mask=MaskGeometry(
            mask=np.ones((10, 40), dtype=np.uint8),
            origin_xy=(100, 220),
            full_size_wh=(1280, 720),
        ),
        group_id="grp_mask",
    )

    frame = _make_frame(
        [bbox_poly_group, frag_left, frag_right, bbox_mask_group, mask_top, mask_bottom]
    )
    assert rule.evaluate(frame, qc_config, PROFILE_C) == []
