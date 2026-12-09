"""End-to-end UAT integration test for Minh-Lan-Hung escalation and session persistence."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server
from app.db import pool as db_pool
from app.db.cases import PostgresRulingStore


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL / DATABASE_URL not set")
    return url


def _ensure_clean_migrated_db(db_url: str) -> None:
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(ROOT),
        env={**os.environ, "DATABASE_URL": db_url},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"alembic upgrade failed:\n{proc.stdout}\n{proc.stderr}"


def test_uat_minh_lan_hung_escalation_and_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify full Minh-Lan-Hung escalation UAT, project isolation, and worker restart."""
    db_url = _get_test_db_url()
    db_pool.close_pool()
    orca_server._clear_session_cache()
    _ensure_clean_migrated_db(db_url)

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.delenv("ORCA_UPLOAD_ONLY", raising=False)
    monkeypatch.delenv("ORCA_ALLOW_CVAT", raising=False)
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")

    active_scope = {"project_slug": "uat-clean"}
    monkeypatch.setattr(
        orca_server,
        "_get_ruling_store",
        lambda project_slug="default", dataset_key="default": PostgresRulingStore(
            db_pool.get_pool(),
            project_slug=active_scope["project_slug"],
            dataset_key=dataset_key,
        ),
    )

    try:
        client = TestClient(orca_server.app)

        # Create a QC run first and capture its gate_decision
        run_resp = client.post(
            "/api/run",
            data={
                "preset_id": "demo_a_sample",
                "tolerance_px": "1.0",
                "min_width_px": "8.0",
                "iou_error_threshold": "0.90",
                "warn_ratio_hold_pct": "10",
            },
        )
        assert run_resp.status_code == 200
        run_data = run_resp.json()
        session_id = run_data["session_id"]
        initial_gate = run_data["gate_decision"]
        initial_error_count = len(run_data["errors"])

        # 1. Minh (Annotator) opens an ASK_LEAD finding
        open_resp = client.post(
            "/api/cases",
            json={
                "frame_id": "uat_frame_001.jpg",
                "annotation_id": "ann_uat_1",
                "error_type": "BBOX_TINY",
                "class_name": "car",
                "lane": "ASK_LEAD",
                "question": "Xe ở xa bị mờ có cần giữ nhãn không?",
                "actor": "Minh",
                "role": "Annotator",
            },
        )
        assert open_resp.status_code == 200
        case_1 = open_resp.json()["case"]
        case_1_id = case_1["case_id"]
        assert case_1["status"] == "OPEN"

        # Metrics start at (1, 1, 0)
        m1 = client.get("/api/process-metrics").json()
        assert (m1["total_cases"], m1["open_cases"], m1["answered_cases"]) == (1, 1, 0)

        # 2. Lan (QC) posts a Vietnamese diacritic note
        vi_note = "Xe bị che khuất một phần ở góc khung hình, đề nghị Lead xác nhận."
        msg_resp = client.post(
            f"/api/cases/{case_1_id}/messages",
            json={"actor": "Lan", "role": "QC", "text": vi_note},
        )
        assert msg_resp.status_code == 200
        thread = client.get(f"/api/cases/{case_1_id}/messages").json()
        assert any(m["text"] == vi_note and m["actor"] == "Lan" for m in thread["messages"])

        # 3. QC attempts to submit a ruling -> 403
        qc_ruling_resp = client.post(
            f"/api/cases/{case_1_id}/ruling",
            json={
                "decision": "VALID",
                "answer": "QC cannot rule",
                "actor": "Lan",
                "role": "QC",
            },
        )
        assert qc_ruling_resp.status_code == 403

        # 4. Hung (Lead) submits VALID -> metrics transition (1, 1, 0) -> (1, 0, 1)
        lead_ruling_resp = client.post(
            f"/api/cases/{case_1_id}/ruling",
            json={
                "decision": "VALID",
                "answer": "Giữ nhãn nếu nhìn rõ biển số hoặc thân xe > 8px.",
                "actor": "Hưng",
                "role": "Lead",
            },
        )
        assert lead_ruling_resp.status_code == 200
        ruled_case = lead_ruling_resp.json()["case"]
        assert ruled_case["status"] == "ANSWERED"
        assert ruled_case["decision"] == "VALID"

        m2 = client.get("/api/process-metrics").json()
        assert (m2["total_cases"], m2["open_cases"], m2["answered_cases"]) == (1, 0, 1)

        # gate_decision of the QC run remains unchanged
        session_check = client.get(f"/api/session/{session_id}").json()
        assert session_check["gate_decision"] == initial_gate

        # 5. Opening/inspecting another finding of same (error_type, class_name) returns precedent
        open_2_resp = client.post(
            "/api/cases",
            json={
                "frame_id": "uat_frame_002.jpg",
                "annotation_id": "ann_uat_2",
                "error_type": "BBOX_TINY",
                "class_name": "car",
                "lane": "ASK_LEAD",
                "question": "Trường hợp tương tự ở khung hình 2?",
                "actor": "Minh",
                "role": "Annotator",
            },
        )
        assert open_2_resp.status_code == 200
        case_2 = open_2_resp.json()["case"]
        assert case_1_id in case_2["precedent_ids"]

        prec_resp = client.get(
            "/api/precedents",
            params={"error_type": "BBOX_TINY", "class_name": "car"},
        )
        assert prec_resp.status_code == 200
        precedents = prec_resp.json()["precedents"]
        assert any(p["case_id"] == case_1_id for p in precedents)

        # 6. Second project uat-second using same frame_id sees only its own inbox & precedents
        active_scope["project_slug"] = "uat-second"
        second_inbox_before = client.get("/api/cases").json()["cases"]
        assert second_inbox_before == []

        second_precs = client.get(
            "/api/precedents",
            params={"error_type": "BBOX_TINY", "class_name": "car"},
        ).json()["precedents"]
        assert second_precs == []

        second_open = client.post(
            "/api/cases",
            json={
                "frame_id": "uat_frame_001.jpg",
                "annotation_id": "ann_uat_1",
                "error_type": "BBOX_TINY",
                "class_name": "car",
                "lane": "ASK_LEAD",
                "question": "Same frame_id in second project",
                "actor": "Minh",
                "role": "Annotator",
            },
        )
        assert second_open.status_code == 200
        second_case = second_open.json()["case"]
        assert second_case["precedent_ids"] == []
        second_inbox_after = client.get("/api/cases").json()["cases"]
        assert len(second_inbox_after) == 1
        assert second_inbox_after[0]["case_id"] == second_case["case_id"]

        # 7. Simulated restart: clear _SESSION_CACHE and close_pool(), then restore session
        orca_server._clear_session_cache()
        db_pool.close_pool()
        restarted_client = TestClient(orca_server.app)

        restored_resp = restarted_client.get(f"/api/session/{session_id}")
        assert restored_resp.status_code == 200
        restored = restored_resp.json()
        assert restored["session_id"] == session_id
        assert restored["gate_decision"] == initial_gate
        assert len(restored["errors"]) == initial_error_count
    finally:
        orca_server._clear_session_cache()
        db_pool.close_pool()


def test_seeded_benchmark_session_overlay_and_metrics_compatible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib.util

    seed_path = ROOT / "tests" / "perf" / "seed.py"
    spec = importlib.util.spec_from_file_location("perf_seed", seed_path)
    assert spec is not None and spec.loader is not None
    perf_seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(perf_seed)
    seed_benchmark_database = perf_seed.seed_database

    db_url = _get_test_db_url()
    monkeypatch.setenv("DATABASE_URL", db_url)
    orca_server._clear_session_cache()
    db_pool.close_pool()

    try:
        seed_benchmark_database(
            database_url=db_url,
            seed=42,
            projects=1,
            findings=10,
            cases=10,
            messages=10,
        )
        client = TestClient(orca_server.app)

        sess_resp = client.get("/api/session/bench-default")
        assert sess_resp.status_code == 200
        assert sess_resp.json()["profile"] == "cvat_bbox_polygon_polyline"

        overlay_resp = client.get("/api/overlay/bench-default", params={"error_index": 0, "show_all": "true"})
        assert overlay_resp.status_code == 200
        assert overlay_resp.headers["content-type"].startswith("image/png")

        metrics_resp = client.get("/api/process-metrics")
        assert metrics_resp.status_code == 200
        metrics = metrics_resp.json()
        assert metrics["total_cases"] == 10
        assert metrics["answered_cases"] == 7
        assert metrics["open_cases"] == 3
        assert metrics["median_time_to_ruling_min"] == 12.0
    finally:
        orca_server._clear_session_cache()
        db_pool.close_pool()
