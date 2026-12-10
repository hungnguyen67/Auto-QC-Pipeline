from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.compare_baselines import main


def test_compare_baselines_cli_generates_csv_json_and_vietnamese_markdown(tmp_path: Path) -> None:
    out_dir = tmp_path / "benchmark_out"
    md_path = tmp_path / "BASELINE_VS_T022_REPORT.md"

    rc = main(
        [
            "--suites",
            "ts01,ts02,ts03",
            "--out-dir",
            str(out_dir),
            "--report-md",
            str(md_path),
        ]
    )
    assert rc == 0

    csv_path = out_dir / "baseline_comparison.csv"
    json_path = out_dir / "baseline_comparison.json"
    assert csv_path.is_file()
    assert json_path.is_file()
    assert md_path.is_file()

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    overall_systems = {row["system_name"] for row in payload["overall"]}
    assert overall_systems == {
        "B0_Manual_Checklist",
        "T022_AutoQC",
    }

    md_text = md_path.read_text(encoding="utf-8")
    assert "T022_AutoQC" in md_text
    assert "B0_Manual_Checklist" in md_text
    assert "Nguồn đo B0" in md_text
    assert "B1_Schema_Only" not in md_text
    assert "B2_Naive_Fixed_Threshold" not in md_text


def test_t022_achieves_high_f1_and_zero_hard_neg_fp(tmp_path: Path) -> None:
    out_dir = tmp_path / "benchmark_out"
    md_path = tmp_path / "REPORT.md"
    rc = main(
        [
            "--suites",
            "ts01,ts02,ts03",
            "--out-dir",
            str(out_dir),
            "--report-md",
            str(md_path),
        ]
    )
    assert rc == 0

    payload = json.loads((out_dir / "baseline_comparison.json").read_text(encoding="utf-8"))
    by_sys = {row["system_name"]: row for row in payload["overall"]}

    assert by_sys["T022_AutoQC"]["f1"] >= 0.90
    assert by_sys["T022_AutoQC"]["precision"] >= 0.90
    assert by_sys["T022_AutoQC"]["hard_neg_fp"] == 0


def test_compare_baselines_fallback_works_when_private_dir_missing(tmp_path: Path) -> None:
    empty_data_root = tmp_path / "missing_private"
    missing_bench = tmp_path / "missing_bench"
    out_dir = tmp_path / "fallback_out"
    md_path = tmp_path / "FALLBACK.md"

    rc = main(
        [
            "--suites",
            "all",
            "--data-root",
            str(empty_data_root),
            "--bench-dir",
            str(missing_bench),
            "--out-dir",
            str(out_dir),
            "--report-md",
            str(md_path),
        ]
    )
    assert rc == 0

    payload = json.loads((out_dir / "baseline_comparison.json").read_text(encoding="utf-8"))
    assert payload["used_synthetic_fallback"] is True
    by_sys = {row["system_name"]: row for row in payload["overall"]}
    assert set(by_sys) == {"B0_Manual_Checklist", "T022_AutoQC"}
    assert by_sys["T022_AutoQC"]["recall"] >= 0.90
    assert by_sys["T022_AutoQC"]["precision"] >= 0.90


def _write_pilot_real_fixture(base: Path) -> tuple[Path, Path, Path]:
    pilot_dir = base / "pilot_real"
    (pilot_dir / "images").mkdir(parents=True)
    for name in ("A01_test.jpg", "A02_test.jpg"):
        Image.new("RGB", (1280, 720), color=(20, 20, 20)).save(pilot_dir / "images" / name, format="JPEG")
    xml_content = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <image id="0" name="A01_test.jpg" width="1280" height="720">
    <box label="traffic_light" source="manual" occluded="0" xtl="100.0" ytl="100.0" xbr="106.0" ybr="112.0" z_order="0">
      <attribute name="color">red</attribute>
      <attribute name="type">vehicle</attribute>
      <attribute name="facing">front</attribute>
      <attribute name="edge_zone">false</attribute>
    </box>
  </image>
  <image id="1" name="A02_test.jpg" width="1280" height="720">
    <box label="traffic_sign" source="manual" occluded="0" xtl="200.0" ytl="100.0" xbr="203.0" ybr="103.0" z_order="0">
      <attribute name="group">warning</attribute>
      <attribute name="facing">front</attribute>
      <attribute name="edge_zone">false</attribute>
    </box>
  </image>
</annotations>
"""
    (pilot_dir / "annotations.xml").write_text(xml_content, encoding="utf-8")
    (pilot_dir / "MANIFEST_GROUNDTRUTH.csv").write_text(
        "anh,doi_tuong,loai_ca,ma_loi_ky_vong,muc_do,mo_ta_tieng_viet\n"
        "A01_test.jpg,TRAFFIC_LIGHT 0,Ca âm khó,KHONG_BAO_LOI,PASS,Đèn nhỏ hợp lệ\n"
        "A02_test.jpg,TRAFFIC_SIGN 1,Ca dương,BBOX_TOO_SMALL,WARNING,Biển báo nhiễu 3x3\n",
        encoding="utf-8-sig",
    )
    manual_log = pilot_dir / "manual_log.csv"
    manual_log.write_text(
        "reviewer_name,mode,suite_id,job_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes\n"
        "Tester,manual_only,TS_PILOT_REAL,JOB-001,2,100,1,1,1,Soi tay\n"
        "Tester,autoqc_assisted,TS_PILOT_REAL,JOB-001,2,25,1,1,0,AutoQC\n",
        encoding="utf-8",
    )
    guideline_path = pilot_dir / "GUIDELINE_TEST1.md"
    guideline_path.write_text(
        """# Pilot Real Guideline
```yaml
guideline:
  id: "test-pilot-real"
  version: "1.0"
  approval_status: "verified"
qc_config:
  dataset:
    profile: "cvat_bbox_polygon_polyline"
    format: "cvat_xml"
    expected_image_size: [1280, 720]
    verify_image_dimensions: true
  profiles:
    cvat_bbox_polygon_polyline:
      allowed_shapes_by_class:
        traffic_light: ["bbox"]
        traffic_sign: ["bbox"]
      required_attributes:
        frame_required: {}
        by_shape:
          bbox:
            occluded: "bool"
        by_class:
          traffic_light:
            color: ["red", "yellow", "green"]
            type: ["vehicle", "pedestrian"]
            facing: ["front", "side"]
            edge_zone: "bool"
          traffic_sign:
            group: ["warning", "prohibitory"]
            facing: ["front", "side"]
            edge_zone: "bool"
  rules:
    bbox_tiny:
      enabled: true
      min_width_px: 8.0
      min_height_px: 8.0
      min_area_px2: 64.0
      hard_noise_px: 2.0
      per_class_overrides:
        traffic_light: { min_width_px: 4.0, min_height_px: 6.0, min_area_px2: 24.0 }
        traffic_sign: { min_width_px: 5.0, min_height_px: 5.0, min_area_px2: 25.0 }
```
""",
        encoding="utf-8",
    )
    return pilot_dir, guideline_path, manual_log


def test_compare_baselines_pilot_real_with_guideline_and_manual_log(tmp_path: Path) -> None:
    pilot_dir, guideline_path, manual_log = _write_pilot_real_fixture(tmp_path)

    out_dir = tmp_path / "pilot_out"
    md_path = tmp_path / "PILOT_REPORT.md"
    rc = main(
        [
            "--suites",
            "pilot_real",
            "--pilot-dir",
            str(pilot_dir),
            "--guideline",
            str(guideline_path),
            "--manual-log",
            str(manual_log),
            "--out-dir",
            str(out_dir),
            "--report-md",
            str(md_path),
        ]
    )
    assert rc == 0

    payload = json.loads((out_dir / "baseline_comparison.json").read_text(encoding="utf-8"))
    assert payload["used_synthetic_fallback"] is False
    by_sys = {row["system_name"]: row for row in payload["overall"]}
    assert by_sys["B0_Manual_Checklist"]["manual_source_label"] == "[Đo thực tế]"
    assert by_sys["T022_AutoQC"]["manual_source_label"] == "[Đo thực tế]"
    assert by_sys["T022_AutoQC"]["speedup_vs_manual"] == 4.0
    assert by_sys["T022_AutoQC"]["hard_neg_fp"] == 0
    assert set(by_sys) == {"B0_Manual_Checklist", "T022_AutoQC"}
    assert payload["pilot_workflow_comparison"]["delta"]["speedup"] == 4.0
    assert payload["pilot_workflow_comparison"]["manual_only"]["returned_rounds_per_job"] == 1.0
    assert payload["pilot_workflow_comparison"]["autoqc_assisted"]["returned_rounds_per_job"] == 0.0
    assert payload["pilot_workflow_comparison"]["by_suite"][0]["job_id"] == "JOB-001"
    md_text = md_path.read_text(encoding="utf-8")
    assert "GUIDELINE_TEST1.md" in md_text
    assert "Auto-QC + Reviewer" in md_text


def test_compare_baselines_pilot_real_and_pilot_segment_together(tmp_path: Path) -> None:
    pilot_dir, guideline_path, manual_log_real = _write_pilot_real_fixture(tmp_path)

    seg_dir = tmp_path / "pilot_segment"
    (seg_dir / "images").mkdir(parents=True)
    Image.new("RGB", (640, 640), color=(30, 30, 30)).save(seg_dir / "images" / "S01.jpg", format="JPEG")
    seg_xml = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <image id="0" name="S01.jpg" width="640" height="640">
    <polygon label="Car" source="manual" occluded="0" points="100,100;200,200;200,100;100,200" z_order="0">
    </polygon>
  </image>
</annotations>
"""
    (seg_dir / "annotations.xml").write_text(seg_xml, encoding="utf-8")
    (seg_dir / "MANIFEST_GROUNDTRUTH.csv").write_text(
        "anh,doi_tuong,loai_ca,ma_loi_ky_vong,muc_do,mo_ta_tieng_viet\n"
        "S01.jpg,#0 Car,Ca dương,POLYGON_SELF_INTERSECTION,ERROR,Polygon bowtie tu cat\n",
        encoding="utf-8-sig",
    )
    manual_log_seg = seg_dir / "manual_log.csv"
    manual_log_seg.write_text(
        "reviewer_name,mode,suite_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes\n"
        "Tester,manual_only,TS_PILOT_SEGMENT,1,120,0,1,1,Soi tay seg\n"
        "Tester,autoqc_assisted,TS_PILOT_SEGMENT,1,40,1,1,0,AutoQC seg\n",
        encoding="utf-8",
    )
    seg_guideline = seg_dir / "GUIDELINE_PILOT_SEGMENT.md"
    seg_guideline.write_text(
        """# Pilot Segment Guideline
```yaml
guideline:
  id: "test-pilot-segment"
  version: "1.0"
  approval_status: "verified"
qc_config:
  dataset:
    profile: "cvat_semantic_seg"
    format: "cvat_xml"
    expected_image_size: [640, 640]
    verify_image_dimensions: true
  profiles:
    cvat_semantic_seg:
      allowed_shapes_by_class:
        Car: ["polygon", "mask"]
      color_map_hex:
        Car: "#FF3B30"
      required_attributes:
        frame_required: {}
        by_shape: {}
        by_class: {}
  rules:
    bbox_bounds:
      enabled: false
    bbox_tiny:
      enabled: false
    bbox_duplicate:
      enabled: false
    polyline_validity:
      enabled: false
    polygon_validity:
      enabled: true
      min_polygon_area_px2: 16.0
    semantic_seg_rules:
      enabled: true
      respect_z_order: true
      overlap_area_error_px2: 25.0
      unlabeled_ratio_warning: 1.0
      check_color_map: true
```
""",
        encoding="utf-8",
    )

    out_dir = tmp_path / "combined_out"
    md_path = tmp_path / "COMBINED_REPORT.md"
    rc = main(
        [
            "--suites",
            "pilot_real,pilot_segment",
            "--pilot-dir",
            str(pilot_dir),
            "--guideline",
            str(guideline_path),
            "--pilot-seg-dir",
            str(seg_dir),
            "--pilot-seg-guideline",
            str(seg_guideline),
            "--manual-log",
            f"{manual_log_real},{manual_log_seg}",
            "--out-dir",
            str(out_dir),
            "--report-md",
            str(md_path),
        ]
    )
    assert rc == 0

    payload = json.loads((out_dir / "baseline_comparison.json").read_text(encoding="utf-8"))
    assert [s["suite_id"] for s in payload["suites"]] == ["TS_PILOT_REAL", "TS_PILOT_SEGMENT"]
    assert len(payload["pilot_workflow_comparison"]["by_suite"]) == 2
    by_sys = {row["system_name"]: row for row in payload["overall"]}
    assert by_sys["B0_Manual_Checklist"]["manual_source_label"] == "[Đo thực tế]"
    assert by_sys["T022_AutoQC"]["manual_source_label"] == "[Đo thực tế]"
    md_text = md_path.read_text(encoding="utf-8")
    assert "TS_PILOT_REAL" in md_text and "TS_PILOT_SEGMENT" in md_text
    assert "GUIDELINE_PILOT_SEGMENT.md" in md_text
