"""Deterministic triage routing for Auto-QC findings."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Literal

import yaml

from qc_engine.models import ErrorRecord

Lane = Literal["SELF_FIX", "ASK_LEAD", "ASK_MODELING"]

VALID_LANES: set[str] = {"SELF_FIX", "ASK_LEAD", "ASK_MODELING"}

DEFAULT_TRIAGE_RULES: dict[str, Any] = {
    "by_error_type": {},
    "by_cvat_issue_type": {
        "UNCERTAIN_CLASS": "ASK_MODELING",
        "UNCERTAIN_SCOPE": "ASK_MODELING",
        "UNCERTAIN_BOUNDARY": "ASK_LEAD",
        "LOW_VISIBILITY": "ASK_LEAD",
        "ATTRIBUTE_CHECK": "ASK_LEAD",
    },
    "by_severity": {
        "ERROR": "SELF_FIX",
        "WARNING": "ASK_LEAD",
    },
}


def _normalize_mapping(raw_section: Any, fallback: dict[str, str]) -> dict[str, str]:
    merged = dict(fallback)
    if isinstance(raw_section, dict):
        for key, value in raw_section.items():
            if isinstance(key, str) and isinstance(value, str) and value in VALID_LANES:
                merged[key] = value
    return merged


def load_triage_rules(path: Path) -> dict[str, Any]:
    """Load triage routing rules from YAML, falling back to defaults if missing or empty."""
    defaults = copy.deepcopy(DEFAULT_TRIAGE_RULES)
    if not path.is_file():
        return defaults
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return defaults
    if not isinstance(loaded, dict) or not loaded:
        return defaults

    return {
        "by_error_type": _normalize_mapping(loaded.get("by_error_type"), defaults["by_error_type"]),
        "by_cvat_issue_type": _normalize_mapping(
            loaded.get("by_cvat_issue_type"), defaults["by_cvat_issue_type"]
        ),
        "by_severity": _normalize_mapping(loaded.get("by_severity"), defaults["by_severity"]),
    }


def classify_lane(err: ErrorRecord, rules: dict[str, Any]) -> Lane:
    """Classify an ErrorRecord into SELF_FIX, ASK_LEAD, or ASK_MODELING."""
    by_error = rules.get("by_error_type") or {}
    if err.error_type in by_error and by_error[err.error_type] in VALID_LANES:
        return by_error[err.error_type]  # type: ignore[return-value]

    by_issue = rules.get("by_cvat_issue_type") or {}
    if err.cvat_issue_type and err.cvat_issue_type in by_issue and by_issue[err.cvat_issue_type] in VALID_LANES:
        return by_issue[err.cvat_issue_type]  # type: ignore[return-value]

    by_severity = rules.get("by_severity") or {}
    if err.severity in by_severity and by_severity[err.severity] in VALID_LANES:
        return by_severity[err.severity]  # type: ignore[return-value]

    return "SELF_FIX" if err.severity == "ERROR" else "ASK_LEAD"
