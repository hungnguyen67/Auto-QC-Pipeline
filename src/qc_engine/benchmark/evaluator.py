"""Ground truth manifest loader, manual log loader, and 1-to-1 benchmark evaluator."""
from __future__ import annotations

import csv
from dataclasses import dataclass
import io
from pathlib import Path
import statistics
import time
from typing import Any, Callable, Literal, Optional

from qc_engine.models import ErrorRecord


ManualSourceLabel = Literal["[Đo thực tế]", "[Ước lượng tham chiếu]"]

MANUAL_LOG_REQUIRED_COLS: tuple[str, ...] = (
    "reviewer_name",
    "mode",
    "suite_id",
    "frame_count",
    "total_seconds",
    "errors_caught_before_cross_review",
    "total_real_errors",
    "returned_rounds",
    "notes",
)

BENCHMARK_MANIFEST_REQUIRED_COLS: tuple[str, ...] = (
    "tc_id",
    "suite_id",
    "frame_id",
    "is_positive",
    "expected_error_type",
    "expected_severity",
)

MENTOR_MANIFEST_REQUIRED_COLS: tuple[str, ...] = (
    "anh",
    "doi_tuong",
    "loai_ca",
    "ma_loi_ky_vong",
    "muc_do",
    "mo_ta_tieng_viet",
)


@dataclass(frozen=True)
class ManifestEntry:
    """Normalized ground truth entry (positive defect or hard negative valid sample)."""

    tc_id: str
    suite_id: str
    frame_id: str
    is_positive: bool
    expected_error_type: Optional[str]
    expected_severity: Optional[str]
    annotation_hint: Optional[str]
    source: str = ""
    description_vi: str = ""


@dataclass(frozen=True)
class ManualLogEntry:
    """Measured human review timing entry from configs/manual_log.template.csv."""

    reviewer_name: str
    mode: Literal["manual_only", "autoqc_assisted"]
    suite_id: str
    frame_count: int
    total_seconds: float
    errors_caught_before_cross_review: int
    total_real_errors: int
    returned_rounds: int
    notes: str
    job_id: str = ""


@dataclass
class BenchmarkMetrics:
    """Quantitative benchmark metrics for one system on one suite or OVERALL."""

    system_name: str
    suite_id: str
    tp: int
    fp: int
    fn: int
    hard_neg_total: int
    hard_neg_fp: int
    hard_neg_fp_rate: float
    precision: float
    recall: float
    f1: float
    error_tp: int
    error_fp: int
    error_fn: int
    error_only_precision: float
    error_only_recall: float
    error_only_f1: float
    latency_ms_total: float
    latency_ms_per_frame: float
    estimated_review_sec: float
    speedup_vs_manual: float
    gate_match_rate: float
    manual_source_label: ManualSourceLabel


def _safe_div(num: float, den: float) -> float:
    return float(num / den) if den > 0 else 0.0


def _compute_f1(precision: float, recall: float) -> float:
    return (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0


def _parse_bool(raw: str, *, path: Path, line_no: int) -> bool:
    cleaned = raw.strip().lower()
    if cleaned in {"true", "1", "yes"}:
        return True
    if cleaned in {"false", "0", "no"}:
        return False
    raise ValueError(f"{path}:{line_no}: invalid boolean value {raw!r} for is_positive")


def _read_csv_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1258", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("utf-8-sig", raw, 0, 1, f"Unable to decode {path} with utf-8-sig, cp1258, or cp1252")


def load_manifest_entries(csv_path: Path, suite_id: str) -> list[ManifestEntry]:
    """Load either a 9-column benchmark manifest or 6-column Vietnamese mentor manifest."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Manifest CSV not found: {path}")

    text = _read_csv_text_with_fallback(path)
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = set(reader.fieldnames or [])
    if not fieldnames:
        raise ValueError(f"{path}:1: empty CSV header")

    entries: list[ManifestEntry] = []
    if set(BENCHMARK_MANIFEST_REQUIRED_COLS).issubset(fieldnames):
        for line_no, row in enumerate(reader, start=2):
            frame_id = str(row.get("frame_id") or "").strip()
            if not frame_id:
                raise ValueError(f"{path}:{line_no}: missing frame_id")
            is_pos = _parse_bool(str(row.get("is_positive") or ""), path=path, line_no=line_no)
            exp_err = str(row.get("expected_error_type") or "").strip() or None
            exp_sev = str(row.get("expected_severity") or "").strip().upper() or None
            if not is_pos or (exp_sev == "PASS") or (exp_err in {"NONE", "KHONG_BAO_LOI"}):
                is_pos = False
                exp_err = None
                exp_sev = "PASS"
            entries.append(
                ManifestEntry(
                    tc_id=str(row.get("tc_id") or f"TC-{line_no - 1}").strip(),
                    suite_id=str(row.get("suite_id") or suite_id).strip(),
                    frame_id=frame_id,
                    is_positive=is_pos,
                    expected_error_type=exp_err,
                    expected_severity=exp_sev,
                    annotation_hint=(str(row.get("annotation_hint") or "").strip() or None),
                    source=str(row.get("source") or "").strip(),
                    description_vi=str(row.get("description_vi") or "").strip(),
                )
            )
        return entries

    if set(MENTOR_MANIFEST_REQUIRED_COLS).issubset(fieldnames):
        for line_no, row in enumerate(reader, start=2):
            frame_id = str(row.get("anh") or "").strip()
            if not frame_id:
                raise ValueError(f"{path}:{line_no}: missing 'anh' value")
            raw_err = str(row.get("ma_loi_ky_vong") or "").strip()
            raw_sev = str(row.get("muc_do") or "").strip().upper()
            is_hn = raw_sev == "PASS" or raw_err.upper() in {"KHONG_BAO_LOI", "NONE", ""}
            entries.append(
                ManifestEntry(
                    tc_id=f"{suite_id}-{line_no - 1:02d}",
                    suite_id=suite_id,
                    frame_id=frame_id,
                    is_positive=not is_hn,
                    expected_error_type=None if is_hn else raw_err,
                    expected_severity="PASS" if is_hn else raw_sev,
                    annotation_hint=(str(row.get("doi_tuong") or "").strip() or None),
                    source="mentor_test",
                    description_vi=str(row.get("mo_ta_tieng_viet") or "").strip(),
                )
            )
        return entries

    raise ValueError(
        f"{path}:1: unrecognized manifest header {sorted(fieldnames)}; "
        f"expected either {BENCHMARK_MANIFEST_REQUIRED_COLS} or {MENTOR_MANIFEST_REQUIRED_COLS}"
    )


def _parse_non_neg_int(val: str, *, col: str, path: Path, line_no: int) -> int:
    try:
        parsed = int(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{path}:{line_no}: column {col!r} must be an integer, got {val!r}") from exc
    if parsed < 0:
        raise ValueError(f"{path}:{line_no}: column {col!r} must be >= 0, got {parsed}")
    return parsed


def _parse_non_neg_float(val: str, *, col: str, path: Path, line_no: int) -> float:
    try:
        parsed = float(val)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{path}:{line_no}: column {col!r} must be numeric, got {val!r}") from exc
    if parsed < 0:
        raise ValueError(f"{path}:{line_no}: column {col!r} must be >= 0, got {parsed}")
    return parsed


def load_manual_log(csv_path: Path) -> list[ManualLogEntry]:
    """Load and validate measured reviewer timing entries from CSV."""
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Manual log CSV not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = set(reader.fieldnames or [])
        missing = [c for c in MANUAL_LOG_REQUIRED_COLS if c not in fieldnames]
        if missing:
            raise ValueError(f"{path}:1: missing required columns: {', '.join(missing)}")

        entries: list[ManualLogEntry] = []
        for line_no, row in enumerate(reader, start=2):
            mode = str(row.get("mode") or "").strip()
            if mode not in {"manual_only", "autoqc_assisted"}:
                raise ValueError(
                    f"{path}:{line_no}: invalid mode {mode!r}; expected 'manual_only' or 'autoqc_assisted'"
                )
            reviewer = str(row.get("reviewer_name") or "").strip()
            suite_id = str(row.get("suite_id") or "").strip()
            if not reviewer or not suite_id:
                raise ValueError(f"{path}:{line_no}: reviewer_name and suite_id must be non-empty")

            entry = ManualLogEntry(
                reviewer_name=reviewer,
                mode=mode,  # type: ignore[arg-type]
                suite_id=suite_id,
                frame_count=_parse_non_neg_int(
                    str(row.get("frame_count") or ""), col="frame_count", path=path, line_no=line_no
                ),
                total_seconds=_parse_non_neg_float(
                    str(row.get("total_seconds") or ""), col="total_seconds", path=path, line_no=line_no
                ),
                errors_caught_before_cross_review=_parse_non_neg_int(
                    str(row.get("errors_caught_before_cross_review") or ""),
                    col="errors_caught_before_cross_review",
                    path=path,
                    line_no=line_no,
                ),
                total_real_errors=_parse_non_neg_int(
                    str(row.get("total_real_errors") or ""),
                    col="total_real_errors",
                    path=path,
                    line_no=line_no,
                ),
                returned_rounds=_parse_non_neg_int(
                    str(row.get("returned_rounds") or ""),
                    col="returned_rounds",
                    path=path,
                    line_no=line_no,
                ),
                notes=str(row.get("notes") or "").strip(),
                job_id=str(row.get("job_id") or suite_id).strip() or suite_id,
            )
            if entry.errors_caught_before_cross_review > entry.total_real_errors:
                raise ValueError(
                    f"{path}:{line_no}: errors_caught_before_cross_review cannot exceed total_real_errors"
                )
            entries.append(entry)
    return entries


def measure_runner_latency_ms(
    runner: Callable[[], list[ErrorRecord]],
    warmup_runs: int = 1,
    timed_runs: int = 5,
) -> tuple[list[ErrorRecord], float]:
    """Run warm-up pass(es) followed by timed runs and return (predictions, median_ms)."""
    preds: list[ErrorRecord] = []
    for _ in range(max(0, warmup_runs)):
        preds = runner()

    timings_ms: list[float] = []
    for _ in range(max(1, timed_runs)):
        t0 = time.perf_counter()
        preds = runner()
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
    return preds, float(statistics.median(timings_ms))


def _match_one_to_one(
    predictions: list[ErrorRecord],
    positives: list[ManifestEntry],
) -> tuple[int, int, int, list[ErrorRecord], list[ManifestEntry]]:
    """Greedy 1-to-1 matching prioritizing (frame_id, annotation_hint, error_type), then (frame_id, error_type)."""
    unmatched_preds = set(range(len(predictions)))
    unmatched_gt = set(range(len(positives)))

    # Pass 1: exact (frame_id, annotation_hint, error_type)
    for gi in sorted(list(unmatched_gt)):
        gt = positives[gi]
        if not gt.annotation_hint:
            continue
        for pi in sorted(list(unmatched_preds)):
            pred = predictions[pi]
            if (
                pred.frame_id == gt.frame_id
                and pred.annotation_id == gt.annotation_hint
                and pred.error_type == gt.expected_error_type
            ):
                unmatched_gt.remove(gi)
                unmatched_preds.remove(pi)
                break

    # Pass 2: fallback (frame_id, error_type)
    for gi in sorted(list(unmatched_gt)):
        gt = positives[gi]
        for pi in sorted(list(unmatched_preds)):
            pred = predictions[pi]
            if pred.frame_id == gt.frame_id and pred.error_type == gt.expected_error_type:
                unmatched_gt.remove(gi)
                unmatched_preds.remove(pi)
                break

    tp = len(positives) - len(unmatched_gt)
    fp = len(unmatched_preds)
    fn = len(unmatched_gt)
    unmatched_pred_objs = [predictions[i] for i in sorted(unmatched_preds)]
    unmatched_gt_objs = [positives[i] for i in sorted(unmatched_gt)]
    return tp, fp, fn, unmatched_pred_objs, unmatched_gt_objs


def _count_hard_negative_fps(
    hard_negatives: list[ManifestEntry],
    all_predictions: list[ErrorRecord],
    unmatched_fps: list[ErrorRecord],
) -> int:
    pred_ann_keys = {(p.frame_id, p.annotation_id) for p in all_predictions}
    unmatched_fp_frames = {p.frame_id for p in unmatched_fps}
    fp_count = 0
    for hn in hard_negatives:
        hint = hn.annotation_hint or ""
        is_exact_id = "::" in hint or hint == "FRAME"
        if is_exact_id:
            if (hn.frame_id, hint) in pred_ann_keys:
                fp_count += 1
        elif hn.frame_id in unmatched_fp_frames:
            fp_count += 1
    return fp_count


def _derive_gate(predictions: list[ErrorRecord], total_frames: int, warn_ratio_hold: float = 0.10) -> str:
    if any(p.severity == "ERROR" for p in predictions):
        return "REWORK"
    warn_frames = {p.frame_id for p in predictions if p.severity == "WARNING"}
    ratio = len(warn_frames) / max(1, total_frames)
    return "HOLD" if ratio >= warn_ratio_hold else "RELEASE"


def evaluate_system_predictions(
    system_name: str,
    predictions: list[ErrorRecord],
    ground_truth: list[ManifestEntry],
    total_frames: int,
    latency_ms_total: float,
    protocol: dict[str, Any],
    *,
    suite_id: str = "OVERALL",
    expected_gate: str = "REWORK",
    actual_gate: Optional[str] = None,
    warn_ratio_hold: float = 0.10,
    manual_logs: Optional[list[ManualLogEntry]] = None,
) -> BenchmarkMetrics:
    """Evaluate a system's predictions against normalized ManifestEntry ground truth."""
    positives = [g for g in ground_truth if g.is_positive]
    hard_negatives = [g for g in ground_truth if not g.is_positive]

    tp, fp, fn, unmatched_fps, _ = _match_one_to_one(predictions, positives)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _compute_f1(precision, recall)

    err_preds = [p for p in predictions if p.severity == "ERROR"]
    err_gt = [g for g in positives if (g.expected_severity or "").upper() == "ERROR"]
    e_tp, e_fp, e_fn, _, _ = _match_one_to_one(err_preds, err_gt)
    e_prec = _safe_div(e_tp, e_tp + e_fp)
    e_rec = _safe_div(e_tp, e_tp + e_fn)
    e_f1 = _compute_f1(e_prec, e_rec)

    hn_total = len(hard_negatives)
    hn_fp = _count_hard_negative_fps(hard_negatives, predictions, unmatched_fps)
    hn_fp_rate = _safe_div(hn_fp, hn_total)

    resolved_gate = actual_gate or _derive_gate(predictions, total_frames, warn_ratio_hold=warn_ratio_hold)
    gate_match_rate = 1.0 if resolved_gate == expected_gate else 0.0

    manual_sec_per_frame = float(protocol.get("manual_sec_per_frame", 45.0))
    verify_sec_per_finding = float(protocol.get("human_verify_sec_per_finding", 5.0))
    manual_source_label: ManualSourceLabel = "[Ước lượng tham chiếu]"

    scoped_logs = [
        entry for entry in (manual_logs or []) if suite_id == "OVERALL" or entry.suite_id == suite_id
    ]
    manual_only_secs = sum(e.total_seconds for e in scoped_logs if e.mode == "manual_only")
    assisted_secs = sum(e.total_seconds for e in scoped_logs if e.mode == "autoqc_assisted")
    manual_ref_sec = manual_only_secs if manual_only_secs > 0 else total_frames * manual_sec_per_frame

    if system_name == "T022_AutoQC" and manual_only_secs > 0 and assisted_secs > 0:
        manual_source_label = "[Đo thực tế]"
        estimated_review_sec = assisted_secs
        speedup = _safe_div(manual_only_secs, assisted_secs)
    else:
        estimated_review_sec = (latency_ms_total / 1000.0) + (len(predictions) * verify_sec_per_finding)
        speedup = _safe_div(manual_ref_sec, estimated_review_sec)

    return BenchmarkMetrics(
        system_name=system_name,
        suite_id=suite_id,
        tp=tp,
        fp=fp,
        fn=fn,
        hard_neg_total=hn_total,
        hard_neg_fp=hn_fp,
        hard_neg_fp_rate=round(hn_fp_rate, 4),
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        error_tp=e_tp,
        error_fp=e_fp,
        error_fn=e_fn,
        error_only_precision=round(e_prec, 4),
        error_only_recall=round(e_rec, 4),
        error_only_f1=round(e_f1, 4),
        latency_ms_total=round(latency_ms_total, 2),
        latency_ms_per_frame=round(_safe_div(latency_ms_total, max(1, total_frames)), 2),
        estimated_review_sec=round(estimated_review_sec, 2),
        speedup_vs_manual=round(speedup, 4),
        gate_match_rate=gate_match_rate,
        manual_source_label=manual_source_label,
    )
