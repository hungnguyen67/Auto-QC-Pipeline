from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from qc_engine.models import ErrorRecord  # noqa: E402
from qc_engine.triage import classify_lane, load_triage_rules  # noqa: E402


def _make_err(
    *,
    error_type: str = "BBOX_TINY",
    severity: str = "ERROR",
    cvat_issue_type: str | None = None,
) -> ErrorRecord:
    return ErrorRecord(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        class_name="car",
        error_type=error_type,
        severity=severity,  # type: ignore[arg-type]
        message="test",
        location={},
        cvat_issue_type=cvat_issue_type,
    )


def test_error_without_cvat_issue_type_routes_to_self_fix() -> None:
    rules = load_triage_rules(ROOT / "configs" / "triage.yaml")
    err = _make_err(severity="ERROR", cvat_issue_type=None)
    assert classify_lane(err, rules) == "SELF_FIX"


def test_warning_with_attribute_check_routes_to_ask_lead() -> None:
    rules = load_triage_rules(ROOT / "configs" / "triage.yaml")
    err = _make_err(severity="WARNING", cvat_issue_type="ATTRIBUTE_CHECK")
    assert classify_lane(err, rules) == "ASK_LEAD"


def test_warning_with_uncertain_class_routes_to_ask_modeling() -> None:
    rules = load_triage_rules(ROOT / "configs" / "triage.yaml")
    err = _make_err(severity="WARNING", cvat_issue_type="UNCERTAIN_CLASS")
    assert classify_lane(err, rules) == "ASK_MODELING"


def test_error_with_uncertain_scope_routes_to_ask_modeling() -> None:
    rules = load_triage_rules(ROOT / "configs" / "triage.yaml")
    err = _make_err(severity="ERROR", cvat_issue_type="UNCERTAIN_SCOPE")
    assert classify_lane(err, rules) == "ASK_MODELING"


def test_by_error_type_overrides_by_cvat_issue_type() -> None:
    rules = {
        "by_error_type": {"CUSTOM_ERR": "ASK_LEAD"},
        "by_cvat_issue_type": {"UNCERTAIN_CLASS": "ASK_MODELING"},
        "by_severity": {"ERROR": "SELF_FIX", "WARNING": "ASK_LEAD"},
    }
    err = _make_err(
        error_type="CUSTOM_ERR",
        severity="ERROR",
        cvat_issue_type="UNCERTAIN_CLASS",
    )
    assert classify_lane(err, rules) == "ASK_LEAD"


def test_load_triage_rules_missing_or_empty_returns_defaults(tmp_path: Path) -> None:
    missing = load_triage_rules(tmp_path / "does_not_exist.yaml")
    empty_file = tmp_path / "empty.yaml"
    empty_file.write_text("", encoding="utf-8")
    empty = load_triage_rules(empty_file)

    for rules in (missing, empty):
        assert rules["by_cvat_issue_type"]["UNCERTAIN_CLASS"] == "ASK_MODELING"
        assert rules["by_cvat_issue_type"]["UNCERTAIN_SCOPE"] == "ASK_MODELING"
        assert rules["by_cvat_issue_type"]["UNCERTAIN_BOUNDARY"] == "ASK_LEAD"
        assert rules["by_cvat_issue_type"]["LOW_VISIBILITY"] == "ASK_LEAD"
        assert rules["by_cvat_issue_type"]["ATTRIBUTE_CHECK"] == "ASK_LEAD"
        assert rules["by_severity"]["ERROR"] == "SELF_FIX"
        assert rules["by_severity"]["WARNING"] == "ASK_LEAD"
