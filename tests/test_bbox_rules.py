from __future__ import annotations

import math
from pathlib import Path

import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import AnnotationRecord, BBox, FrameRecord, PolygonGeometry
from qc_engine.rules import BBoxRule, BaseRule

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "qc_config.yaml"
PROFILE_A = "cvat_bbox_polygon_polyline"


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
        image_path="frame_0001.JPG",
        width=width,
        height=height,
        annotations=annotations or [],
    )


def _make_bbox_ann(
    ann_id: str = "ann_1",
    class_name: str = "car",
    bbox: BBox = BBox(100.0, 100.0, 200.0, 200.0),
    *,
    attributes: dict | None = None,
    track_id: str | None = None,
    z_order: int | None = None,
) -> AnnotationRecord:
    return AnnotationRecord(
        frame_id="frame_0001",
        annotation_id=ann_id,
        class_name=class_name,
        shape_type="bbox",
        bbox=bbox,
        attributes={"occluded": False, "truncated": False}
        if attributes is None
        else attributes,
        track_id=track_id,
        z_order=z_order,
    )


# ---------------------------------------------------------------------------
# Structure & Filtering
# ---------------------------------------------------------------------------


def test_bbox_rule_inherits_base_rule() -> None:
    rule = BBoxRule()
    assert isinstance(rule, BaseRule)


def test_non_bbox_annotations_are_ignored(qc_config: QCConfig) -> None:
    poly_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="poly_1",
        class_name="area/direct",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)])],
    )
    frame = _make_frame([poly_ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


# ---------------------------------------------------------------------------
# FR-01: Invalid Coords & Out of Bounds
# ---------------------------------------------------------------------------


def test_nan_coord_emits_invalid_coords_error(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(bbox=BBox(math.nan, 10.0, 50.0, 50.0))
    frame = _make_frame([ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_INVALID_COORDS"
    assert err.severity == "ERROR"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "BBox Coords"
    assert err.cvat_issue_type is None


def test_inverted_coords_emit_invalid_coords_error_and_skip_tiny_and_dup(
    qc_config: QCConfig,
) -> None:
    ann1 = _make_bbox_ann("ann_1", bbox=BBox(100.0, 10.0, 100.0, 50.0))
    ann2 = _make_bbox_ann("ann_2", bbox=BBox(200.0, 60.0, 220.0, 50.0))
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 2
    assert all(e.error_type == "BBOX_INVALID_COORDS" for e in errors)
    assert all(e.severity == "ERROR" for e in errors)


def test_out_of_bounds_over_tolerance_emits_error(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(bbox=BBox(-2.5, 10.0, 100.0, 100.0))
    frame = _make_frame([ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_OUT_OF_BOUNDS"
    assert err.severity == "ERROR"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "BBox Bounds"
    assert err.cvat_issue_type is None
    assert err.metrics["overshoot_px"] == pytest.approx(2.5)
    assert err.location == {
        "bbox": [-2.5, 10.0, 100.0, 100.0],
        "mask_bbox": None,
        "point": None,
    }


def test_out_of_bounds_within_tolerance_emits_warning(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(bbox=BBox(10.0, 10.0, 1280.8, 100.0))
    frame = _make_frame([ann], width=1280, height=720)
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_OUT_OF_BOUNDS"
    assert err.severity == "WARNING"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "BBox Bounds"
    assert err.cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert err.metrics["overshoot_px"] == pytest.approx(0.8)


def test_exact_frame_bounds_box_is_valid(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(bbox=BBox(0.0, 0.0, 1280.0, 720.0))
    frame = _make_frame([ann], width=1280, height=720)
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


# ---------------------------------------------------------------------------
# FR-02: Tiny Boxes & Click Noise
# ---------------------------------------------------------------------------


def test_click_noise_box_emits_too_small_error(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(bbox=BBox(100.0, 100.0, 102.0, 120.0))  # 2x20 px
    frame = _make_frame([ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_TOO_SMALL"
    assert err.severity == "ERROR"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "BBox Size"
    assert err.cvat_issue_type is None
    assert err.metrics == {"width": 2.0, "height": 20.0, "area": 40.0}


def test_small_car_5x5_emits_too_small_warning(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(class_name="car", bbox=BBox(100.0, 100.0, 105.0, 105.0))
    frame = _make_frame([ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_TOO_SMALL"
    assert err.severity == "WARNING"
    assert err.qc_category == "Geometry"
    assert err.guideline_ref == "BBox Size"
    assert err.cvat_issue_type == "LOW_VISIBILITY"
    assert err.metrics == {"width": 5.0, "height": 5.0, "area": 25.0}


def test_valid_traffic_light_6x10_uses_per_class_override(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(
        class_name="traffic light",
        bbox=BBox(100.0, 100.0, 106.0, 110.0),
    )
    frame = _make_frame([ann])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


# ---------------------------------------------------------------------------
# FR-03: Duplicate Same-Class & Duplicate Track ID
# ---------------------------------------------------------------------------


def test_copy_paste_duplicate_car_emits_error(qc_config: QCConfig) -> None:
    ann1 = _make_bbox_ann("ann_1", "car", BBox(100.0, 100.0, 200.0, 200.0))
    ann2 = _make_bbox_ann("ann_2", "car", BBox(101.0, 101.0, 201.0, 201.0))
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_DUPLICATE_SAME_CLASS"
    assert err.severity == "ERROR"
    assert err.qc_category == "Instance_Overlap"
    assert err.cvat_issue_type is None
    assert err.annotation_id == "ann_1"
    assert err.related_annotation_id == "ann_2"
    assert err.metrics["iou"] >= 0.90
    assert err.metrics["center_dist_ratio"] <= 0.10
    assert err.metrics["area_ratio"] >= 0.80


def test_duplicate_track_id_in_frame_emits_error(qc_config: QCConfig) -> None:
    ann1 = _make_bbox_ann("ann_1", "car", BBox(10.0, 10.0, 110.0, 110.0), track_id="trk_7")
    ann2 = _make_bbox_ann("ann_2", "car", BBox(300.0, 300.0, 400.0, 400.0), track_id="trk_7")
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "DUPLICATE_TRACK_ID_IN_FRAME"
    assert err.severity == "ERROR"
    assert err.qc_category == "Instance_Overlap"
    assert err.annotation_id == "ann_1"
    assert err.related_annotation_id == "ann_2"
    assert err.cvat_issue_type is None


def test_two_cars_iou_065_not_flagged_as_duplicate(qc_config: QCConfig) -> None:
    # Two 100x100 boxes shifted horizontally by ~21.2 px:
    # intersection = 78.8 * 100 = 7880, union = 20000 - 7880 = 12120 -> IoU ≈ 0.650
    ann1 = _make_bbox_ann("ann_1", "car", BBox(100.0, 100.0, 200.0, 200.0))
    ann2 = _make_bbox_ann("ann_2", "car", BBox(121.2, 100.0, 221.2, 200.0))
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


def test_occluded_overlapping_cars_downgraded_to_warning(qc_config: QCConfig) -> None:
    ann1 = _make_bbox_ann(
        "ann_1",
        "car",
        BBox(100.0, 100.0, 200.0, 200.0),
        attributes={"occluded": True, "truncated": False},
    )
    ann2 = _make_bbox_ann("ann_2", "car", BBox(101.0, 101.0, 201.0, 201.0))
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "BBOX_DUPLICATE_SAME_CLASS"
    assert err.severity == "WARNING"
    assert err.qc_category == "Instance_Overlap"
    assert err.cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert err.related_annotation_id == "ann_2"


def test_different_z_order_overlapping_cars_downgraded_to_warning(
    qc_config: QCConfig,
) -> None:
    ann1 = _make_bbox_ann("ann_1", "car", BBox(100.0, 100.0, 200.0, 200.0), z_order=0)
    ann2 = _make_bbox_ann("ann_2", "car", BBox(101.0, 101.0, 201.0, 201.0), z_order=1)
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    assert errors[0].error_type == "BBOX_DUPLICATE_SAME_CLASS"
    assert errors[0].severity == "WARNING"
    assert errors[0].cvat_issue_type == "UNCERTAIN_BOUNDARY"


def test_rider_overlapping_motorcycle_different_classes_no_error(
    qc_config: QCConfig,
) -> None:
    ann1 = _make_bbox_ann("ann_1", "rider", BBox(100.0, 100.0, 200.0, 200.0))
    ann2 = _make_bbox_ann("ann_2", "motorcycle", BBox(100.0, 100.0, 200.0, 200.0))
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


def test_distinct_track_ids_ignored_when_configured(qc_config: QCConfig) -> None:
    ann1 = _make_bbox_ann("ann_1", "car", BBox(100.0, 100.0, 200.0, 200.0), track_id="1")
    ann2 = _make_bbox_ann("ann_2", "car", BBox(100.0, 100.0, 200.0, 200.0), track_id="2")
    frame = _make_frame([ann1, ann2])
    errors = BBoxRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []
