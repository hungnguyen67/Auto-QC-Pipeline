from __future__ import annotations

import copy
import math
from pathlib import Path

import pytest

from qc_engine.config import QCConfig, load_config
from qc_engine.models import AnnotationRecord, BBox, FrameRecord, PolygonGeometry
from qc_engine.rules import BaseRule, PolygonRule, compute_repair_preview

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


def _make_poly_ann(
    ann_id: str = "poly_1",
    class_name: str = "area/direct",
    shape_type: str = "polygon",
    polygons: list[PolygonGeometry] | None = None,
) -> AnnotationRecord:
    return AnnotationRecord(
        frame_id="frame_0001",
        annotation_id=ann_id,
        class_name=class_name,
        shape_type=shape_type,  # type: ignore[arg-type]
        polygons=polygons or [],
    )


# ---------------------------------------------------------------------------
# Structure & Filtering
# ---------------------------------------------------------------------------


def test_polygon_rule_inherits_base_rule() -> None:
    rule = PolygonRule()
    assert isinstance(rule, BaseRule)


def test_non_polygon_polyline_annotations_are_ignored(qc_config: QCConfig) -> None:
    bbox_ann = AnnotationRecord(
        frame_id="frame_0001",
        annotation_id="bbox_1",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(10.0, 10.0, 100.0, 100.0),
    )
    frame = _make_frame([bbox_ann])
    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    assert errors == []


def test_disabled_rules_emit_nothing(qc_config: QCConfig) -> None:
    cfg = copy.deepcopy(qc_config)
    cfg.rules["polygon_validity"]["enabled"] = False
    cfg.rules["polyline_validity"]["enabled"] = False

    bowtie = _make_poly_ann(
        "p1",
        "area/direct",
        "polygon",
        [PolygonGeometry(exterior=[(100.0, 100.0), (200.0, 200.0), (200.0, 100.0), (100.0, 200.0)])],
    )
    closed_line = _make_poly_ann(
        "l1",
        "lane/single white",
        "polyline",
        [PolygonGeometry(exterior=[(10.0, 10.0), (50.0, 50.0)], closed=True)],
    )
    frame = _make_frame([bowtie, closed_line])
    assert PolygonRule().evaluate(frame, cfg, PROFILE_A) == []


# ---------------------------------------------------------------------------
# Polygon Positive Cases
# ---------------------------------------------------------------------------


def test_bowtie_polygon_emits_self_intersection_not_zero_area(qc_config: QCConfig) -> None:
    bowtie = PolygonGeometry(
        exterior=[(100.0, 100.0), (200.0, 200.0), (200.0, 100.0), (100.0, 200.0)]
    )
    ann = _make_poly_ann("bowtie_1", "area/direct", "polygon", [bowtie])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    error_types = [e.error_type for e in errors]

    assert "POLYGON_SELF_INTERSECTION" in error_types
    assert "POLYGON_ZERO_AREA" not in error_types

    self_int = next(e for e in errors if e.error_type == "POLYGON_SELF_INTERSECTION")
    assert self_int.severity == "ERROR"
    assert self_int.qc_category == "Geometry"
    assert self_int.cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert self_int.guideline_ref == "Polygon Validity"
    assert self_int.location["point"] == [150.0, 150.0]


def test_collinear_degenerate_polygon_emits_zero_area(qc_config: QCConfig) -> None:
    collinear = PolygonGeometry(
        exterior=[(10.0, 10.0), (50.0, 10.0), (100.0, 10.0)]
    )
    ann = _make_poly_ann("collinear_1", "area/direct", "polygon", [collinear])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    zero_errs = [e for e in errors if e.error_type == "POLYGON_ZERO_AREA"]
    assert len(zero_errs) == 1
    assert zero_errs[0].severity == "ERROR"
    assert zero_errs[0].qc_category == "Geometry"
    assert zero_errs[0].cvat_issue_type is None
    assert zero_errs[0].metrics["repaired_area_px2"] == 0.0


def test_tiny_polygon_below_min_area_emits_zero_area(qc_config: QCConfig) -> None:
    tiny = PolygonGeometry(
        exterior=[(10.0, 10.0), (12.0, 10.0), (12.0, 12.0), (10.0, 12.0)]
    )
    ann = _make_poly_ann("tiny_1", "area/direct", "polygon", [tiny])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    zero_errs = [e for e in errors if e.error_type == "POLYGON_ZERO_AREA"]
    assert len(zero_errs) == 1
    assert zero_errs[0].metrics["repaired_area_px2"] == pytest.approx(4.0)


def test_too_few_vertices_polygon_skips_shapely(qc_config: QCConfig) -> None:
    two_pts = PolygonGeometry(exterior=[(10.0, 10.0), (20.0, 20.0)])
    closed_two_pts = PolygonGeometry(exterior=[(10.0, 10.0), (20.0, 20.0), (10.0, 10.0)])
    ann = _make_poly_ann("few_1", "area/direct", "polygon", [two_pts, closed_two_pts])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    few_errs = [e for e in errors if e.error_type == "POLYGON_TOO_FEW_VERTICES"]
    assert len(few_errs) == 2
    assert all(e.severity == "ERROR" and e.qc_category == "Geometry" for e in few_errs)


def test_nan_inf_polygon_coords_skips_shapely(qc_config: QCConfig) -> None:
    nan_ext = PolygonGeometry(
        exterior=[(10.0, 10.0), (math.nan, 20.0), (30.0, 30.0)]
    )
    inf_hole = PolygonGeometry(
        exterior=[(10.0, 10.0), (100.0, 10.0), (100.0, 100.0), (10.0, 100.0)],
        holes=[[(20.0, 20.0), (30.0, math.inf), (30.0, 30.0)]],
    )
    ann = _make_poly_ann("nan_1", "area/direct", "polygon", [nan_ext, inf_hole])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    assert len(errors) == 2
    assert all(
        e.error_type == "POLYGON_INVALID_COORDS"
        and e.severity == "ERROR"
        and e.qc_category == "Geometry"
        and e.guideline_ref == "Polygon Coords"
        and e.cvat_issue_type is None
        for e in errors
    )


def test_repeated_consecutive_vertices_warning(qc_config: QCConfig) -> None:
    poly = PolygonGeometry(
        exterior=[
            (10.0, 10.0),
            (10.0, 10.0),
            (100.0, 10.0),
            (100.0, 100.0),
            (10.0, 100.0),
        ]
    )
    ann = _make_poly_ann("rep_1", "area/direct", "polygon", [poly])
    frame = _make_frame([ann])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    assert len(errors) == 1
    assert errors[0].error_type == "POLYGON_REPEATED_VERTICES"
    assert errors[0].severity == "WARNING"
    assert errors[0].qc_category == "Geometry"
    assert errors[0].guideline_ref == "Polygon Vertices"
    assert errors[0].cvat_issue_type is None


def test_polygon_out_of_bounds_error_and_warning(qc_config: QCConfig) -> None:
    # Overshoot > 1.0 px -> ERROR
    oob_err_poly = PolygonGeometry(
        exterior=[(-5.0, 10.0), (100.0, 10.0), (100.0, 100.0), (10.0, 100.0)]
    )
    # Overshoot <= 1.0 px -> WARNING
    oob_warn_poly = PolygonGeometry(
        exterior=[(10.0, 10.0), (1280.5, 10.0), (100.0, 100.0), (10.0, 100.0)]
    )
    ann_err = _make_poly_ann("oob_err", "area/direct", "polygon", [oob_err_poly])
    ann_warn = _make_poly_ann("oob_warn", "area/direct", "polygon", [oob_warn_poly])
    frame = _make_frame([ann_err, ann_warn])

    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    assert len(errors) == 2

    err_rec = next(e for e in errors if e.annotation_id == "oob_err")
    assert err_rec.error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert err_rec.severity == "ERROR"
    assert err_rec.cvat_issue_type is None

    warn_rec = next(e for e in errors if e.annotation_id == "oob_warn")
    assert warn_rec.error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert warn_rec.severity == "WARNING"
    assert warn_rec.cvat_issue_type == "UNCERTAIN_BOUNDARY"


# ---------------------------------------------------------------------------
# Polyline Positive Cases
# ---------------------------------------------------------------------------


def test_polyline_invalid_coords_and_bounds(qc_config: QCConfig) -> None:
    nan_line = PolygonGeometry(exterior=[(10.0, 10.0), (math.nan, 50.0)], closed=False)
    oob_err_line = PolygonGeometry(exterior=[(-5.0, 10.0), (50.0, 10.0)], closed=False)
    oob_warn_line = PolygonGeometry(exterior=[(10.0, -0.5), (50.0, 10.0)], closed=False)

    frame = _make_frame([
        _make_poly_ann("l_nan", "lane/single white", "polyline", [nan_line]),
        _make_poly_ann("l_oob_e", "lane/single white", "polyline", [oob_err_line]),
        _make_poly_ann("l_oob_w", "lane/single white", "polyline", [oob_warn_line]),
    ])
    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    by_id = {e.annotation_id: e for e in errors}

    assert by_id["l_nan"].error_type == "POLYGON_INVALID_COORDS"
    assert by_id["l_nan"].severity == "ERROR"

    assert by_id["l_oob_e"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["l_oob_e"].severity == "ERROR"

    assert by_id["l_oob_w"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["l_oob_w"].severity == "WARNING"
    assert by_id["l_oob_w"].cvat_issue_type == "UNCERTAIN_BOUNDARY"


def test_polyline_closed_single_vertex_short_and_jump(qc_config: QCConfig) -> None:
    closed_line = PolygonGeometry(exterior=[(10.0, 10.0), (100.0, 10.0)], closed=True)
    one_pt_line = PolygonGeometry(exterior=[(10.0, 10.0)], closed=False)
    short_line = PolygonGeometry(exterior=[(10.0, 10.0), (12.0, 10.0)], closed=False)
    # frame width is 1280; 0.6 * 1280 = 768.0 -> segment of 900 px triggers WARNING
    jump_line = PolygonGeometry(exterior=[(50.0, 100.0), (950.0, 100.0)], closed=False)

    frame = _make_frame([
        _make_poly_ann("l_closed", "lane/single white", "polyline", [closed_line]),
        _make_poly_ann("l_one", "lane/single white", "polyline", [one_pt_line]),
        _make_poly_ann("l_short", "lane/single white", "polyline", [short_line]),
        _make_poly_ann("l_jump", "lane/single white", "polyline", [jump_line]),
    ])
    errors = PolygonRule().evaluate(frame, qc_config, PROFILE_A)
    by_id = {e.annotation_id: e for e in errors}

    assert by_id["l_closed"].error_type == "POLYLINE_INVALID"
    assert by_id["l_closed"].severity == "ERROR"
    assert by_id["l_closed"].guideline_ref == "Polyline Lane"

    assert by_id["l_one"].error_type == "POLYLINE_INVALID"
    assert by_id["l_one"].severity == "ERROR"

    assert by_id["l_short"].error_type == "POLYLINE_INVALID"
    assert by_id["l_short"].severity == "ERROR"

    assert by_id["l_jump"].error_type == "POLYLINE_INVALID"
    assert by_id["l_jump"].severity == "WARNING"
    assert by_id["l_jump"].cvat_issue_type == "UNCERTAIN_BOUNDARY"
    assert by_id["l_jump"].metrics["max_segment_px"] == pytest.approx(900.0)
    assert by_id["l_jump"].metrics["ratio"] == pytest.approx(900.0 / 1280.0)


# ---------------------------------------------------------------------------
# Repair Preview
# ---------------------------------------------------------------------------


def test_compute_repair_preview_bowtie_returns_two_rings_without_mutation() -> None:
    original_ext = [(100.0, 100.0), (200.0, 200.0), (200.0, 100.0), (100.0, 200.0)]
    bowtie = PolygonGeometry(exterior=list(original_ext))

    rings = compute_repair_preview(bowtie)
    assert len(rings) == 2
    assert all(len(ring) >= 4 for ring in rings)
    assert bowtie.exterior == original_ext


def test_compute_repair_preview_degenerate_returns_empty() -> None:
    too_few = PolygonGeometry(exterior=[(10.0, 10.0), (math.nan, 20.0), (20.0, 20.0)])
    assert compute_repair_preview(too_few) == []


# ---------------------------------------------------------------------------
# Hard Negative Cases
# ---------------------------------------------------------------------------


def test_valid_concave_l_shape_polygon_passes(qc_config: QCConfig) -> None:
    l_shape = PolygonGeometry(
        exterior=[
            (100.0, 100.0),
            (300.0, 100.0),
            (300.0, 200.0),
            (200.0, 200.0),
            (200.0, 300.0),
            (100.0, 300.0),
        ]
    )
    ann = _make_poly_ann("l_shape", "area/direct", "polygon", [l_shape])
    assert PolygonRule().evaluate(_make_frame([ann]), qc_config, PROFILE_A) == []


def test_valid_polygon_with_hole_passes(qc_config: QCConfig) -> None:
    poly_with_hole = PolygonGeometry(
        exterior=[(100.0, 100.0), (400.0, 100.0), (400.0, 400.0), (100.0, 400.0)],
        holes=[[(200.0, 200.0), (300.0, 200.0), (300.0, 300.0), (200.0, 300.0)]],
    )
    ann = _make_poly_ann("hole_poly", "area/alternative", "polygon", [poly_with_hole])
    assert PolygonRule().evaluate(_make_frame([ann]), qc_config, PROFILE_A) == []


def test_valid_curved_polyline_passes(qc_config: QCConfig) -> None:
    lane = PolygonGeometry(
        exterior=[
            (200.0, 700.0),
            (240.0, 600.0),
            (290.0, 500.0),
            (350.0, 400.0),
            (420.0, 320.0),
        ],
        closed=False,
    )
    ann = _make_poly_ann("lane_1", "lane/single white", "polyline", [lane])
    assert PolygonRule().evaluate(_make_frame([ann]), qc_config, PROFILE_A) == []


def test_bounds_ignore_px_suppresses_subpixel_overshoot_for_polygon_and_polyline(
    qc_config: QCConfig,
) -> None:
    import copy
    from dataclasses import replace

    rules = copy.deepcopy(qc_config.rules)
    rules["polygon_validity"]["bounds_ignore_px"] = 1.0
    rules["polygon_validity"]["bounds_tolerance_px"] = 2.0
    cfg = replace(qc_config, rules=rules)

    # Sub-pixel overshoots (<= 1.0 px) must be ignored
    subpx_poly = PolygonGeometry(
        exterior=[(10.0, 10.0), (1280.81, 10.0), (100.0, 720.52), (10.0, 100.0)]
    )
    subpx_line = PolygonGeometry(exterior=[(1200.0, 10.0), (1280.64, 50.0)], closed=False)

    # Overshoot in (1.0, 2.0] -> WARNING
    warn_poly = PolygonGeometry(
        exterior=[(10.0, 10.0), (1281.5, 10.0), (100.0, 100.0), (10.0, 100.0)]
    )
    warn_line = PolygonGeometry(exterior=[(10.0, -1.5), (50.0, 10.0)], closed=False)

    # Overshoot > 2.0 -> ERROR
    err_poly = PolygonGeometry(
        exterior=[(-3.0, 10.0), (100.0, 10.0), (100.0, 100.0), (10.0, 100.0)]
    )
    err_line = PolygonGeometry(exterior=[(1200.0, 10.0), (1285.0, 50.0)], closed=False)

    frame = _make_frame([
        _make_poly_ann("p_subpx", "area/direct", "polygon", [subpx_poly]),
        _make_poly_ann("l_subpx", "lane/single white", "polyline", [subpx_line]),
        _make_poly_ann("p_warn", "area/direct", "polygon", [warn_poly]),
        _make_poly_ann("l_warn", "lane/single white", "polyline", [warn_line]),
        _make_poly_ann("p_err", "area/direct", "polygon", [err_poly]),
        _make_poly_ann("l_err", "lane/single white", "polyline", [err_line]),
    ])
    errors = PolygonRule().evaluate(frame, cfg, PROFILE_A)
    by_id = {e.annotation_id: e for e in errors}

    assert "p_subpx" not in by_id
    assert "l_subpx" not in by_id
    assert by_id["p_warn"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["p_warn"].severity == "WARNING"
    assert by_id["l_warn"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["l_warn"].severity == "WARNING"
    assert by_id["p_err"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["p_err"].severity == "ERROR"
    assert by_id["l_err"].error_type == "GEOMETRY_OUT_OF_BOUNDS"
    assert by_id["l_err"].severity == "ERROR"
