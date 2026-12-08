from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from PIL import Image

from qc_engine import QCRunResult, cli, load_config, run_qc, write_reports
from qc_engine.models import FrameRecord
from qc_engine.rules.base import BaseRule

EXPECTED_CSV_COLUMNS = [
    "frame_id",
    "annotation_id",
    "related_annotation_id",
    "class_name",
    "error_type",
    "severity",
    "qc_category",
    "cvat_issue_type",
    "guideline_ref",
    "message",
    "loc_x_min",
    "loc_y_min",
    "loc_x_max",
    "loc_y_max",
    "loc_point_x",
    "loc_point_y",
    "metrics_json",
]

PROJECT_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "qc_config.yaml"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
STREAMLIT_APP = PROJECT_ROOT / "app" / "streamlit_app.py"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _create_jpg(path: Path, width: int = 1280, height: int = 720) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), color=(32, 64, 96))
    img.save(path, format="JPEG")


def _write_cvat_xml(
    xml_path: Path,
    images: list[dict[str, Any]],
) -> None:
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<annotations>", "  <version>1.1</version>"]
    for idx, img in enumerate(images):
        name = img["name"]
        w = img.get("width", 1280)
        h = img.get("height", 720)
        lines.append(f'  <image id="{idx}" name="{name}" width="{w}" height="{h}">')
        for box in img.get("boxes", []):
            label = box["label"]
            xtl = box["xtl"]
            ytl = box["ytl"]
            xbr = box["xbr"]
            ybr = box["ybr"]
            occluded = box.get("occluded", "false")
            truncated = box.get("truncated", "false")
            lines.append(
                f'    <box label="{label}" source="manual" occluded="0" '
                f'xtl="{xtl}" ytl="{ytl}" xbr="{xbr}" ybr="{ybr}" z_order="0">'
            )
            lines.append(f'      <attribute name="occluded">{occluded}</attribute>')
            lines.append(f'      <attribute name="truncated">{truncated}</attribute>')
            lines.append("    </box>")
        lines.append("  </image>")
    lines.append("</annotations>")
    xml_path.write_text("\n".join(lines), encoding="utf-8")


def _clean_box(xtl: float = 100.0, ytl: float = 100.0, xbr: float = 220.0, ybr: float = 220.0) -> dict[str, Any]:
    return {
        "label": "car",
        "xtl": xtl,
        "ytl": ytl,
        "xbr": xbr,
        "ybr": ybr,
        "occluded": "false",
        "truncated": "false",
    }


def test_e2e_clean_batch_releases(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_001.jpg")
    _create_jpg(images_dir / "frame_002.jpg")

    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(
        xml_path,
        [
            {"name": "frame_001.jpg", "boxes": [_clean_box()]},
            {"name": "frame_002.jpg", "boxes": [_clean_box(300.0, 200.0, 450.0, 340.0)]},
        ],
    )

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )

    assert exit_code == 0
    payload = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    assert payload["summary"]["gate_decision"] == "RELEASE"
    assert payload["summary"]["error_count"] == 0
    assert payload["summary"]["total_findings"] == 0
    assert payload["errors"] == []


def test_e2e_error_batch_rework_and_report_schemas(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_err.jpg")

    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(
        xml_path,
        [
            {
                "name": "frame_err.jpg",
                "boxes": [
                    {
                        "label": "car",
                        "xtl": -25.0,
                        "ytl": 100.0,
                        "xbr": 150.0,
                        "ybr": 220.0,
                        "occluded": "false",
                        "truncated": "false",
                    }
                ],
            }
        ],
    )

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )

    assert exit_code == 20

    csv_path = out_dir / "errors.csv"
    json_path = out_dir / "errors.json"
    assert csv_path.exists()
    assert json_path.exists()

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    assert list(df.columns) == EXPECTED_CSV_COLUMNS
    assert len(df) >= 1
    assert "ERROR" in set(df["severity"])

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0.0"
    assert isinstance(payload["generated_at_utc"], str)
    assert payload["generated_at_utc"].endswith("Z")
    assert payload["profile"] == "cvat_bbox_polygon_polyline"
    assert payload["dataset_format"] == "cvat_xml"
    assert len(payload["config_sha256"]) == 64
    assert payload["summary"]["gate_decision"] == "REWORK"
    assert payload["summary"]["error_count"] >= 1
    assert len(payload["errors"]) == len(df)

    first_err = payload["errors"][0]
    for key in (
        "frame_id",
        "annotation_id",
        "related_annotation_id",
        "class_name",
        "error_type",
        "severity",
        "qc_category",
        "cvat_issue_type",
        "guideline_ref",
        "message",
        "location",
        "metrics",
    ):
        assert key in first_err


def test_e2e_warning_hold_then_reviewed_release(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    images = []
    # 10 frames total; 1 frame has a WARNING (1/10 = 10% >= warn_ratio_hold 0.10 -> HOLD)
    for idx in range(10):
        name = f"frame_{idx:03d}.jpg"
        _create_jpg(images_dir / name)
        if idx == 0:
            # 6x20 box: width=6 < min_width_px=8.0, > hard_noise_px=2.0 -> BBOX_TOO_SMALL WARNING
            box = _clean_box(100.0, 100.0, 106.0, 120.0)
        else:
            box = _clean_box()
        images.append({"name": name, "boxes": [box]})

    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(xml_path, images)

    out_hold = tmp_path / "reports_hold"
    exit_hold = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_hold),
        ]
    )
    assert exit_hold == 10
    hold_payload = json.loads((out_hold / "errors.json").read_text(encoding="utf-8"))
    assert hold_payload["summary"]["gate_decision"] == "HOLD"
    assert hold_payload["summary"]["unreviewed_warning_count"] == 1

    # Now mark the warning as reviewed
    warn = hold_payload["errors"][0]
    reviewed_path = tmp_path / "reviewed_warnings.json"
    reviewed_path.write_text(
        json.dumps(
            {
                "reviewed": [
                    {
                        "frame_id": warn["frame_id"],
                        "annotation_id": warn["annotation_id"],
                        "error_type": warn["error_type"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    out_release = tmp_path / "reports_release"
    exit_release = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_release),
            "--reviewed",
            str(reviewed_path),
        ]
    )
    assert exit_release == 0
    rel_payload = json.loads((out_release / "errors.json").read_text(encoding="utf-8"))
    assert rel_payload["summary"]["gate_decision"] == "RELEASE"
    assert rel_payload["summary"]["unreviewed_warning_count"] == 0


def test_e2e_deterministic_csv_and_readonly_inputs(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    img_path = images_dir / "frame_001.jpg"
    _create_jpg(img_path)

    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(
        xml_path,
        [
            {
                "name": "frame_001.jpg",
                "boxes": [
                    _clean_box(100.0, 100.0, 106.0, 120.0),  # WARNING
                    _clean_box(-20.0, 100.0, 150.0, 220.0),  # ERROR
                ],
            }
        ],
    )

    xml_sha_before = _sha256(xml_path)
    img_sha_before = _sha256(img_path)

    out_1 = tmp_path / "out_1"
    out_2 = tmp_path / "out_2"
    code_1 = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_1),
        ]
    )
    code_2 = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_2),
        ]
    )

    assert code_1 == 20
    assert code_2 == 20
    assert (out_1 / "errors.csv").read_bytes() == (out_2 / "errors.csv").read_bytes()
    assert _sha256(xml_path) == xml_sha_before
    assert _sha256(img_path) == img_sha_before


def test_e2e_config_driven_min_width_px(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_001.jpg")

    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(
        xml_path,
        [
            {
                "name": "frame_001.jpg",
                "boxes": [_clean_box(100.0, 100.0, 106.0, 120.0)],  # width=6.0, height=20.0, area=120.0
            }
        ],
    )

    out_default = tmp_path / "out_default"
    code_default = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_default),
        ]
    )
    assert code_default == 10
    default_payload = json.loads((out_default / "errors.json").read_text(encoding="utf-8"))
    assert any(e["error_type"] == "BBOX_TOO_SMALL" for e in default_payload["errors"])

    # Modify min_width_px from 8.0 to 4.0 in a temporary config copy
    cfg_data = yaml.safe_load(PROJECT_CONFIG.read_text(encoding="utf-8"))
    cfg_data["rules"]["bbox_tiny"]["min_width_px"] = 4.0
    custom_cfg = tmp_path / "custom_qc_config.yaml"
    custom_cfg.write_text(yaml.safe_dump(cfg_data), encoding="utf-8")

    out_relaxed = tmp_path / "out_relaxed"
    code_relaxed = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(custom_cfg),
            "--out",
            str(out_relaxed),
        ]
    )
    assert code_relaxed == 0
    relaxed_payload = json.loads((out_relaxed / "errors.json").read_text(encoding="utf-8"))
    assert not any(e["error_type"] == "BBOX_TOO_SMALL" for e in relaxed_payload["errors"])


def test_e2e_missing_input_returns_exit_1(tmp_path: Path) -> None:
    missing_xml = tmp_path / "does_not_exist.xml"
    exit_code = cli.main(
        [
            "--input",
            str(missing_xml),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(tmp_path / "reports"),
        ]
    )
    assert exit_code == 1


class _CrashingRule(BaseRule):
    rule_id = "crashing_rule"

    def evaluate(self, frame: FrameRecord, config: Any, profile_name: str) -> list[Any]:
        raise RuntimeError("synthetic rule boom")


def test_run_qc_catches_rule_exception_as_rule_execution_error() -> None:
    config = load_config(PROJECT_CONFIG)
    frame = FrameRecord(frame_id="f_crash.jpg", image_path=None, width=1280, height=720)
    result = run_qc([frame], config, rules=[_CrashingRule()])

    assert isinstance(result, QCRunResult)
    assert result.gate_decision == "REWORK"
    assert result.exit_code == 20
    assert len(result.errors) == 1
    err = result.errors[0]
    assert err.error_type == "RULE_EXECUTION_ERROR"
    assert err.severity == "ERROR"
    assert err.qc_category == "Consistency"
    assert err.annotation_id == "FRAME"
    assert err.class_name == "FRAME"
    assert "synthetic rule boom" in err.message


def test_e2e_reviewed_warnings_list_format(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_001.jpg")
    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(
        xml_path,
        [{"name": "frame_001.jpg", "boxes": [_clean_box(100.0, 100.0, 106.0, 120.0)]}],
    )

    reviewed_path = tmp_path / "reviewed_list.json"
    reviewed_path.write_text(
        json.dumps(
            [
                {
                    "frame_id": "frame_001.jpg",
                    "annotation_id": "frame_001.jpg::shape_0",
                    "error_type": "BBOX_TOO_SMALL",
                }
            ]
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
            "--reviewed",
            str(reviewed_path),
        ]
    )
    assert exit_code == 0


def test_e2e_unsupported_format_returns_exit_1(tmp_path: Path) -> None:
    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(xml_path, [])
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--format",
            "coco",
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(tmp_path / "reports"),
        ]
    )
    assert exit_code == 1


def test_e2e_invalid_profile_returns_exit_1(tmp_path: Path, capsys: Any) -> None:
    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(xml_path, [])
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--profile",
            "unknown_profile_xyz",
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(tmp_path / "reports"),
        ]
    )
    assert exit_code == 1
    captured = capsys.readouterr()
    assert "unknown_profile_xyz" in captured.err


def test_e2e_nonexistent_images_dir_returns_exit_1(tmp_path: Path, capsys: Any) -> None:
    xml_path = tmp_path / "annotations.xml"
    _write_cvat_xml(xml_path, [])
    missing_images = tmp_path / "no_such_images_dir"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(missing_images),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(tmp_path / "reports"),
        ]
    )
    assert exit_code == 1
    captured = capsys.readouterr()
    assert "Images directory not found" in captured.err


def test_e2e_polygon_polyline_and_nan_box_produce_rfc8259_json(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_mix.jpg")

    xml_path = tmp_path / "annotations.xml"
    xml_path.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <image id="0" name="frame_mix.jpg" width="1280" height="720">
    <polygon label="area/direct" points="10,10;110,110;110,10;10,110" z_order="0" />
    <polyline label="lane/single white" points="100,200;105,200" z_order="0" />
    <box label="car" source="manual" occluded="0" xtl="NaN" ytl="100" xbr="200" ybr="220" z_order="0">
      <attribute name="occluded">false</attribute>
      <attribute name="truncated">false</attribute>
    </box>
  </image>
</annotations>
""",
        encoding="utf-8",
    )

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )
    assert exit_code == 20

    raw_json = (out_dir / "errors.json").read_text(encoding="utf-8")

    def _reject_non_rfc8259_constant(token: str) -> Any:
        raise ValueError(f"Non-RFC-8259 JSON constant found: {token}")

    payload = json.loads(raw_json, parse_constant=_reject_non_rfc8259_constant)
    assert payload["summary"]["total_annotations"] == 3
    error_types = {e["error_type"] for e in payload["errors"]}
    assert "POLYGON_SELF_INTERSECTION" in error_types
    assert "BBOX_INVALID_COORDS" in error_types

    df = pd.read_csv(out_dir / "errors.csv", encoding="utf-8-sig")
    bowtie_rows = df[df["error_type"] == "POLYGON_SELF_INTERSECTION"]
    assert len(bowtie_rows) == 1
    assert pd.notna(bowtie_rows.iloc[0]["loc_point_x"])
    assert pd.notna(bowtie_rows.iloc[0]["loc_point_y"])

    # Verify NaN box location was sanitized to null
    nan_box_errors = [
        e for e in payload["errors"] if e["error_type"] == "BBOX_INVALID_COORDS"
    ]
    assert len(nan_box_errors) == 1
    assert nan_box_errors[0]["location"] == {
        "bbox": None,
        "mask_bbox": None,
        "point": None,
    }


def test_e2e_profile_b_semantic_seg_pipeline(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "frame_seg.jpg", width=1280, height=720)

    xml_path = tmp_path / "annotations.xml"
    xml_path.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <meta>
    <task>
      <labels>
        <label><name>road</name><color>#804080</color></label>
        <label><name>sidewalk</name><color>#F423E8</color></label>
        <label><name>car</name><color>#00008E</color></label>
      </labels>
    </task>
  </meta>
  <image id="0" name="frame_seg.jpg" width="1280" height="720">
    <polygon label="road" source="manual" occluded="0" points="0,0;400,0;400,400;0,400" z_order="0"/>
    <polygon label="sidewalk" source="manual" occluded="0" points="300,0;700,0;700,400;300,400" z_order="0"/>
    <polygon label="car" source="manual" occluded="0" points="100,100;200,100;200,200;100,200" z_order="1"/>
  </image>
</annotations>
""",
        encoding="utf-8",
    )

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(xml_path),
            "--images",
            str(images_dir),
            "--format",
            "cvat_xml",
            "--profile",
            "cvat_semantic_seg",
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )

    assert exit_code == 20
    payload = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    assert payload["summary"]["gate_decision"] == "REWORK"

    error_types = {e["error_type"] for e in payload["errors"]}
    assert "SEMSEG_CLASS_OVERLAP" in error_types
    assert "SEMSEG_UNLABELED_GAPS" in error_types

    overlap_classes = {
        e["class_name"]
        for e in payload["errors"]
        if e["error_type"] == "SEMSEG_CLASS_OVERLAP"
    }
    assert "car" not in overlap_classes


def test_streamlit_app_profile_b_semantic_seg() -> None:
    """AppTest renders cvat_semantic_seg without exceptions and tab_stats handles non-bbox shapes."""
    import importlib.util
    import numpy as np
    from streamlit.testing.v1 import AppTest
    from qc_engine.models import AnnotationRecord, MaskGeometry, PolygonGeometry

    at = AppTest.from_file(STREAMLIT_APP, default_timeout=15)
    at.run()
    assert not at.exception

    at.sidebar.selectbox[0].select("cvat_semantic_seg").run()
    assert not at.exception
    assert len(at.tabs) == 3

    spec = importlib.util.spec_from_file_location("streamlit_app", STREAMLIT_APP)
    assert spec is not None and spec.loader is not None
    streamlit_app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(streamlit_app)

    poly_ann = AnnotationRecord(
        frame_id="f0",
        annotation_id="p1",
        class_name="road",
        shape_type="polygon",
        polygons=[PolygonGeometry(exterior=[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])],
    )
    mask_ann = AnnotationRecord(
        frame_id="f0",
        annotation_id="m1",
        class_name="sidewalk",
        shape_type="mask",
        mask=MaskGeometry(mask=np.ones((4, 5), dtype=bool), origin_xy=(0, 0)),
    )
    empty_ann = AnnotationRecord(
        frame_id="f0",
        annotation_id="e1",
        class_name="car",
        shape_type="points",
    )
    assert streamlit_app._annotation_area_px2(poly_ann) == 100.0
    assert streamlit_app._annotation_area_px2(mask_ann) == 20.0
    assert pd.isna(streamlit_app._annotation_area_px2(empty_ann))

    sdf = pd.DataFrame(
        [
            {"frame_id": "f0", "class_name": "road", "area_px2": streamlit_app._annotation_area_px2(poly_ann)},
            {"frame_id": "f0", "class_name": "sidewalk", "area_px2": streamlit_app._annotation_area_px2(mask_ann)},
            {"frame_id": "f0", "class_name": "car", "area_px2": streamlit_app._annotation_area_px2(empty_ann)},
        ]
    )
    sdf["area_px2"] = pd.to_numeric(sdf["area_px2"], errors="coerce")
    agg = sdf.groupby("class_name", as_index=False).agg(
        so_luong=("frame_id", "count"),
        dien_tich_trung_vi=("area_px2", "median"),
    )
    medians = dict(zip(agg["class_name"], agg["dien_tich_trung_vi"]))
    assert medians["road"] == 100.0
    assert medians["sidewalk"] == 20.0
    assert pd.isna(medians["car"])


def test_e2e_profile_c_bdd100k_det20_and_poly2d_pipeline(tmp_path: Path) -> None:
    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "bdd_001.jpg", width=1280, height=720)

    bdd_payload = [
        {
            "name": "bdd_001.jpg",
            "attributes": {
                "weather": "undefined",
                "scene": "city street",
                "timeofday": "daytime",
            },
            "labels": [
                {
                    "id": "tl1",
                    "category": "traffic light",
                    "attributes": {"occluded": False, "truncated": False},
                    "box2d": {"x1": 100.0, "y1": 80.0, "x2": 140.0, "y2": 150.0},
                },
                {
                    "id": "da1",
                    "category": "drivable area",
                    "attributes": {"areaType": "direct"},
                    "poly2d": [
                        {
                            "vertices": [
                                [100.0, 500.0],
                                [200.0, 450.0],
                                [300.0, 450.0],
                                [400.0, 500.0],
                                [400.0, 650.0],
                                [100.0, 650.0],
                            ],
                            "types": "LCCLLL",
                            "closed": True,
                        }
                    ],
                },
                {
                    "id": "ln1",
                    "category": "lane",
                    "attributes": {},
                    "poly2d": [
                        {
                            "vertices": [
                                [500.0, 700.0],
                                [600.0, 500.0],
                                [640.0, 400.0],
                            ],
                            "types": "LLL",
                            "closed": False,
                        }
                    ],
                },
            ],
        }
    ]
    json_path = tmp_path / "bdd100k_labels.json"
    json_path.write_text(json.dumps(bdd_payload), encoding="utf-8")

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(json_path),
            "--images",
            str(images_dir),
            "--format",
            "bdd100k",
            "--profile",
            "bdd100k",
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )

    assert exit_code == 20
    payload = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    assert payload["summary"]["gate_decision"] == "REWORK"
    assert payload["profile"] == "bdd100k"
    assert payload["dataset_format"] == "bdd100k"
    assert any(
        e["error_type"] == "MISSING_REQUIRED_ATTRIBUTE"
        and "trafficLightColor" in e["message"]
        for e in payload["errors"]
    )
    assert not any("weather" in e["message"] for e in payload["errors"])


def test_streamlit_app_profile_c_bdd100k(tmp_path: Path) -> None:
    """run_qc_pipeline_cached and AppTest support bdd100k format and profile."""
    import hashlib
    import importlib.util
    from streamlit.testing.v1 import AppTest

    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "bdd_st.jpg", width=1280, height=720)
    bdd_bytes = json.dumps(
        [
            {
                "name": "bdd_st.jpg",
                "attributes": {
                    "weather": "undefined",
                    "scene": "city street",
                    "timeofday": "daytime",
                },
                "labels": [
                    {
                        "id": "tl1",
                        "category": "traffic light",
                        "attributes": {"occluded": False, "truncated": False},
                        "box2d": {"x1": 100.0, "y1": 80.0, "x2": 140.0, "y2": 150.0},
                    }
                ],
            }
        ]
    ).encode("utf-8")

    spec = importlib.util.spec_from_file_location("streamlit_app", Path("app/streamlit_app.py"))
    assert spec is not None and spec.loader is not None
    streamlit_app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(streamlit_app)

    cfg = load_config(PROJECT_CONFIG)
    cfg_json = json.dumps(cfg.raw, sort_keys=True)
    frames, result = streamlit_app.run_qc_pipeline_cached(
        xml_bytes=bdd_bytes,
        xml_sha256=hashlib.sha256(bdd_bytes).hexdigest(),
        profile_name="bdd100k",
        config_json=cfg_json,
        config_sha256=cfg.config_sha256,
        images_dir_str=str(images_dir),
        dataset_format="bdd100k",
    )
    assert len(frames) == 1
    assert result.profile == "bdd100k"
    assert result.dataset_format == "bdd100k"
    assert result.exit_code == 20

    at = AppTest.from_file(STREAMLIT_APP, default_timeout=15)
    at.run()
    assert not at.exception

    at.sidebar.selectbox[0].select("bdd100k").run()
    assert not at.exception
    at.sidebar.selectbox[1].select("bdd100k").run()
    assert not at.exception


def test_e2e_profile_c_bdd100k_ins_seg_alignment(tmp_path: Path) -> None:
    """BDD100K CLI pairs box2d with mapped 10K ins_seg mask and triggers MaskBBoxRule."""
    import numpy as np

    images_dir = tmp_path / "images"
    _create_jpg(images_dir / "ins_001.jpg", width=1280, height=720)

    ins_seg_dir = tmp_path / "ins_seg"
    ins_seg_dir.mkdir()
    # Category 3 ("car"), instance_id = (B=0 << 8) | A=1 = 1
    # BBox is [100, 100, 300, 300], mask is shifted right by 30px -> [130, 100, 330, 300]
    rgba = np.zeros((720, 1280, 4), dtype=np.uint8)
    rgba[100:300, 130:330] = [3, 0, 0, 1]
    Image.fromarray(rgba).save(ins_seg_dir / "ins_001.png")

    bdd_payload = [
        {
            "name": "ins_001.jpg",
            "width": 1280,
            "height": 720,
            "attributes": {
                "weather": "clear",
                "scene": "city street",
                "timeofday": "daytime",
            },
            "labels": [
                {
                    "id": "1",
                    "category": "car",
                    "attributes": {"occluded": False, "truncated": False},
                    "box2d": {"x1": 100.0, "y1": 100.0, "x2": 300.0, "y2": 300.0},
                }
            ],
        }
    ]
    json_path = tmp_path / "bdd100k_ins.json"
    json_path.write_text(json.dumps(bdd_payload), encoding="utf-8")

    out_dir = tmp_path / "reports"
    exit_code = cli.main(
        [
            "--input",
            str(json_path),
            "--images",
            str(images_dir),
            "--ins-seg-dir",
            str(ins_seg_dir),
            "--format",
            "bdd100k",
            "--profile",
            "bdd100k",
            "--config",
            str(PROJECT_CONFIG),
            "--out",
            str(out_dir),
        ]
    )

    assert exit_code == 20
    payload = json.loads((out_dir / "errors.json").read_text(encoding="utf-8"))
    assert any(e["error_type"] == "MASK_BBOX_MISALIGNED" for e in payload["errors"])
    assert not any(e["error_type"] == "INVALID_CLASS_NAME" for e in payload["errors"])
