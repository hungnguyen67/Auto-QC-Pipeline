from __future__ import annotations

from pathlib import Path

import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import AnnotationRecord, BBox, FrameRecord, PolygonGeometry
from qc_engine.parsers import normalize_frames
from qc_engine.rules import AttributeRule, BaseRule, TaxonomyRule

CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "qc_config.yaml"
PROFILE_A = "cvat_bbox_polygon_polyline"


@pytest.fixture
def qc_config() -> QCConfig:
    return load_config(CONFIG_PATH)


def _make_valid_frame(
    annotations: list[AnnotationRecord] | None = None,
    *,
    image_path: str | None = "frame_0001.JPG",
    width: int = 1280,
    height: int = 720,
    actual_size_wh: tuple[int, int] | None = (1280, 720),
    image_load_error: str | None = None,
    frame_attributes: dict | None = None,
) -> FrameRecord:
    return FrameRecord(
        frame_id="frame_0001",
        image_path=image_path,
        width=width,
        height=height,
        frame_attributes=frame_attributes or {},
        annotations=annotations or [],
        image_load_error=image_load_error,
        actual_size_wh=actual_size_wh,
    )


def _make_bbox_ann(
    ann_id: str = "ann_1",
    class_name: str = "car",
    bbox: BBox = BBox(100.0, 100.0, 200.0, 200.0),
    attributes: dict | None = None,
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
    )


# ---------------------------------------------------------------------------
# BaseRule & Rule IDs
# ---------------------------------------------------------------------------


def test_rules_inherit_base_rule_and_expose_rule_ids() -> None:
    tax_rule = TaxonomyRule()
    attr_rule = AttributeRule()
    assert isinstance(tax_rule, BaseRule)
    assert isinstance(attr_rule, BaseRule)
    assert tax_rule.rule_id == "FR-00"
    assert attr_rule.rule_id == "FR-04"


# ---------------------------------------------------------------------------
# TaxonomyRule (FR-00) — Positive Cases
# ---------------------------------------------------------------------------


def test_taxonomy_invalid_class_name_person_in_profile_a(qc_config: QCConfig) -> None:
    frame = _make_valid_frame([_make_bbox_ann(class_name="person")])
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "INVALID_CLASS_NAME"
    assert err.severity == "ERROR"
    assert err.qc_category == "Taxonomy"
    assert err.cvat_issue_type == "UNCERTAIN_SCOPE"
    assert err.guideline_ref == "Taxonomy"
    assert err.annotation_id == "ann_1"
    assert err.class_name == "person"


def test_taxonomy_invalid_shape_for_class_car_as_polygon(qc_config: QCConfig) -> None:
    ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ann_poly_car",
        class_name="car",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(10.0, 10.0), (50.0, 10.0), (50.0, 50.0)], closed=True)],
    )
    frame = _make_valid_frame([ann])
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "INVALID_SHAPE_FOR_CLASS"
    assert err.severity == "ERROR"
    assert err.qc_category == "Taxonomy"
    assert err.cvat_issue_type is None
    assert err.guideline_ref == "Shape Spec"
    assert err.annotation_id == "ann_poly_car"


def test_taxonomy_invalid_shape_for_class_lane_single_white_as_polygon(
    qc_config: QCConfig,
) -> None:
    ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="ann_lane",
        class_name="lane/single white",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(10.0, 10.0), (50.0, 10.0), (50.0, 50.0)], closed=True)],
    )
    frame = _make_valid_frame([ann])
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    assert errors[0].error_type == "INVALID_SHAPE_FOR_CLASS"
    assert errors[0].severity == "ERROR"
    assert errors[0].guideline_ref == "Shape Spec"


def test_taxonomy_image_load_error_emits_image_spec_mismatch(qc_config: QCConfig) -> None:
    frame = _make_valid_frame(
        actual_size_wh=None,
        image_load_error="File not found: frame_0001.jpg",
    )
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "IMAGE_SPEC_MISMATCH"
    assert err.severity == "ERROR"
    assert err.annotation_id == "FRAME"
    assert err.class_name == "FRAME"
    assert err.qc_category == "Taxonomy"
    assert err.guideline_ref == "Image Spec"
    assert err.cvat_issue_type is None


def test_taxonomy_wrong_actual_image_size_emits_image_spec_mismatch(
    qc_config: QCConfig,
) -> None:
    frame = _make_valid_frame(
        width=1280,
        height=720,
        actual_size_wh=(640, 480),
    )
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "IMAGE_SPEC_MISMATCH"
    assert err.severity == "ERROR"
    assert err.annotation_id == "FRAME"
    assert err.class_name == "FRAME"
    assert err.qc_category == "Taxonomy"
    assert err.guideline_ref == "Image Spec"
    assert err.metrics["actual_size_wh"] == [640, 480]
    assert err.metrics["expected_size_wh"] == [1280, 720]
    assert err.metrics["metadata_size_wh"] == [1280, 720]


def test_taxonomy_disallowed_image_extension_emits_warning(qc_config: QCConfig) -> None:
    frame = _make_valid_frame(image_path="frame_0001.bmp")
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "IMAGE_SPEC_MISMATCH"
    assert err.severity == "WARNING"
    assert err.annotation_id == "FRAME"
    assert err.class_name == "FRAME"
    assert err.qc_category == "Taxonomy"
    assert err.guideline_ref == "Image Spec"


# ---------------------------------------------------------------------------
# TaxonomyRule (FR-00) — Hard Negative Cases
# ---------------------------------------------------------------------------


def test_taxonomy_all_20_profile_a_classes_with_valid_shapes_pass(
    qc_config: QCConfig,
) -> None:
    allowed = qc_config.get_profile(PROFILE_A)["allowed_shapes_by_class"]
    assert len(allowed) == 20

    annotations: list[AnnotationRecord] = []
    for idx, (cls_name, shapes) in enumerate(allowed.items()):
        shape = shapes[0]
        if shape == "bbox":
            annotations.append(
                _make_bbox_ann(ann_id=f"ann_{idx}", class_name=cls_name)
            )
        elif shape == "polygon":
            annotations.append(
                AnnotationRecord(
                    frame_id="frame_0001",
                    annotation_id=f"ann_{idx}",
                    class_name=cls_name,
                    shape_type="polygon",
                    polygons=[
                        PolygonGeometry(
                            exterior=[(10.0, 10.0), (50.0, 10.0), (50.0, 50.0)],
                            closed=True,
                        )
                    ],
                )
            )
        elif shape == "polyline":
            annotations.append(
                AnnotationRecord(
                    frame_id="frame_0001",
                    annotation_id=f"ann_{idx}",
                    class_name=cls_name,
                    shape_type="polyline",
                    polygons=[
                        PolygonGeometry(
                            exterior=[(10.0, 10.0), (100.0, 100.0)],
                            closed=False,
                        )
                    ],
                )
            )

    frame = _make_valid_frame(annotations, image_path="img_01.JPG", actual_size_wh=(1280, 720))
    errors = TaxonomyRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


# ---------------------------------------------------------------------------
# AttributeRule (FR-04) — Positive Cases
# ---------------------------------------------------------------------------


def test_attribute_missing_occluded_on_bbox(qc_config: QCConfig) -> None:
    frame = _make_valid_frame([_make_bbox_ann(attributes={"truncated": False})])
    errors = AttributeRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "MISSING_REQUIRED_ATTRIBUTE"
    assert err.severity == "ERROR"
    assert err.qc_category == "Attributes"
    assert err.cvat_issue_type == "ATTRIBUTE_CHECK"
    assert err.guideline_ref == "Required Attributes"
    assert "occluded" in err.message


def test_attribute_empty_string_or_none_is_missing(qc_config: QCConfig) -> None:
    ann_none = _make_bbox_ann(ann_id="a1", attributes={"occluded": None, "truncated": False})
    ann_empty = _make_bbox_ann(ann_id="a2", attributes={"occluded": "", "truncated": False})
    frame = _make_valid_frame([ann_none, ann_empty])
    errors = AttributeRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 2
    assert all(e.error_type == "MISSING_REQUIRED_ATTRIBUTE" for e in errors)


def test_attribute_non_bool_occluded_emits_invalid_attribute_value(
    qc_config: QCConfig,
) -> None:
    ann_str = _make_bbox_ann(ann_id="a1", attributes={"occluded": "true", "truncated": False})
    ann_int = _make_bbox_ann(ann_id="a2", attributes={"occluded": 1, "truncated": False})
    frame = _make_valid_frame([ann_str, ann_int])
    errors = AttributeRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 2
    for err in errors:
        assert err.error_type == "INVALID_ATTRIBUTE_VALUE"
        assert err.severity == "ERROR"
        assert err.qc_category == "Attributes"
        assert err.cvat_issue_type == "ATTRIBUTE_CHECK"


def test_attribute_frame_required_and_by_class_on_bdd100k_profile(
    qc_config: QCConfig,
) -> None:
    ann = _make_bbox_ann(
        class_name="traffic light",
        attributes={"occluded": False, "truncated": False, "trafficLightColor": "purple"},
    )
    frame = _make_valid_frame(
        [ann],
        frame_attributes={"weather": "clear", "scene": "city street"},  # missing timeofday
    )
    errors = AttributeRule().evaluate(frame, qc_config, "bdd100k")

    error_pairs = {(e.annotation_id, e.error_type) for e in errors}
    assert ("FRAME", "MISSING_REQUIRED_ATTRIBUTE") in error_pairs
    assert ("ann_1", "INVALID_ATTRIBUTE_VALUE") in error_pairs


@pytest.mark.parametrize(
    "bbox",
    [
        BBox(2.0, 100.0, 200.0, 200.0),    # touches left (<= 2.0)
        BBox(100.0, 1.5, 200.0, 200.0),    # touches top (<= 2.0)
        BBox(1000.0, 100.0, 1278.0, 200.0),  # touches right (>= 1280 - 2.0)
        BBox(100.0, 500.0, 200.0, 719.0),  # touches bottom (>= 720 - 2.0)
    ],
)
def test_attribute_boundary_touching_bbox_with_truncated_false_warns(
    qc_config: QCConfig, bbox: BBox
) -> None:
    ann = _make_bbox_ann(bbox=bbox, attributes={"occluded": False, "truncated": False})
    frame = _make_valid_frame([ann])
    errors = AttributeRule().evaluate(frame, qc_config, PROFILE_A)

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "TRUNCATED_BOUNDARY_MISMATCH"
    assert err.severity == "WARNING"
    assert err.qc_category == "Attributes"
    assert err.cvat_issue_type == "ATTRIBUTE_CHECK"
    assert err.guideline_ref == "BBox Guideline: Truncated"
    assert err.location == {
        "bbox": [bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max],
        "mask_bbox": None,
        "point": None,
    }


# ---------------------------------------------------------------------------
# AttributeRule (FR-04) — Hard Negative Cases
# ---------------------------------------------------------------------------


def test_attribute_center_box_truncated_false_passes(qc_config: QCConfig) -> None:
    ann = _make_bbox_ann(
        bbox=BBox(100.0, 100.0, 300.0, 300.0),
        attributes={"occluded": False, "truncated": False},
    )
    frame = _make_valid_frame([ann])
    assert AttributeRule().evaluate(frame, qc_config, PROFILE_A) == []


def test_attribute_boundary_touching_box_with_truncated_true_passes(
    qc_config: QCConfig,
) -> None:
    ann = _make_bbox_ann(
        bbox=BBox(0.0, 100.0, 200.0, 300.0),
        attributes={"occluded": False, "truncated": True},
    )
    frame = _make_valid_frame([ann])
    assert AttributeRule().evaluate(frame, qc_config, PROFILE_A) == []


def test_attribute_polygon_and_polyline_without_bbox_attrs_pass_in_profile_a(
    qc_config: QCConfig,
) -> None:
    poly = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="poly_1",
        class_name="area/direct",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(10.0, 10.0), (50.0, 10.0), (50.0, 50.0)], closed=True)],
        attributes={},
    )
    line = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="line_1",
        class_name="lane/single white",
        shape_type="polyline",
        polygons=[PolygonGeometry(exterior=[(10.0, 10.0), (100.0, 100.0)], closed=False)],
        attributes={},
    )
    frame = _make_valid_frame([poly, line])
    assert AttributeRule().evaluate(frame, qc_config, PROFILE_A) == []


def test_attribute_camelcase_schema_after_normalize_frames(qc_config: QCConfig) -> None:
    valid_ann = _make_bbox_ann(
        ann_id="tl_ok",
        class_name="traffic light",
        attributes={"occluded": False, "truncated": False, "trafficLightColor": "green"},
    )
    invalid_ann = _make_bbox_ann(
        ann_id="tl_bad",
        class_name="traffic light",
        attributes={"occluded": False, "truncated": False, "trafficLightColor": "purple"},
    )
    frame = _make_valid_frame(
        [valid_ann, invalid_ann],
        frame_attributes={"Weather": "clear", "Scene": "city street", "TimeOfDay": "daytime"},
    )
    normalized = normalize_frames([frame], qc_config)
    errors = AttributeRule().evaluate(normalized[0], qc_config, "bdd100k")

    assert len(errors) == 1
    err = errors[0]
    assert err.annotation_id == "tl_bad"
    assert err.error_type == "INVALID_ATTRIBUTE_VALUE"
    assert "trafficLightColor" in err.message
