from __future__ import annotations

from pathlib import Path

import numpy as np

from qc_engine.config import load_config
from qc_engine.engine import run_qc
from qc_engine.models import (
    AnnotationRecord,
    BBox,
    ErrorRecord,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser
from qc_engine.parsers.normalizer import normalize_frames
from qc_engine.visualizer import draw_overlay


def test_draw_overlay_on_demo_sample_bowtie_and_zoom() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    demo_xml = repo_root / "tests" / "fixtures" / "demo_sample" / "annotations.xml"
    demo_imgs = repo_root / "tests" / "fixtures" / "demo_sample" / "images"
    cfg = load_config(repo_root / "configs" / "qc_config.yaml")

    frames = normalize_frames(CVATXMLParser().parse(demo_xml, images_dir=demo_imgs), cfg)
    result = run_qc(frames, cfg, profile_name="cvat_bbox_polygon_polyline")

    error_types = {e.error_type for e in result.errors}
    assert "BBOX_OUT_OF_BOUNDS" in error_types
    assert "POLYGON_SELF_INTERSECTION" in error_types
    assert "INVALID_CLASS_NAME" in error_types
    assert "TRUNCATED_BOUNDARY_MISMATCH" in error_types
    assert result.gate_decision == "REWORK"

    bowtie_err = next(e for e in result.errors if e.error_type == "POLYGON_SELF_INTERSECTION")
    bowtie_frame = next(f for f in frames if f.frame_id == bowtie_err.frame_id)

    full_rgb = draw_overlay(
        Path(bowtie_frame.image_path) if bowtie_frame.image_path else None,
        bowtie_frame,
        bowtie_err,
        show_all=True,
        show_repair=True,
        zoom_crop=False,
    )
    assert isinstance(full_rgb, np.ndarray)
    assert full_rgb.shape == (720, 1280, 3)

    cropped_rgb = draw_overlay(
        Path(bowtie_frame.image_path) if bowtie_frame.image_path else None,
        bowtie_frame,
        bowtie_err,
        show_all=True,
        show_repair=True,
        zoom_crop=True,
    )
    assert cropped_rgb.shape[0] < 720 and cropped_rgb.shape[1] < 1280
    assert cropped_rgb.shape[2] == 3


def test_draw_overlay_missing_image_fallback_and_bbox() -> None:
    ann = AnnotationRecord(
        frame_id="missing.jpg",
        annotation_id="missing.jpg::shape_0",
        class_name="car",
        shape_type="bbox",
        bbox=BBox(10.0, 20.0, 110.0, 120.0),
    )
    frame = FrameRecord(frame_id="missing.jpg", image_path=None, width=640, height=480, annotations=[ann])
    err = ErrorRecord(
        frame_id="missing.jpg",
        annotation_id=ann.annotation_id,
        class_name="car",
        error_type="BBOX_TOO_SMALL",
        severity="WARNING",
        message="small",
        location={"bbox": [10.0, 20.0, 110.0, 120.0], "mask_bbox": None, "point": None},
    )
    rgb = draw_overlay(None, frame, err, show_all=True, show_repair=False, zoom_crop=False)
    assert rgb.shape == (480, 640, 3)


def test_draw_overlay_semantic_seg_mask_with_color_map() -> None:
    mask_ann = AnnotationRecord(
        frame_id="seg.jpg",
        annotation_id="seg.jpg::shape_0",
        class_name="road",
        shape_type="mask",
        mask=MaskGeometry(
            mask=np.ones((40, 50), dtype=np.uint8),
            origin_xy=(10, 20),
            full_size_wh=(200, 150),
        ),
        color_hex="#804080",
    )
    frame = FrameRecord(
        frame_id="seg.jpg",
        image_path=None,
        width=200,
        height=150,
        annotations=[mask_ann],
    )
    err = ErrorRecord(
        frame_id="seg.jpg",
        annotation_id=mask_ann.annotation_id,
        class_name="road",
        error_type="SEMSEG_CLASS_OVERLAP",
        severity="ERROR",
        message="overlap",
        location={"bbox": None, "mask_bbox": None, "point": None},
    )
    rgb = draw_overlay(
        None,
        frame,
        err,
        show_all=True,
        show_repair=False,
        zoom_crop=True,
        color_map_hex={"road": "#804080"},
    )
    assert rgb.ndim == 3 and rgb.shape[2] == 3
    assert rgb.shape[0] <= 150 and rgb.shape[1] < 200
    # Pixels inside the mask region (x in [10, 60), y in [20, 60)) should be blended (not pure fallback)
    fallback_rgb = np.array([15, 20, 26], dtype=np.uint8)
    assert not np.array_equal(rgb[35, 35], fallback_rgb)
