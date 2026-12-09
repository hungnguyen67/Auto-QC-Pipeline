from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("T022_RULINGS_PATH", str(tmp_path / "rulings.json"))
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")
    orca_server._clear_session_cache()
    return TestClient(orca_server.app)


def test_cases_open_ruling_precedents_and_gate_unchanged(client: TestClient) -> None:
    run_resp = client.post("/api/run", data={"preset_id": "demo_a_sample"})
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    session_id = run_data["session_id"]
    initial_gate = run_data["gate_decision"]
    first_err = run_data["errors"][0]

    open_resp = client.post(
        "/api/cases",
        json={
            "frame_id": first_err["frame_id"],
            "annotation_id": first_err["annotation_id"],
            "error_type": first_err["error_type"],
            "class_name": first_err["class_name"],
            "lane": first_err["lane"],
            "question": "Ca này xử lý thế nào?",
            "actor": "Minh",
            "role": "Annotator",
        },
    )
    assert open_resp.status_code == 200
    case_data = open_resp.json()["case"]
    case_id = case_data["case_id"]
    assert case_data["status"] == "OPEN"

    # Annotator cannot submit ruling -> 403
    forbidden = client.post(
        f"/api/cases/{case_id}/ruling",
        json={
            "decision": "VALID",
            "answer": "Tôi tự chốt",
            "actor": "Minh",
            "role": "Annotator",
        },
    )
    assert forbidden.status_code == 403

    # Lead submits ruling -> 200
    ruling_resp = client.post(
        f"/api/cases/{case_id}/ruling",
        json={
            "decision": "VALID",
            "answer": "Hợp lệ theo guideline mục 2.4.",
            "actor": "Hưng",
            "role": "Lead",
        },
    )
    assert ruling_resp.status_code == 200
    assert ruling_resp.json()["case"]["status"] == "ANSWERED"

    # Precedents endpoint returns answered case
    prec_resp = client.get(
        "/api/precedents",
        params={"error_type": first_err["error_type"], "class_name": first_err["class_name"]},
    )
    assert prec_resp.status_code == 200
    precedents = prec_resp.json()["precedents"]
    assert len(precedents) == 1
    assert precedents[0]["case_id"] == case_id

    # Gate decision of QC session remains unchanged
    session_resp = client.get(f"/api/session/{session_id}")
    assert session_resp.status_code == 200
    assert session_resp.json()["gate_decision"] == initial_gate


def test_cases_validation_and_404(client: TestClient) -> None:
    empty_q = client.post(
        "/api/cases",
        json={
            "frame_id": "f1.jpg",
            "annotation_id": "a1",
            "error_type": "BBOX_TINY",
            "class_name": "car",
            "lane": "ASK_LEAD",
            "question": "   ",
            "actor": "Minh",
            "role": "Annotator",
        },
    )
    assert empty_q.status_code == 422

    missing = client.post(
        "/api/cases/C-00000000/ruling",
        json={
            "decision": "VALID",
            "answer": "OK",
            "actor": "Hưng",
            "role": "Lead",
        },
    )
    assert missing.status_code == 404


def test_case_private_discussion_endpoints_keep_gate_unchanged(client: TestClient) -> None:
    run_resp = client.post("/api/run", data={"preset_id": "demo_a_sample"})
    assert run_resp.status_code == 200
    session_id = run_resp.json()["session_id"]
    initial_gate = run_resp.json()["gate_decision"]
    first_err = run_resp.json()["errors"][0]

    open_resp = client.post(
        "/api/cases",
        json={
            "frame_id": first_err["frame_id"],
            "annotation_id": first_err["annotation_id"],
            "error_type": first_err["error_type"],
            "class_name": first_err["class_name"],
            "lane": first_err["lane"],
            "question": "Thảo luận nội bộ ca này?",
            "actor": "Minh",
            "role": "Annotator",
        },
    )
    case_id = open_resp.json()["case"]["case_id"]

    msg_resp = client.post(
        f"/api/cases/{case_id}/messages",
        json={"actor": "Lan", "role": "QC", "text": "Đã kiểm tra frame, cần Modeling xem."},
    )
    assert msg_resp.status_code == 200
    assert msg_resp.json()["message"]["actor"] == "Lan"

    bad_role = client.post(
        f"/api/cases/{case_id}/messages",
        json={"actor": "X", "role": "UnknownRole", "text": "test"},
    )
    assert bad_role.status_code == 422

    list_resp = client.get(f"/api/cases/{case_id}/messages")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["messages"]) == 1
    assert list_resp.json()["card"]["case_id"] == case_id

    missing_msgs = client.get("/api/cases/C-00000000/messages")
    assert missing_msgs.status_code == 404

    session_resp = client.get(f"/api/session/{session_id}")
    assert session_resp.json()["gate_decision"] == initial_gate
