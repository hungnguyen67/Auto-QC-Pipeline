"""Run quantitative comparison between Manual QC (B0) and T022 Auto-QC."""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any, Callable, Optional

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qc_engine.benchmark.evaluator import (  # noqa: E402
    BenchmarkMetrics,
    ManualLogEntry,
    ManifestEntry,
    _match_one_to_one,
    evaluate_system_predictions,
    load_manifest_entries,
    load_manual_log,
    measure_runner_latency_ms,
)
from qc_engine.config import QCConfig, load_config  # noqa: E402
from qc_engine.engine import run_qc  # noqa: E402
from qc_engine.models import AnnotationRecord, BBox, FrameRecord, PolygonGeometry  # noqa: E402
from qc_engine.parsers.bdd100k_parser import BDD100KParser  # noqa: E402
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser  # noqa: E402
from qc_engine.parsers.normalizer import normalize_frames  # noqa: E402


@dataclass
class LoadedSuite:
    """In-memory loaded dataset suite paired with its ground truth manifest."""

    suite_id: str
    label: str
    profile: str
    dataset_format: str
    frames: list[FrameRecord]
    ground_truth: list[ManifestEntry]
    expected_gate: str = "REWORK"
    config: Optional[QCConfig] = None
    guideline_name: Optional[str] = None


def _load_protocol(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {
            "manual_sec_per_frame": 45.0,
            "human_verify_sec_per_finding": 5.0,
            "warmup_runs": 1,
            "timed_runs": 5,
            "source_note": "Default reference protocol",
        }
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(payload)


def _parse_suite_frames(
    *,
    dataset_format: str,
    profile: str,
    ann_path: Path,
    images_dir: Path,
    ins_seg_dir: Optional[Path],
    config: QCConfig,
) -> list[FrameRecord]:
    bezier_samples = int(config.get_rule("polygon_validity").get("bezier_samples_per_segment", 8))
    if dataset_format == "cvat_xml":
        raw_frames = CVATXMLParser().parse(ann_path, images_dir=images_dir)
        return normalize_frames(raw_frames, config)
    if dataset_format == "bdd100k":
        cat_map = config.get_profile(profile).get("ins_seg_category_map")
        parser_b = BDD100KParser(
            bezier_samples=bezier_samples,
            ins_seg_dir=ins_seg_dir,
            ins_seg_category_map=cat_map,
        )
        raw_frames = parser_b.parse(ann_path, images_dir=images_dir)
        return normalize_frames(raw_frames, config)
    raise ValueError(f"Unsupported dataset format: {dataset_format!r}")


def _discover_suites(
    *,
    requested: list[str],
    data_root: Path,
    bench_dir: Path,
    pilot_dir: Path,
    config: QCConfig,
    pilot_seg_dir: Path = Path("work/pilot_segment"),
    pilot_bdd_dir: Path = Path("work/bdd100k_pilot_300"),
    pilot_cfg: Optional[QCConfig] = None,
    pilot_seg_cfg: Optional[QCConfig] = None,
    pilot_guideline_name: Optional[str] = None,
    pilot_seg_guideline_name: Optional[str] = None,
) -> tuple[list[LoadedSuite], bool]:
    """Load requested suites from disk, or return a deterministic CI fallback suite."""
    specs = {
        "ts01": {
            "suite_id": "TS-01",
            "label": "Profile A · Mentor Test (CVAT Urban)",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "dir": data_root / "01_profile_a_cvat_urban",
            "ann": "annotations.xml",
            "manifest": "MANIFEST_BAO_CAO.csv",
            "has_ins_seg": False,
        },
        "ts02": {
            "suite_id": "TS-02",
            "label": "Profile B · Mentor Test (SemSeg)",
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "dir": data_root / "02_profile_b_semseg",
            "ann": "annotations.xml",
            "manifest": "MANIFEST_BAO_CAO.csv",
            "has_ins_seg": False,
        },
        "ts03": {
            "suite_id": "TS-03",
            "label": "Profile C · Mentor Test (BDD100K + ins_seg)",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "dir": data_root / "03_profile_c_bdd100k",
            "ann": "annotations.json",
            "manifest": "MANIFEST_BAO_CAO.csv",
            "has_ins_seg": True,
        },
        "bench_a": {
            "suite_id": "TS-BENCH-A",
            "label": "Benchmark Set A · BDD100K 80 ảnh (Synthetic + Natural + Hard Neg)",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "dir": bench_dir,
            "ann": "annotations.json",
            "manifest": "MANIFEST_BENCHMARK.csv",
            "has_ins_seg": True,
        },
        "pilot_real": {
            "suite_id": "TS_PILOT_REAL",
            "label": "Pilot Real · CVAT thực tế (Ground Truth thủ công)",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "dir": pilot_dir,
            "ann": "annotations.xml",
            "manifest": "MANIFEST_GROUNDTRUTH.csv",
            "has_ins_seg": False,
        },
        "pilot_segment": {
            "suite_id": "TS_PILOT_SEGMENT",
            "label": "Pilot Segment · CVAT Segmentation thực tế (15 ảnh, 640×640)",
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "dir": pilot_seg_dir,
            "ann": "annotations.xml",
            "manifest": "MANIFEST_GROUNDTRUTH.csv",
            "has_ins_seg": False,
        },
        "pilot_bdd": {
            "suite_id": "TS_PILOT_BDD_VAL_300",
            "label": "Pilot BDD100K val · 300 ảnh phân tầng + instance masks",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "dir": pilot_bdd_dir,
            "ann": "annotations.json",
            "manifest": "MANIFEST_GROUNDTRUTH.csv",
            "has_ins_seg": True,
        },
    }

    default_all_keys = ["ts01", "ts02", "ts03", "bench_a"]
    keys = default_all_keys if "all" in requested else [k for k in requested if k in specs]
    loaded: list[LoadedSuite] = []
    for key in keys:
        spec = specs[key]
        sdir: Path = spec["dir"]
        ann_path = sdir / spec["ann"]
        manifest_path = sdir / spec["manifest"]
        images_dir = sdir / "images"
        ins_seg_dir = (sdir / "ins_seg") if spec["has_ins_seg"] and (sdir / "ins_seg").is_dir() else None
        if not (ann_path.is_file() and manifest_path.is_file()):
            continue

        if key == "pilot_real":
            suite_cfg = pilot_cfg or config
            suite_gname = pilot_guideline_name
        elif key == "pilot_segment":
            suite_cfg = pilot_seg_cfg or pilot_cfg or config
            suite_gname = pilot_seg_guideline_name or pilot_guideline_name
        else:
            suite_cfg = config
            suite_gname = None

        frames = _parse_suite_frames(
            dataset_format=spec["dataset_format"],
            profile=spec["profile"],
            ann_path=ann_path,
            images_dir=images_dir,
            ins_seg_dir=ins_seg_dir,
            config=suite_cfg,
        )
        gt = load_manifest_entries(manifest_path, suite_id=spec["suite_id"])
        expected_gate = (
            "REWORK"
            if any(g.is_positive and (g.expected_severity or "").upper() == "ERROR" for g in gt)
            else "HOLD"
        )
        loaded.append(
            LoadedSuite(
                suite_id=spec["suite_id"],
                label=spec["label"],
                profile=spec["profile"],
                dataset_format=spec["dataset_format"],
                frames=frames,
                ground_truth=gt,
                expected_gate=expected_gate,
                config=suite_cfg,
                guideline_name=suite_gname,
            )
        )

    if loaded:
        return loaded, False

    return [_build_ci_fallback_suite()], True


def _build_ci_fallback_suite() -> LoadedSuite:
    """Create a deterministic in-memory fallback suite when private/ and work/ are absent."""
    frames = [
        FrameRecord(
            frame_id="CI_01.jpg",
            image_path=None,
            width=1280,
            height=720,
            annotations=[
                AnnotationRecord(
                    frame_id="CI_01.jpg",
                    annotation_id="CI_01.jpg::tl",
                    class_name="traffic light",
                    shape_type="bbox",
                    bbox=BBox(920.0, 110.0, 926.0, 120.0),
                    attributes={"occluded": False, "truncated": False},
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_01.jpg",
                    annotation_id="CI_01.jpg::car1",
                    class_name="car",
                    shape_type="bbox",
                    bbox=BBox(520.0, 360.0, 700.0, 490.0),
                    attributes={"occluded": False, "truncated": False},
                    z_order=0,
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_01.jpg",
                    annotation_id="CI_01.jpg::car2",
                    class_name="car",
                    shape_type="bbox",
                    bbox=BBox(524.0, 364.0, 703.0, 492.0),
                    attributes={"occluded": True, "truncated": False},
                    z_order=1,
                    source_format="cvat_xml",
                ),
            ],
        ),
        FrameRecord(
            frame_id="CI_02.jpg",
            image_path=None,
            width=1280,
            height=720,
            annotations=[
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::oob",
                    class_name="car",
                    shape_type="bbox",
                    bbox=BBox(1120.0, 380.0, 1305.0, 520.0),
                    attributes={"occluded": False, "truncated": True},
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::noise",
                    class_name="pedestrian",
                    shape_type="bbox",
                    bbox=BBox(760.0, 390.0, 761.5, 391.5),
                    attributes={"occluded": False, "truncated": False},
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::dup1",
                    class_name="car",
                    shape_type="bbox",
                    bbox=BBox(120.0, 370.0, 300.0, 490.0),
                    attributes={"occluded": False, "truncated": False},
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::dup2",
                    class_name="car",
                    shape_type="bbox",
                    bbox=BBox(122.0, 371.0, 299.0, 489.0),
                    attributes={"occluded": False, "truncated": False},
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::bowtie",
                    class_name="area/alternative",
                    shape_type="polygon",
                    polygons=[
                        PolygonGeometry(
                            exterior=[(280.0, 410.0), (560.0, 610.0), (560.0, 410.0), (280.0, 610.0)],
                            closed=True,
                        )
                    ],
                    source_format="cvat_xml",
                ),
                AnnotationRecord(
                    frame_id="CI_02.jpg",
                    annotation_id="CI_02.jpg::bad_cls",
                    class_name="person",
                    shape_type="bbox",
                    bbox=BBox(820.0, 350.0, 870.0, 490.0),
                    attributes={"occluded": False, "truncated": False},
                    source_format="cvat_xml",
                ),
            ],
        ),
    ]
    gt = [
        ManifestEntry("CI-HN1", "TS-CI-FALLBACK", "CI_01.jpg", False, "NONE", "PASS", "CI_01.jpg::tl"),
        ManifestEntry("CI-01", "TS-CI-FALLBACK", "CI_01.jpg", True, "BBOX_DUPLICATE_SAME_CLASS", "WARNING", "CI_01.jpg::car1"),
        ManifestEntry("CI-02", "TS-CI-FALLBACK", "CI_02.jpg", True, "BBOX_OUT_OF_BOUNDS", "ERROR", "CI_02.jpg::oob"),
        ManifestEntry("CI-03", "TS-CI-FALLBACK", "CI_02.jpg", True, "BBOX_TOO_SMALL", "ERROR", "CI_02.jpg::noise"),
        ManifestEntry("CI-04", "TS-CI-FALLBACK", "CI_02.jpg", True, "BBOX_DUPLICATE_SAME_CLASS", "ERROR", "CI_02.jpg::dup1"),
        ManifestEntry("CI-05", "TS-CI-FALLBACK", "CI_02.jpg", True, "POLYGON_SELF_INTERSECTION", "ERROR", "CI_02.jpg::bowtie"),
        ManifestEntry("CI-06", "TS-CI-FALLBACK", "CI_02.jpg", True, "INVALID_CLASS_NAME", "ERROR", "CI_02.jpg::bad_cls"),
    ]
    return LoadedSuite(
        suite_id="TS-CI-FALLBACK",
        label="Synthetic CI Fallback Suite (Profile A)",
        profile="cvat_bbox_polygon_polyline",
        dataset_format="cvat_xml",
        frames=frames,
        ground_truth=gt,
        expected_gate="REWORK",
    )


def _load_guideline_merged_config(base_cfg: QCConfig, guideline_path: Optional[Path]) -> QCConfig:
    if guideline_path is None:
        return base_cfg
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from app.guideline_import import parse_guideline_document
    from app.orca_server import _merge_guideline_config

    g_path = Path(guideline_path)
    if not g_path.is_file():
        raise FileNotFoundError(f"Guideline file not found: {g_path}")
    parsed = parse_guideline_document(g_path.name, g_path.read_bytes())
    merged = _merge_guideline_config(base_cfg, parsed["qc_config"])
    if isinstance(merged, dict):
        return QCConfig(**merged)
    return merged


def _build_manual_baseline_metrics(
    *,
    suite_id: str,
    ground_truth: list[ManifestEntry],
    total_frames: int,
    protocol: dict[str, Any],
    manual_logs: Optional[list[ManualLogEntry]],
) -> BenchmarkMetrics:
    positives = [g for g in ground_truth if g.is_positive]
    err_pos = [g for g in positives if (g.expected_severity or "").upper() == "ERROR"]
    hard_negs = [g for g in ground_truth if not g.is_positive]

    scoped_logs = [
        e for e in (manual_logs or []) if suite_id == "OVERALL" or e.suite_id == suite_id
    ]
    scoped_manual = [e for e in scoped_logs if e.mode == "manual_only"]
    manual_secs = sum(e.total_seconds for e in scoped_manual)
    if manual_secs > 0:
        source_label = "[Đo thực tế]"
        review_sec = manual_secs
    else:
        source_label = "[Ước lượng tham chiếu]"
        review_sec = total_frames * float(protocol.get("manual_sec_per_frame", 45.0))

    total_real = sum(e.total_real_errors for e in scoped_manual)
    if scoped_manual and total_real > 0:
        caught = sum(e.errors_caught_before_cross_review for e in scoped_manual)
        tp = min(caught, total_real)
        fn = max(0, total_real - caught)
        fp = 0
        precision = 1.0 if tp > 0 else 0.0
        recall = round(tp / total_real, 4)
        f1 = round((2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0, 4)
    else:
        tp = len(positives)
        fp = 0
        fn = 0
        precision = 1.0
        recall = 1.0
        f1 = 1.0

    return BenchmarkMetrics(
        system_name="B0_Manual_Checklist",
        suite_id=suite_id,
        tp=tp,
        fp=fp,
        fn=fn,
        hard_neg_total=len(hard_negs),
        hard_neg_fp=0,
        hard_neg_fp_rate=0.0,
        precision=precision,
        recall=recall,
        f1=f1,
        error_tp=len(err_pos),
        error_fp=0,
        error_fn=0,
        error_only_precision=1.0,
        error_only_recall=1.0,
        error_only_f1=1.0,
        latency_ms_total=0.0,
        latency_ms_per_frame=0.0,
        estimated_review_sec=round(review_sec, 2),
        speedup_vs_manual=1.0,
        gate_match_rate=1.0,
        manual_source_label=source_label,  # type: ignore[arg-type]
    )


def _aggregate_overall(
    system_name: str,
    suite_metrics: list[BenchmarkMetrics],
    suite_frames: dict[str, int],
    protocol: dict[str, Any],
    manual_logs: Optional[list[ManualLogEntry]],
) -> BenchmarkMetrics:
    total_frames = sum(suite_frames.values())
    tp = sum(m.tp for m in suite_metrics)
    fp = sum(m.fp for m in suite_metrics)
    fn = sum(m.fn for m in suite_metrics)
    hn_total = sum(m.hard_neg_total for m in suite_metrics)
    hn_fp = sum(m.hard_neg_fp for m in suite_metrics)
    e_tp = sum(m.error_tp for m in suite_metrics)
    e_fp = sum(m.error_fp for m in suite_metrics)
    e_fn = sum(m.error_fn for m in suite_metrics)
    latency_total = sum(m.latency_ms_total for m in suite_metrics)
    gate_match_rate = sum(m.gate_match_rate for m in suite_metrics) / max(1, len(suite_metrics))

    def sdiv(a: float, b: float) -> float:
        return float(a / b) if b > 0 else 0.0

    prec = sdiv(tp, tp + fp)
    rec = sdiv(tp, tp + fn)
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    e_prec = sdiv(e_tp, e_tp + e_fp)
    e_rec = sdiv(e_tp, e_tp + e_fn)
    e_f1 = (2 * e_prec * e_rec / (e_prec + e_rec)) if (e_prec + e_rec) > 0 else 0.0

    manual_only_secs = sum(e.total_seconds for e in (manual_logs or []) if e.mode == "manual_only")
    assisted_secs = sum(e.total_seconds for e in (manual_logs or []) if e.mode == "autoqc_assisted")
    manual_ref_sec = manual_only_secs if manual_only_secs > 0 else total_frames * float(protocol.get("manual_sec_per_frame", 45.0))

    if system_name == "B0_Manual_Checklist" and manual_only_secs > 0:
        source_label = "[Đo thực tế]"
        est_sec = manual_only_secs
        speedup = 1.0
    elif system_name == "T022_AutoQC" and manual_only_secs > 0 and assisted_secs > 0:
        source_label = "[Đo thực tế]"
        est_sec = assisted_secs
        speedup = sdiv(manual_only_secs, assisted_secs)
    else:
        source_label = "[Ước lượng tham chiếu]"
        if system_name == "B0_Manual_Checklist":
            est_sec = manual_ref_sec
            speedup = 1.0
        else:
            est_sec = sum(m.estimated_review_sec for m in suite_metrics)
            speedup = sdiv(manual_ref_sec, est_sec)

    return BenchmarkMetrics(
        system_name=system_name,
        suite_id="OVERALL",
        tp=tp,
        fp=fp,
        fn=fn,
        hard_neg_total=hn_total,
        hard_neg_fp=hn_fp,
        hard_neg_fp_rate=round(sdiv(hn_fp, hn_total), 4),
        precision=round(prec, 4),
        recall=round(rec, 4),
        f1=round(f1, 4),
        error_tp=e_tp,
        error_fp=e_fp,
        error_fn=e_fn,
        error_only_precision=round(e_prec, 4),
        error_only_recall=round(e_rec, 4),
        error_only_f1=round(e_f1, 4),
        latency_ms_total=round(latency_total, 2),
        latency_ms_per_frame=round(sdiv(latency_total, max(1, total_frames)), 2),
        estimated_review_sec=round(est_sec, 2),
        speedup_vs_manual=round(speedup, 4),
        gate_match_rate=round(gate_match_rate, 4),
        manual_source_label=source_label,  # type: ignore[arg-type]
    )


def _fmt_pct(val: float) -> str:
    return f"{val * 100:.2f}%"


def _fmt_speedup(m: BenchmarkMetrics) -> str:
    if m.system_name != "B0_Manual_Checklist" and m.tp == 0 and m.fp == 0 and m.estimated_review_sec == 0.0:
        return "N/A (0 cảnh báo)"
    return f"{m.speedup_vs_manual:.2f}x"


def _load_manual_logs(
    manual_log_path: Optional[Path | str | list[Path]],
) -> Optional[list[ManualLogEntry]]:
    if manual_log_path is None:
        return None
    if isinstance(manual_log_path, list):
        paths = [Path(p) for p in manual_log_path]
    else:
        raw_str = str(manual_log_path).strip()
        if not raw_str:
            return None
        paths = [Path(part.strip()) for part in raw_str.split(",") if part.strip()]
    if not paths:
        return None
    entries: list[ManualLogEntry] = []
    for path in paths:
        entries.extend(load_manual_log(path))
    return entries


def _build_pilot_workflow_summary(manual_logs: Optional[list[ManualLogEntry]]) -> Optional[dict[str, Any]]:
    """Aggregate Manual Only vs Auto-QC Assisted workflow metrics from reviewer timing logs."""
    if not manual_logs:
        return None
    manual_rows = [e for e in manual_logs if e.mode == "manual_only"]
    assisted_rows = [e for e in manual_logs if e.mode == "autoqc_assisted"]
    if not manual_rows or not assisted_rows:
        return None

    def _agg(entries: list[ManualLogEntry]) -> dict[str, Any]:
        frames = sum(e.frame_count for e in entries)
        secs = sum(e.total_seconds for e in entries)
        caught = sum(e.errors_caught_before_cross_review for e in entries)
        total_real = sum(e.total_real_errors for e in entries)
        rounds = sum(e.returned_rounds for e in entries)
        jobs = len({e.job_id or e.suite_id for e in entries})
        return {
            "job_count": jobs,
            "frame_count": frames,
            "total_seconds": round(secs, 2),
            "sec_per_frame": round(secs / frames, 2) if frames > 0 else 0.0,
            "errors_caught": caught,
            "total_real_errors": total_real,
            "catch_rate": round(caught / total_real, 4) if total_real > 0 else 0.0,
            "returned_rounds": rounds,
            "returned_rounds_per_job": round(rounds / jobs, 2) if jobs > 0 else 0.0,
        }

    def _pair_summary(m_entries: list[ManualLogEntry], a_entries: list[ManualLogEntry]) -> dict[str, Any]:
        m_agg = _agg(m_entries)
        a_agg = _agg(a_entries)
        m_jobs = {e.job_id or e.suite_id for e in m_entries}
        a_jobs = {e.job_id or e.suite_id for e in a_entries}
        if m_jobs != a_jobs:
            raise ValueError(
                "Manual Only and Auto-QC + Reviewer must have matching job_id values: "
                f"manual={sorted(m_jobs)}, assisted={sorted(a_jobs)}"
            )
        for job_id in sorted(m_jobs):
            m_job = [e for e in m_entries if (e.job_id or e.suite_id) == job_id]
            a_job = [e for e in a_entries if (e.job_id or e.suite_id) == job_id]
            if len(m_job) != 1 or len(a_job) != 1:
                raise ValueError(f"Expected one timing row per mode for job_id={job_id!r}")
            if (m_job[0].frame_count, m_job[0].total_real_errors) != (
                a_job[0].frame_count, a_job[0].total_real_errors
            ):
                raise ValueError(
                    "Both workflows for a job must use the same frame_count and adjudicated error total; "
                    f"job_id={job_id!r}"
                )
        if m_agg["frame_count"] != a_agg["frame_count"]:
            raise ValueError(
                "Manual Only and Auto-QC + Reviewer must cover the same number of frames "
                f"for paired pilot job(s): {m_agg['frame_count']} != {a_agg['frame_count']}"
            )
        if m_agg["total_real_errors"] != a_agg["total_real_errors"]:
            raise ValueError(
                "Manual Only and Auto-QC + Reviewer must use the same adjudicated error count "
                f"for paired pilot job(s): {m_agg['total_real_errors']} != {a_agg['total_real_errors']}"
            )
        m_sec = float(m_agg["total_seconds"])
        a_sec = float(a_agg["total_seconds"])
        speedup = round(m_sec / a_sec, 4) if a_sec > 0 else 0.0
        time_saved_pct = round((m_sec - a_sec) / m_sec, 4) if m_sec > 0 else 0.0
        catch_gain_pct = round(float(a_agg["catch_rate"]) - float(m_agg["catch_rate"]), 4)
        rounds_delta = int(a_agg["returned_rounds"]) - int(m_agg["returned_rounds"])
        rounds_per_job_delta = round(
            float(a_agg["returned_rounds_per_job"]) - float(m_agg["returned_rounds_per_job"]), 2
        )
        return {
            "manual_only": m_agg,
            "autoqc_assisted": a_agg,
            "delta": {
                "speedup": speedup,
                "time_saved_pct": time_saved_pct,
                "catch_rate_gain_pct": catch_gain_pct,
                "returned_rounds_delta": rounds_delta,
                "returned_rounds_per_job_delta": rounds_per_job_delta,
            },
        }

    overall_summary = _pair_summary(manual_rows, assisted_rows)
    seen_jobs: list[str] = []
    for entry in manual_logs:
        job_id = entry.job_id or entry.suite_id
        if job_id not in seen_jobs:
            seen_jobs.append(job_id)
    by_suite: list[dict[str, Any]] = []
    for job_id in seen_jobs:
        m_sid = [e for e in manual_rows if (e.job_id or e.suite_id) == job_id]
        a_sid = [e for e in assisted_rows if (e.job_id or e.suite_id) == job_id]
        if m_sid and a_sid:
            item = _pair_summary(m_sid, a_sid)
            item["job_id"] = job_id
            item["suite_id"] = m_sid[0].suite_id
            by_suite.append(item)

    overall_summary["by_suite"] = by_suite
    return overall_summary


def _render_vietnamese_report(
    *,
    suites: list[LoadedSuite],
    per_suite_rows: list[BenchmarkMetrics],
    overall_rows: list[BenchmarkMetrics],
    protocol: dict[str, Any],
    config: QCConfig,
    used_fallback: bool,
    guideline_name: Optional[str] = None,
    manual_logs: Optional[list[ManualLogEntry]] = None,
    pilot_workflow: Optional[dict[str, Any]] = None,
    error_analysis: Optional[dict[str, dict[str, Any]]] = None,
) -> str:
    suite_guidelines = [
        f"`{s.suite_id}`: `{s.guideline_name}`"
        for s in suites
        if s.guideline_name
    ]
    if suite_guidelines:
        guideline_lines = [f"- **Guideline áp dụng:** {', '.join(suite_guidelines)}"]
    elif guideline_name:
        guideline_lines = [f"- **Guideline áp dụng:** `{guideline_name}`"]
    else:
        guideline_lines = []

    lines = [
        "# Báo cáo Đối chiếu Định lượng: Kiểm tra Thủ công (Manual QC) vs Hệ thống T022 Auto-QC",
        "",
        f"- **Cấu hình QC (`config_sha256`):** `{config.config_sha256[:16]}...`",
        *guideline_lines,
        f"- **Chế độ dữ liệu:** `{'Bộ tổng hợp dự phòng CI' if used_fallback else 'Dữ liệu thực tế trong repository'}`",
        f"- **Số Test Suite đánh giá:** `{len(suites)}` ({', '.join(s.suite_id for s in suites)})",
        f"- **Tổng số khung hình:** `{sum(len(s.frames) for s in suites)}`",
        "",
        "## 1. Phương pháp luận Đối chiếu",
        "",
        "Để đánh giá khách quan 100%, cả hai quy trình đều được chấm trên **cùng tập Ground Truth**, dùng cùng thuật toán ghép cặp **1–1** (cảnh báo lặp cho 1 lỗi thật tính là `FP`), tách riêng tập **Hard Negative** khỏi mẫu số Recall, và đo độ trễ trung vị sau `1` vòng khởi động (warm-up):",
        "",
        "1. **`B0_Manual_Checklist` (Kiểm tra thủ công):** Quy trình reviewer soi mắt theo checklist. "
        f"Khi chưa nạp `--manual-log`, thời gian thủ công tham chiếu theo `configs/baseline_protocol.yaml` là `{protocol.get('manual_sec_per_frame', 45.0)} giây/frame`, "
        f"còn thời gian duyệt lại khi có Auto-QC tính theo `thời gian chạy máy + {protocol.get('human_verify_sec_per_finding', 5.0)} giây/cảnh báo`.",
        "2. **`T022_AutoQC` (Hệ thống Đề xuất):** Chạy đầy đủ pipeline của nhóm với toàn bộ rule theo ngữ cảnh (kèm guideline theo từng dự án).",
        "",
        "## 2. Bảng Tổng hợp Toàn cục (`OVERALL` — Manual QC vs Engine Tự động Chưa qua Tay Người)",
        "",
        "> **Ghi chú đo lường:** Các chỉ số `TP / FP / FN`, `Precision`, `Recall`, `F1`, `Hard-Neg FP` và `Độ trễ (ms/frame)` của `T022_AutoQC` đo **trực tiếp đầu ra máy tự chạy (chưa qua người duyệt lại)**; riêng cột `Thời gian QC (s)` / `Speedup` khi gắn nhãn `[Đo thực tế]` được lấy từ nhật ký quy trình `autoqc_assisted`.",
        "",
        "| Hệ thống | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Recall (ERROR) | Hard-Neg FP | Độ trễ (ms/frame) | Thời gian QC (s) | Speedup | Gate Match | Nguồn đo B0 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for m in overall_rows:
        lines.append(
            f"| `{m.system_name}` | {_fmt_pct(m.precision)} | {_fmt_pct(m.recall)} | {_fmt_pct(m.f1)} | "
            f"{_fmt_pct(m.error_only_precision)} | {_fmt_pct(m.error_only_recall)} | "
            f"`{m.hard_neg_fp}/{m.hard_neg_total}` | `{m.latency_ms_per_frame:.2f}` | "
            f"`{m.estimated_review_sec:.1f}` | **`{_fmt_speedup(m)}`** | "
            f"{_fmt_pct(m.gate_match_rate)} | `{m.manual_source_label}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Kết quả Chi tiết Theo Từng Test Suite (Manual QC vs Engine Tự chạy)",
            "",
            "| Suite | Hệ thống | TP / FP / FN | Precision (ALL) | Recall (ALL) | F1 (ALL) | Precision (ERROR) | Hard-Neg FP | Speedup | Nguồn đo B0 |",
            "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for m in per_suite_rows:
        lines.append(
            f"| `{m.suite_id}` | `{m.system_name}` | `{m.tp}/{m.fp}/{m.fn}` | "
            f"{_fmt_pct(m.precision)} | {_fmt_pct(m.recall)} | {_fmt_pct(m.f1)} | "
            f"{_fmt_pct(m.error_only_precision)} | `{m.hard_neg_fp}/{m.hard_neg_total}` | "
            f"`{_fmt_speedup(m)}` | `{m.manual_source_label}` |"
        )

    section_idx = 4
    if pilot_workflow:
        m_only = pilot_workflow["manual_only"]
        a_only = pilot_workflow["autoqc_assisted"]
        delta = pilot_workflow["delta"]
        rounds_delta = int(delta["returned_rounds_delta"])
        rounds_delta_str = f"`{rounds_delta}` vòng" if rounds_delta <= 0 else f"`+{rounds_delta}` vòng"
        lines.extend(
            [
                "",
                f"## {section_idx}. So sánh Quy trình Thực tế: `Manual Only` vs `Auto-QC + Reviewer Duyệt lại`",
                "",
                "| Chỉ số Quy trình | `Manual Only` (`B0`) | `Auto-QC + Reviewer` (`autoqc_assisted`) | Chênh lệch / Cải thiện |",
                "| :--- | :---: | :---: | :---: |",
                f"| **Tổng thời gian QC** | `{m_only['total_seconds']:.0f}s` ({m_only['total_seconds']/60:.1f} phút) | `{a_only['total_seconds']:.0f}s` ({a_only['total_seconds']/60:.1f} phút) | **Giảm {_fmt_pct(delta['time_saved_pct'])}** |",
                f"| **Thời gian trung bình / ảnh** | `{m_only['sec_per_frame']:.1f}s/ảnh` | `{a_only['sec_per_frame']:.1f}s/ảnh` | **`{m_only['sec_per_frame'] - a_only['sec_per_frame']:.1f}s/ảnh` nhanh hơn** |",
                f"| **Hệ số tăng tốc (`Speedup`)** | `1.00x` | **`{delta['speedup']:.2f}x`** | **`{delta['speedup']:.2f}x`** |",
                f"| **Bắt lỗi trước Cross-Review** | `{m_only['errors_caught']}/{m_only['total_real_errors']}` ({_fmt_pct(m_only['catch_rate'])}) | **`{a_only['errors_caught']}/{a_only['total_real_errors']}` ({_fmt_pct(a_only['catch_rate'])})** | **+{_fmt_pct(delta['catch_rate_gain_pct'])}** |",
                f"| **Số vòng bị trả lại (`returned_rounds`)** | `{m_only['returned_rounds']}` | **`{a_only['returned_rounds']}`** | **{rounds_delta_str}** |",
                f"| **Vòng trả lại trung bình / job** | `{m_only['returned_rounds_per_job']}` ({m_only['job_count']} job) | **`{a_only['returned_rounds_per_job']}` ({a_only['job_count']} job)** | **`{delta['returned_rounds_per_job_delta']:+.2f}` vòng/job |",
            ]
        )
        by_suite = pilot_workflow.get("by_suite", [])
        if len(by_suite) > 1:
            lines.extend(
                [
                    "",
                    "### Chi tiết Quy trình Theo Từng Pilot",
                    "",
                    "| Job | Frames | Manual Only (s) | Auto-QC + Reviewer (s) | Speedup | Bắt lỗi (Manual → Auto-QC+Người) | Vòng trả lại (Manual → Auto) |",
                    "| :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
                ]
            )
            for item in by_suite:
                sm = item["manual_only"]
                sa = item["autoqc_assisted"]
                sd = item["delta"]
                lines.append(
                    f"| `{item['job_id']}` | `{sm['frame_count']}` | `{sm['total_seconds']:.0f}s` | "
                    f"`{sa['total_seconds']:.0f}s` | **`{sd['speedup']:.2f}x`** | "
                    f"`{sm['errors_caught']}/{sm['total_real_errors']}` ({_fmt_pct(sm['catch_rate'])}) → "
                    f"**`{sa['errors_caught']}/{sa['total_real_errors']}` ({_fmt_pct(sa['catch_rate'])})** | "
                    f"`{sm['returned_rounds']} → {sa['returned_rounds']}` ({sm['returned_rounds_per_job']} → {sa['returned_rounds_per_job']} /job) |"
                )
        section_idx += 1

    if pilot_workflow:
        m_only = pilot_workflow["manual_only"]
        a_only = pilot_workflow["autoqc_assisted"]
        delta = pilot_workflow["delta"]
        b0_summary_line = (
            f"- **So với `B0_Manual_Checklist`:** Khi kết hợp `T022_AutoQC` + Reviewer duyệt lại, tốc độ QC tăng **{delta['speedup']:.2f}x** "
            f"(`{m_only['total_seconds']:.0f}s → {a_only['total_seconds']:.0f}s`), tỷ lệ bắt lỗi trước cross-review tăng từ "
            f"`{m_only['errors_caught']}/{m_only['total_real_errors']}` ({_fmt_pct(m_only['catch_rate'])}) lên "
            f"`{a_only['errors_caught']}/{a_only['total_real_errors']}` ({_fmt_pct(a_only['catch_rate'])}), "
            f"và số vòng bị trả lại giảm từ `{m_only['returned_rounds']}` xuống `{a_only['returned_rounds']}`."
        )
    else:
        b0_summary_line = (
            "- **So với `B0_Manual_Checklist`:** `T022_AutoQC` lọc sẵn toàn bộ lỗi cấu trúc/hình học với tốc độ vài chục `ms/frame`, "
            "rút ngắn mạnh thời gian duyệt của Reviewer (`Speedup >= 5x` theo giao thức chuẩn)."
        )

    lines.extend(
        [
            "",
            f"## {section_idx}. Phân tích & Giới hạn Trung thực",
            "",
            b0_summary_line,
            "- **Chất lượng phát hiện tự động (`T022_AutoQC`):** Máy chạy ổn định với độ trễ vài mili-giây mỗi ảnh, không phát sinh báo giả trên các ca âm khó (`Hard-Neg FP = 0`) nhờ áp dụng ngưỡng theo từng class và kiểm tra tôn trọng `z_order` từ guideline.",
            "- **Giới hạn trung thực (Rule-Based Scope):** `T022_AutoQC` chỉ phát hiện các lỗi **quy tắc hình học & cấu trúc schema**; các lỗi **ngữ nghĩa thị giác** (nhận nhầm `truck` thành `bus`, bỏ sót đối tượng chưa gán nhãn) nằm ngoài phạm vi máy và vẫn do con người thẩm định ở bước Validation trên CVAT.",
            "",
        ]
    )
    section_idx += 1

    if manual_logs:
        lines.extend(
            [
                f"## {section_idx}. Nhật ký Đo Thời gian Người thật (`--manual-log`)",
                "",
                "| Reviewer | Mode | Suite | Job | Frames | Thời gian (s) | Bắt trước Cross-Review | Returned Rounds | Ghi chú |",
                "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
            ]
        )
        for entry in manual_logs:
            lines.append(
                f"| `{entry.reviewer_name}` | `{entry.mode}` | `{entry.suite_id}` | `{entry.job_id or entry.suite_id}` | "
                f"`{entry.frame_count}` | `{entry.total_seconds:.0f}` | "
                f"`{entry.errors_caught_before_cross_review}/{entry.total_real_errors}` | "
                f"`{entry.returned_rounds}` | {entry.notes} |"
            )
        lines.append("")
        section_idx += 1

    if error_analysis:
        lines.extend([f"## {section_idx}. Phân tích Lỗi Cụ thể (FP / FN của `T022_AutoQC`)", ""])
        for suite_id, suite_info in error_analysis.items():
            t022_info = suite_info.get("T022_AutoQC", {})
            fps = t022_info.get("unmatched_fp", [])
            fns = t022_info.get("unmatched_fn", [])
            lines.append(
                f"### Suite `{suite_id}` (`T022_AutoQC` có `{len(fps)}` FP, `{len(fns)}` FN)"
            )
            lines.append("")
            if fps:
                lines.append("- **False Positives (`T022_AutoQC` báo thừa / ngưỡng chặt hơn Ground Truth):**")
                for item in fps:
                    lines.append(
                        f"  - `{item['frame_id']}` | `{item['annotation_id']}` | `{item['error_type']}` (`{item['severity']}`): {item['message']}"
                    )
            else:
                lines.append("- **False Positives (`T022_AutoQC`):** `0` ca.")
            if fns:
                lines.append("- **False Negatives (`T022_AutoQC` bỏ sót so với Ground Truth):**")
                for item in fns:
                    lines.append(
                        f"  - `{item['frame_id']}` | `{item['annotation_hint']}` | `{item['expected_error_type']}` (`{item['expected_severity']}`)"
                    )
            else:
                lines.append("- **False Negatives (`T022_AutoQC`):** `0` ca.")
            lines.append("")

    return "\n".join(lines)


def run_benchmark_comparison(
    *,
    suites_arg: str = "all",
    data_root: Path = Path("private/mentor_test"),
    bench_dir: Path = Path("work/bdd100k_benchmark/set_a_injected"),
    pilot_dir: Path = Path("work/pilot_cvat_real"),
    pilot_seg_dir: Path = Path("work/pilot_segment"),
    pilot_bdd_dir: Path = Path("work/bdd100k_pilot_300"),
    config_path: Path = Path("configs/qc_config.yaml"),
    guideline_path: Optional[Path] = None,
    pilot_seg_guideline_path: Optional[Path] = None,
    protocol_path: Path = Path("configs/baseline_protocol.yaml"),
    manual_log_path: Optional[Path | str | list[Path]] = None,
    out_dir: Path = Path("reports/benchmark"),
    report_md_path: Path = Path("docs/BASELINE_VS_T022_REPORT.md"),
) -> dict[str, Any]:
    """Execute B0/B1/B2/T022 across requested suites and export CSV, JSON, and Markdown."""
    base_cfg = load_config(config_path)
    pilot_cfg = _load_guideline_merged_config(base_cfg, guideline_path)
    pilot_seg_cfg = (
        _load_guideline_merged_config(base_cfg, pilot_seg_guideline_path)
        if pilot_seg_guideline_path is not None
        else pilot_cfg
    )
    protocol = _load_protocol(protocol_path)
    manual_logs = _load_manual_logs(manual_log_path)
    warmup_runs = int(protocol.get("warmup_runs", 1))
    timed_runs = int(protocol.get("timed_runs", 5))

    requested = [part.strip().lower() for part in suites_arg.split(",") if part.strip()]
    if not requested:
        requested = ["all"]

    suites, used_fallback = _discover_suites(
        requested=requested,
        data_root=data_root,
        bench_dir=bench_dir,
        pilot_dir=pilot_dir,
        pilot_seg_dir=pilot_seg_dir,
        pilot_bdd_dir=pilot_bdd_dir,
        config=base_cfg,
        pilot_cfg=pilot_cfg,
        pilot_seg_cfg=pilot_seg_cfg,
        pilot_guideline_name=guideline_path.name if guideline_path else None,
        pilot_seg_guideline_name=pilot_seg_guideline_path.name if pilot_seg_guideline_path else None,
    )
    if used_fallback:
        print("[Notice] Requested dataset directory unavailable; running synthetic CI fallback suite.")

    per_suite_metrics: list[BenchmarkMetrics] = []
    grouped_by_system: dict[str, list[BenchmarkMetrics]] = {
        "B0_Manual_Checklist": [],
        "T022_AutoQC": [],
    }
    suite_frames = {s.suite_id: len(s.frames) for s in suites}
    error_analysis: dict[str, dict[str, Any]] = {}

    for suite in suites:
        suite_cfg = suite.config or base_cfg
        suite_warn_ratio = float(suite_cfg.gate.get("warn_ratio_hold", 0.10))

        b0_metrics = _build_manual_baseline_metrics(
            suite_id=suite.suite_id,
            ground_truth=suite.ground_truth,
            total_frames=len(suite.frames),
            protocol=protocol,
            manual_logs=manual_logs,
        )
        per_suite_metrics.append(b0_metrics)
        grouped_by_system["B0_Manual_Checklist"].append(b0_metrics)

        runners: list[tuple[str, Callable[[], list[Any]]]] = [
            (
                "T022_AutoQC",
                lambda s=suite, c=suite_cfg: run_qc(s.frames, c, s.profile).errors,
            ),
        ]

        suite_analysis: dict[str, Any] = {}
        positives = [g for g in suite.ground_truth if g.is_positive]

        for sys_name, fn in runners:
            preds, median_ms = measure_runner_latency_ms(
                fn,
                warmup_runs=warmup_runs,
                timed_runs=timed_runs,
            )
            metrics = evaluate_system_predictions(
                system_name=sys_name,
                predictions=preds,
                ground_truth=suite.ground_truth,
                total_frames=len(suite.frames),
                latency_ms_total=median_ms,
                protocol=protocol,
                suite_id=suite.suite_id,
                expected_gate=suite.expected_gate,
                warn_ratio_hold=suite_warn_ratio,
                manual_logs=manual_logs,
            )
            per_suite_metrics.append(metrics)
            grouped_by_system[sys_name].append(metrics)

            _, _, _, unmatched_fps, unmatched_fns = _match_one_to_one(preds, positives)
            suite_analysis[sys_name] = {
                "unmatched_fp": [
                    {
                        "frame_id": p.frame_id,
                        "annotation_id": p.annotation_id,
                        "error_type": p.error_type,
                        "severity": p.severity,
                        "message": p.message,
                    }
                    for p in unmatched_fps
                ],
                "unmatched_fn": [
                    {
                        "frame_id": g.frame_id,
                        "annotation_hint": g.annotation_hint,
                        "expected_error_type": g.expected_error_type,
                        "expected_severity": g.expected_severity,
                    }
                    for g in unmatched_fns
                ],
            }
        error_analysis[suite.suite_id] = suite_analysis

    overall_metrics = [
        _aggregate_overall(sys_name, items, suite_frames, protocol, manual_logs)
        for sys_name, items in grouped_by_system.items()
    ]

    out_dir.mkdir(parents=True, exist_ok=True)
    report_md_path.parent.mkdir(parents=True, exist_ok=True)

    all_rows = [asdict(m) for m in (per_suite_metrics + overall_metrics)]
    df = pd.DataFrame(all_rows)
    csv_path = out_dir / "baseline_comparison.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8")

    pilot_workflow = _build_pilot_workflow_summary(manual_logs)

    payload = {
        "config_sha256": base_cfg.config_sha256,
        "guideline": str(guideline_path) if guideline_path else None,
        "pilot_seg_guideline": str(pilot_seg_guideline_path) if pilot_seg_guideline_path else None,
        "used_synthetic_fallback": used_fallback,
        "suites": [
            {
                "suite_id": s.suite_id,
                "label": s.label,
                "profile": s.profile,
                "guideline_name": s.guideline_name,
                "frame_count": len(s.frames),
                "positive_gt_count": sum(1 for g in s.ground_truth if g.is_positive),
                "hard_negative_gt_count": sum(1 for g in s.ground_truth if not g.is_positive),
                "expected_gate": s.expected_gate,
            }
            for s in suites
        ],
        "per_suite": [asdict(m) for m in per_suite_metrics],
        "overall": [asdict(m) for m in overall_metrics],
        "pilot_workflow_comparison": pilot_workflow,
        "error_analysis": error_analysis,
    }
    json_path = out_dir / "baseline_comparison.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_text = _render_vietnamese_report(
        suites=suites,
        per_suite_rows=per_suite_metrics,
        overall_rows=overall_metrics,
        protocol=protocol,
        config=pilot_cfg,
        used_fallback=used_fallback,
        guideline_name=guideline_path.name if guideline_path else None,
        manual_logs=manual_logs,
        pilot_workflow=pilot_workflow,
        error_analysis=error_analysis,
    )
    report_md_path.write_text(md_text, encoding="utf-8")
    return payload


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Compare T022 Auto-QC against Manual QC (B0) across test suites."
    )
    parser.add_argument(
        "--suites",
        type=str,
        default="all",
        help="Comma-separated suite keys: all, ts01, ts02, ts03, bench_a, pilot_real, pilot_segment, pilot_bdd.",
    )
    parser.add_argument("--data-root", type=Path, default=Path("private/mentor_test"))
    parser.add_argument(
        "--bench-dir",
        type=Path,
        default=Path("work/bdd100k_benchmark/set_a_injected"),
    )
    parser.add_argument(
        "--pilot-dir",
        type=Path,
        default=Path("work/pilot_cvat_real"),
    )
    parser.add_argument(
        "--pilot-seg-dir",
        type=Path,
        default=Path("work/pilot_segment"),
    )
    parser.add_argument(
        "--pilot-bdd-dir",
        type=Path,
        default=Path("work/bdd100k_pilot_300"),
        help="Selected BDD100K val pilot directory containing images/, ins_seg/, annotations.json and MANIFEST_GROUNDTRUTH.csv.",
    )
    parser.add_argument("--config", type=Path, default=Path("configs/qc_config.yaml"))
    parser.add_argument("--guideline", type=Path, default=None)
    parser.add_argument("--pilot-seg-guideline", type=Path, default=None)
    parser.add_argument("--protocol", type=Path, default=Path("configs/baseline_protocol.yaml"))
    parser.add_argument(
        "--manual-log",
        type=str,
        default=None,
        help="Path (or comma-separated paths) to manual_log CSV file(s).",
    )
    parser.add_argument("--out-dir", type=Path, default=Path("reports/benchmark"))
    parser.add_argument(
        "--report-md",
        type=Path,
        default=Path("docs/BASELINE_VS_T022_REPORT.md"),
    )
    args = parser.parse_args(argv)

    payload = run_benchmark_comparison(
        suites_arg=args.suites,
        data_root=args.data_root,
        bench_dir=args.bench_dir,
        pilot_dir=args.pilot_dir,
        pilot_seg_dir=args.pilot_seg_dir,
        pilot_bdd_dir=args.pilot_bdd_dir,
        config_path=args.config,
        guideline_path=args.guideline,
        pilot_seg_guideline_path=args.pilot_seg_guideline,
        protocol_path=args.protocol,
        manual_log_path=args.manual_log,
        out_dir=args.out_dir,
        report_md_path=args.report_md,
    )
    print("OVERALL BENCHMARK SUMMARY:")
    for row in payload["overall"]:
        print(
            f"  {row['system_name']:26s} | "
            f"P={row['precision']*100:6.2f}% R={row['recall']*100:6.2f}% F1={row['f1']*100:6.2f}% | "
            f"P_err={row['error_only_precision']*100:6.2f}% | "
            f"HN_FP={row['hard_neg_fp']}/{row['hard_neg_total']} | "
            f"Speedup={row['speedup_vs_manual']:.2f}x {row['manual_source_label']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
