from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server  # noqa: E402
from qc_engine.process_metrics import compute_process_metrics  # noqa: E402
from qc_engine.rulings import CaseEvent, CaseRecord  # noqa: E402


def test_compute_process_metrics_empty_list() -> None:
    metrics = compute_process_metrics([])
    assert metrics["total_cases"] == 0
    assert metrics["open_cases"] == 0
    assert metrics["answered_cases"] == 0
    assert metrics["median_time_to_ruling_min"] is None
    assert metrics["precedent_hit_rate"] == 0.0
    assert metrics["cases_by_lane"] == {}


def test_compute_process_metrics_median_precedent_and_lanes() -> None:
    cases = [
        CaseRecord(
            case_id="C-1",
            error_type="E1",
            class_name="truck",
            frame_id="f1",
            annotation_id="a1",
            lane="ASK_MODELING",
            status="ANSWERED",
            question="Q1",
            decision="VALID",
            answer="A1",
            precedent_ids=[],
            events=[
                CaseEvent(ts="2026-12-08T00:00:00+00:00", actor="Minh", role="Annotator", action="OPEN", note="Q1"),
                CaseEvent(ts="2026-12-08T00:10:00+00:00", actor="Dũng", role="Modeling", action="RULING", note="A1"),
            ],
        ),
        CaseRecord(
            case_id="C-2",
            error_type="E1",
            class_name="truck",
            frame_id="f2",
            annotation_id="a2",
            lane="ASK_MODELING",
            status="ANSWERED",
            question="Q2",
            decision="VALID",
            answer="A2",
            precedent_ids=["C-1"],
            events=[
                CaseEvent(ts="2026-12-08T01:00:00+00:00", actor="Minh", role="Annotator", action="OPEN", note="Q2"),
                CaseEvent(ts="2026-12-08T01:30:00+00:00", actor="Dũng", role="Modeling", action="RULING", note="A2"),
            ],
        ),
        CaseRecord(
            case_id="C-3",
            error_type="E2",
            class_name="car",
            frame_id="f3",
            annotation_id="a3",
            lane="ASK_LEAD",
            status="OPEN",
            question="Q3",
            decision=None,
            answer="",
            precedent_ids=[],
            events=[
                CaseEvent(ts="2026-12-08T02:00:00+00:00", actor="Lan", role="QC", action="OPEN", note="Q3"),
            ],
        ),
        CaseRecord(
            case_id="C-4",
            error_type="E3",
            class_name="car",
            frame_id="f4",
            annotation_id="a4",
            lane="SELF_FIX",
            status="OPEN",
            question="Q4",
            decision=None,
            answer="",
            precedent_ids=[],
            events=[
                CaseEvent(ts="2026-12-08T03:00:00+00:00", actor="Minh", role="Annotator", action="OPEN", note="Q4"),
            ],
        ),
    ]
    metrics = compute_process_metrics(cases)
    assert metrics["total_cases"] == 4
    assert metrics["open_cases"] == 2
    assert metrics["answered_cases"] == 2
    assert metrics["median_time_to_ruling_min"] == 20.0
    assert metrics["precedent_hit_rate"] == 0.25
    assert metrics["cases_by_lane"] == {"ASK_MODELING": 2, "ASK_LEAD": 1, "SELF_FIX": 1}


def test_get_process_metrics_endpoint_on_empty_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("T022_RULINGS_PATH", str(tmp_path / "rulings.json"))
    client = TestClient(orca_server.app)
    resp = client.get("/api/process-metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_cases"] == 0
    assert data["median_time_to_ruling_min"] is None
    assert data["precedent_hit_rate"] == 0.0
