from __future__ import annotations

from pathlib import Path
import pytest

from qc_engine.config import load_config
from qc_engine.engine import run_qc
from qc_engine.models import AnnotationRecord, BBox, ErrorRecord, FrameRecord
from qc_engine.benchmark.evaluator import (
    ManifestEntry,
    evaluate_system_predictions,
    load_manifest_entries,
    load_manual_log,
)

ROOT = Path(__file__).resolve().parents[1]


def _make_error(
    frame_id: str,
    ann_id: str,
    error_type: str,
    severity: str = "ERROR",
    class_name: str = "car",
) -> ErrorRecord:
    return ErrorRecord(
        frame_id=frame_id,
        annotation_id=ann_id,
        class_name=class_name,
        error_type=error_type,
        severity=severity,  # type: ignore[arg-type]
        message="synthetic test error",
        location={"bbox": None, "mask_bbox": None, "point": None},
    )


def test_one_to_one_matching_counts_duplicate_prediction_as_fp() -> None:
    gt = [
        ManifestEntry(
            tc_id="TC-1",
            suite_id="TS-01",
            frame_id="A02.jpg",
            is_positive=True,
            expected_error_type="BBOX_OUT_OF_BOUNDS",
            expected_severity="ERROR",
            annotation_hint="A02.jpg::1",
        )
    ]
    preds = [
        _make_error("A02.jpg", "A02.jpg::1", "BBOX_OUT_OF_BOUNDS", "ERROR"),
        _make_error("A02.jpg", "A02.jpg::1", "BBOX_OUT_OF_BOUNDS", "ERROR"),
    ]
    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=preds,
        ground_truth=gt,
        total_frames=1,
        latency_ms_total=10.0,
        protocol=protocol,
    )
    assert metrics.tp == 1
    assert metrics.fp == 1
    assert metrics.fn == 0
    assert metrics.recall == 1.0
    assert metrics.precision == 0.5


def test_zero_predictions_returns_zero_precision_without_nan() -> None:
    gt = [
        ManifestEntry("TC-1", "TS-01", "A01.jpg", True, "BBOX_OUT_OF_BOUNDS", "ERROR", "A01.jpg::1"),
        ManifestEntry("TC-2", "TS-01", "A02.jpg", True, "BBOX_TOO_SMALL", "ERROR", "A02.jpg::2"),
        ManifestEntry("TC-3", "TS-01", "A03.jpg", True, "POLYGON_SELF_INTERSECTION", "ERROR", "A03.jpg::3"),
    ]
    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=[],
        ground_truth=gt,
        total_frames=3,
        latency_ms_total=5.0,
        protocol=protocol,
    )
    assert metrics.tp == 0
    assert metrics.fp == 0
    assert metrics.fn == 3
    assert metrics.precision == 0.0
    assert metrics.recall == 0.0
    assert metrics.f1 == 0.0


def test_hard_negative_entries_tracked_separately_from_recall_denominator() -> None:
    gt = [
        ManifestEntry("TC-1", "TS-01", "A01.jpg", True, "BBOX_OUT_OF_BOUNDS", "ERROR", "A01.jpg::1"),
        ManifestEntry("TC-2", "TS-01", "A02.jpg", True, "BBOX_TOO_SMALL", "ERROR", "A02.jpg::2"),
        ManifestEntry("TC-HN1", "TS-01", "A03.jpg", False, "NONE", "PASS", "A03.jpg::tl1"),
        ManifestEntry("TC-HN2", "TS-01", "A04.jpg", False, "NONE", "PASS", "A04.jpg::tl2"),
    ]
    preds = [
        _make_error("A01.jpg", "A01.jpg::1", "BBOX_OUT_OF_BOUNDS", "ERROR"),
        _make_error("A02.jpg", "A02.jpg::2", "BBOX_TOO_SMALL", "ERROR"),
        _make_error("A03.jpg", "A03.jpg::tl1", "BBOX_TOO_SMALL", "WARNING", class_name="traffic light"),
    ]
    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=preds,
        ground_truth=gt,
        total_frames=4,
        latency_ms_total=12.0,
        protocol=protocol,
    )
    assert metrics.hard_neg_total == 2
    assert metrics.hard_neg_fp == 1
    assert metrics.tp == 2
    assert metrics.fn == 0
    assert metrics.recall == 1.0


def test_t022_avoids_false_positives_on_small_traffic_light_and_occluded_overlap() -> None:
    cfg = load_config(ROOT / "configs" / "qc_config.yaml")
    frame = FrameRecord(
        frame_id="test_hn.jpg",
        image_path=None,
        width=1280,
        height=720,
        annotations=[
            AnnotationRecord(
                frame_id="test_hn.jpg",
                annotation_id="test_hn.jpg::tl",
                class_name="traffic light",
                shape_type="bbox",
                bbox=BBox(920.0, 110.0, 926.0, 120.0),
                attributes={"occluded": False, "truncated": False},
                source_format="cvat_xml",
            ),
            AnnotationRecord(
                frame_id="test_hn.jpg",
                annotation_id="test_hn.jpg::car1",
                class_name="car",
                shape_type="bbox",
                bbox=BBox(520.0, 360.0, 700.0, 490.0),
                attributes={"occluded": False, "truncated": False},
                z_order=0,
                source_format="cvat_xml",
            ),
            AnnotationRecord(
                frame_id="test_hn.jpg",
                annotation_id="test_hn.jpg::car2",
                class_name="car",
                shape_type="bbox",
                bbox=BBox(524.0, 364.0, 703.0, 492.0),
                attributes={"occluded": True, "truncated": False},
                z_order=1,
                source_format="cvat_xml",
            ),
        ],
    )

    t022_errs = run_qc([frame], cfg, "cvat_bbox_polygon_polyline").errors

    assert not any(e.error_type == "BBOX_TOO_SMALL" for e in t022_errs)
    assert any(e.error_type == "BBOX_DUPLICATE_SAME_CLASS" and e.severity == "WARNING" for e in t022_errs)


def test_speedup_calculation_against_manual_protocol() -> None:
    gt = [
        ManifestEntry("TC-1", "TS-01", "A01.jpg", True, "BBOX_OUT_OF_BOUNDS", "ERROR", "A01.jpg::1"),
    ]
    preds = [_make_error("A01.jpg", "A01.jpg::1", "BBOX_OUT_OF_BOUNDS", "ERROR")]
    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=preds,
        ground_truth=gt,
        total_frames=2,
        latency_ms_total=1000.0,
        protocol=protocol,
    )
    # T_manual = 2 * 45.0 = 90.0; T_auto = 1.0 + 1 * 5.0 = 6.0 -> speedup = 15.0
    assert metrics.manual_source_label == "[Ước lượng tham chiếu]"
    assert metrics.estimated_review_sec == pytest.approx(6.0, rel=1e-4)
    assert metrics.speedup_vs_manual == pytest.approx(15.0, rel=1e-4)


def test_load_manual_log_uses_measured_human_timing(tmp_path: Path) -> None:
    log_csv = tmp_path / "manual_log.csv"
    log_csv.write_text(
        "reviewer_name,mode,suite_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes\n"
        "An,manual_only,TS-BENCH-B,15,620,12,15,2,Soi tay\n"
        "Binh,autoqc_assisted,TS-BENCH-B,15,95,15,15,0,Dung AutoQC\n",
        encoding="utf-8",
    )
    entries = load_manual_log(log_csv)
    assert len(entries) == 2

    gt = [ManifestEntry("TC-1", "TS-BENCH-B", "f1.jpg", True, "BBOX_OUT_OF_BOUNDS", "ERROR", "f1.jpg::1")]
    preds = [_make_error("f1.jpg", "f1.jpg::1", "BBOX_OUT_OF_BOUNDS", "ERROR")]
    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=preds,
        ground_truth=gt,
        total_frames=15,
        latency_ms_total=500.0,
        protocol=protocol,
        suite_id="TS-BENCH-B",
        manual_logs=entries,
    )
    assert metrics.manual_source_label == "[Đo thực tế]"
    assert metrics.estimated_review_sec == pytest.approx(95.0, rel=1e-4)
    assert metrics.speedup_vs_manual == pytest.approx(620.0 / 95.0, rel=1e-4)

    # Also test loading both Vietnamese 6-col and Benchmark 9-col manifests
    vn_csv = tmp_path / "vn_manifest.csv"
    vn_csv.write_text(
        "anh,doi_tuong,loai_ca,ma_loi_ky_vong,muc_do,mo_ta_tieng_viet\n"
        "A01.jpg,tl (6x10),Ca âm khó,KHONG_BAO_LOI,PASS,Hop le\n"
        "A01.jpg,car (z=0 & z=1),Ca âm khó,BBOX_DUPLICATE_SAME_CLASS,WARNING,Ha cap\n"
        "A02.jpg,car,Ca dương,BBOX_OUT_OF_BOUNDS,ERROR,Tran bien\n",
        encoding="utf-8",
    )
    vn_entries = load_manifest_entries(vn_csv, "TS-01")
    assert len(vn_entries) == 3
    assert vn_entries[0].is_positive is False
    assert vn_entries[1].is_positive is True and vn_entries[1].expected_severity == "WARNING"
    assert vn_entries[2].is_positive is True and vn_entries[2].expected_severity == "ERROR"


def test_measured_manual_log_only_applies_to_t022_and_manifest_supports_cp1252(tmp_path: Path) -> None:
    log_csv = tmp_path / "manual_log.csv"
    log_csv.write_text(
        "reviewer_name,mode,suite_id,frame_count,total_seconds,errors_caught_before_cross_review,total_real_errors,returned_rounds,notes\n"
        "HUNGVU,manual_only,TS_PILOT_REAL,16,1920,14,17,0,Soi tay\n"
        "HUNGVU,autoqc_assisted,TS_PILOT_REAL,16,480,16,17,0,Dung AutoQC\n",
        encoding="utf-8",
    )
    entries = load_manual_log(log_csv)

    cp1252_manifest = tmp_path / "MANIFEST_GROUNDTRUTH.csv"
    csv_bytes = (
        "anh,doi_tuong,loai_ca,ma_loi_ky_vong,muc_do,mo_ta_tieng_viet\n"
        "A01.jpg,TRAFFIC_LIGHT 1,Ca d??ng,BBOX_TOO_SMALL,ERROR,L?i nh? h?n 8x8\n"
        "A03.jpg,TRAFFIC_LIGHT 2,Ca âm khó,KHONG_BAO_LOI,PASS,H?p l?\n"
    ).encode("cp1252", errors="replace")
    cp1252_manifest.write_bytes(csv_bytes)
    gt = load_manifest_entries(cp1252_manifest, "TS_PILOT_REAL")
    assert len(gt) == 2
    assert gt[0].is_positive is True
    assert gt[1].is_positive is False

    protocol = {"manual_sec_per_frame": 45.0, "human_verify_sec_per_finding": 5.0}
    preds = [_make_error("A01.jpg", "A01.jpg::1", "BBOX_TOO_SMALL", "ERROR")]

    other_metrics = evaluate_system_predictions(
        system_name="Other_Reference_Tool",
        predictions=preds,
        ground_truth=gt,
        total_frames=16,
        latency_ms_total=100.0,
        protocol=protocol,
        suite_id="TS_PILOT_REAL",
        manual_logs=entries,
    )
    t022_metrics = evaluate_system_predictions(
        system_name="T022_AutoQC",
        predictions=preds,
        ground_truth=gt,
        total_frames=16,
        latency_ms_total=100.0,
        protocol=protocol,
        suite_id="TS_PILOT_REAL",
        manual_logs=entries,
    )
    assert other_metrics.manual_source_label == "[Ước lượng tham chiếu]"
    assert other_metrics.estimated_review_sec == pytest.approx(5.1, rel=1e-4)
    assert t022_metrics.manual_source_label == "[Đo thực tế]"
    assert t022_metrics.estimated_review_sec == pytest.approx(480.0, rel=1e-4)
    assert t022_metrics.speedup_vs_manual == pytest.approx(4.0, rel=1e-4)
