from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.compare_baselines import main as compare_main
from scripts.select_bdd100k_subset import select_subset


def _write_frame(root: Path, name: str, *, kind: str, index: int) -> dict:
    image_dir = root / "images/10k/val"
    mask_dir = root / "labels/ins_seg/bitmasks/val"
    image_dir.mkdir(parents=True, exist_ok=True)
    mask_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1280, 720), (index * 20, 40, 60)).save(image_dir / name, quality=95)
    rgba = np.zeros((720, 1280, 4), dtype=np.uint8)
    labels = []
    count = 5 if kind == "crowded" else 4 if kind == "classes" else 1
    category = "bus" if kind == "classes" else "car"
    for obj in range(count):
        x1 = 100 + obj * 40
        y1 = 100
        x2, y2 = x1 + 30, y1 + 40
        attrs = {"occluded": obj < 2, "truncated": False}
        if kind == "small":
            category, x2, y2 = "person", x1 + 12, y1 + 15
        if kind == "boundary":
            x1, y1, x2, y2 = 0, 100, 30, 140
            attrs["truncated"] = True
        labels.append({
            "id": obj + 1,
            "category": category if kind != "classes" else ["car", "bus", "truck", "person"][obj],
            "attributes": attrs,
            "box2d": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
        })
        category_id = obj + 1 if kind == "classes" else 3
        rgba[200:212, 200 + obj * 20:212 + obj * 20, 0] = category_id
        rgba[200:212, 200 + obj * 20:212 + obj * 20, 3] = obj + 1
    if kind == "adverse":
        attrs = {"weather": "rainy", "scene": "city street", "timeofday": "night"}
    else:
        attrs = {"weather": "clear", "scene": "residential", "timeofday": "daytime"}
    if kind == "fragmented":
        rgba[300:305, 300:305, 0] = 3
        rgba[310:315, 310:315, 0] = 3
        rgba[300:305, 300:305, 3] = 99
        rgba[310:315, 310:315, 3] = 99
    Image.fromarray(rgba, mode="RGBA").save(mask_dir / f"{Path(name).stem}.png")
    return {"name": name, "attributes": attrs, "labels": labels}


def _make_dataset(root: Path) -> None:
    (root / "labels/ins_seg/polygons").mkdir(parents=True, exist_ok=True)
    (root / "labels/det_20").mkdir(parents=True, exist_ok=True)
    rows = [
        _write_frame(root, "crowded.jpg", kind="crowded", index=1),
        _write_frame(root, "small.jpg", kind="small", index=2),
        _write_frame(root, "boundary.jpg", kind="boundary", index=3),
        _write_frame(root, "adverse.jpg", kind="adverse", index=4),
        _write_frame(root, "fragmented.jpg", kind="fragmented", index=5),
        _write_frame(root, "classes.jpg", kind="classes", index=6),
    ]
    (root / "labels/ins_seg/polygons/ins_seg_val.json").write_text(json.dumps(rows), encoding="utf-8")
    (root / "labels/det_20/det_val.json").write_text(json.dumps(rows), encoding="utf-8")


def test_selector_picks_disjoint_bucket_quota_and_writes_audit(tmp_path: Path) -> None:
    source = tmp_path / "source"
    output = tmp_path / "output"
    _make_dataset(source)
    audit = select_subset(source, output, target_per_bucket=1, seed=42, project_root=tmp_path)
    assert audit["selected_total"] == 6, audit
    assert all(value == 1 for value in audit["bucket_counts"].values())
    assert (output / "SELECTION_AUDIT.json").is_file()
    assert (output / "SELECTION_SUMMARY.md").is_file()
    assert len(list((output / "images").glob("*.jpg"))) == 6
    assert len(list((output / "ins_seg").glob("*.png"))) == 6


def test_selector_is_deterministic_for_same_seed(tmp_path: Path) -> None:
    source = tmp_path / "source"
    _make_dataset(source)
    a = select_subset(source, tmp_path / "a", target_per_bucket=1, seed=42, project_root=tmp_path)
    b = select_subset(source, tmp_path / "b", target_per_bucket=1, seed=42, project_root=tmp_path)
    assert a["selection_sha256"] == b["selection_sha256"]


def test_selector_does_not_fill_missing_bucket_by_duplicating_frames(tmp_path: Path) -> None:
    source = tmp_path / "source"
    _make_dataset(source)
    audit = select_subset(source, tmp_path / "output", target_per_bucket=2, seed=42, project_root=tmp_path)
    assert audit["selected_total"] < audit["target_total"]
    assert audit["shortfalls"]
    assert len(list((tmp_path / "output" / "images").glob("*.jpg"))) == audit["selected_total"]


def test_selected_bdd_pilot_runs_through_baseline_to_pilot_report(tmp_path: Path) -> None:
    source = tmp_path / "source"
    pilot = tmp_path / "pilot"
    _make_dataset(source)
    audit = select_subset(source, pilot, target_per_bucket=1, seed=42, project_root=tmp_path)
    selected = json.loads((pilot / "annotations.json").read_text(encoding="utf-8"))
    assert len(selected) == 6
    positive_frame = selected[0]["name"]
    (pilot / "MANIFEST_GROUNDTRUTH.csv").write_text(
        "tc_id,suite_id,frame_id,is_positive,expected_error_type,expected_severity,annotation_hint,source,description_vi\n"
        f"GT-1,TS_PILOT_BDD_VAL_300,{positive_frame},true,BBOX_TOO_SMALL,ERROR,,cross_review,Adjudicated\n"
        f"GT-2,TS_PILOT_BDD_VAL_300,{selected[1]['name']},false,NONE,PASS,FRAME,cross_review,Clean frame\n",
        encoding="utf-8",
    )
    (pilot / "manual_log.csv").write_text(
        "reviewer_name,mode,suite_id,job_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes\n"
        "A,manual_only,TS_PILOT_BDD_VAL_300,JOB-001,6,120,1,1,2,Manual\n"
        "B,autoqc_assisted,TS_PILOT_BDD_VAL_300,JOB-001,6,60,1,1,1,AutoQC plus review\n",
        encoding="utf-8",
    )
    out = tmp_path / "reports"
    report = out / "REPORT.md"
    rc = compare_main([
        "--suites", "pilot_bdd",
        "--pilot-bdd-dir", str(pilot),
        "--manual-log", str(pilot / "manual_log.csv"),
        "--out-dir", str(out),
        "--report-md", str(report),
    ])
    assert rc == 0
    payload = json.loads((out / "baseline_comparison.json").read_text(encoding="utf-8"))
    assert payload["used_synthetic_fallback"] is False
    assert payload["suites"][0]["frame_count"] == audit["selected_total"]
    workflow = payload["pilot_workflow_comparison"]
    assert workflow["delta"]["speedup"] == 2.0
    assert workflow["manual_only"]["returned_rounds_per_job"] == 2.0
    assert workflow["autoqc_assisted"]["returned_rounds_per_job"] == 1.0
    assert workflow["by_suite"][0]["job_id"] == "JOB-001"
    assert report.is_file()
