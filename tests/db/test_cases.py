"""Integration, concurrency, and transaction tests for PostgresRulingStore."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from psycopg_pool import ConnectionPool

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app.db.cases import CaseRulingConflictError, PostgresRulingStore  # noqa: E402
from qc_engine.case_discussion import add_case_message, list_case_messages  # noqa: E402


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL / DATABASE_URL not set")
    return url


@pytest.fixture(scope="module")
def db_pool() -> ConnectionPool:
    """Ensure schema is migrated and yield a ConnectionPool for case tests."""
    db_url = _get_test_db_url()
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(ROOT_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgrade.returncode == 0, upgrade.stderr

    pool = ConnectionPool(conninfo=db_url, min_size=2, max_size=8, open=True)
    try:
        yield pool
    finally:
        pool.close()


def _unique_project(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def test_concurrent_open_case_same_finding_is_idempotent(db_pool: ConnectionPool) -> None:
    """Two separate threads/connections opening the same finding get the same case_id."""
    project_slug = _unique_project("proj-idem")

    def _open() -> str:
        store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-1")
        record = store.open_case(
            frame_id="frame_001.jpg",
            annotation_id="ann_10",
            error_type="BBOX_TINY",
            class_name="car",
            lane="ASK_LEAD",
            question="Xe ở xa có cần gắn nhãn không?",
            actor="Minh",
            role="Annotator",
        )
        return record.case_id

    with ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(_open)
        f2 = executor.submit(_open)
        id1 = f1.result(timeout=10)
        id2 = f2.result(timeout=10)

    assert id1 == id2

    store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-1")
    cases = store.list_cases()
    assert len(cases) == 1
    assert len([ev for ev in cases[0].events if ev.action == "OPEN"]) == 1


def test_different_datasets_same_project_and_frame_create_distinct_cases(
    db_pool: ConnectionPool,
) -> None:
    """Two different datasets in the same project having the same frame_id create distinct cases."""
    project_slug = _unique_project("proj-multi-ds")
    store_a = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="dataset-a")
    store_b = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="dataset-b")

    case_a = store_a.open_case(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        error_type="BBOX_TINY",
        class_name="car",
        lane="ASK_LEAD",
        question="Dataset A question",
        actor="Minh",
        role="Annotator",
    )
    case_b = store_b.open_case(
        frame_id="frame_001.jpg",
        annotation_id="ann_1",
        error_type="BBOX_TINY",
        class_name="car",
        lane="ASK_LEAD",
        question="Dataset B question",
        actor="Lan",
        role="QC",
    )

    assert case_a.case_id != case_b.case_id
    all_cases = store_a.list_cases()
    assert {c.case_id for c in all_cases} == {case_a.case_id, case_b.case_id}


def test_record_ruling_rolls_back_if_case_event_insert_fails(
    db_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If inserting the RULING audit event fails, the case update rolls back completely."""
    project_slug = _unique_project("proj-rollback")
    store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-rb")
    opened = store.open_case(
        frame_id="frame_rb.jpg",
        annotation_id="ann_rb",
        error_type="CLASS_AMBIGUOUS",
        class_name="motorbike",
        lane="ASK_LEAD",
        question="Xe máy hay xe đạp điện?",
        actor="Minh",
        role="Annotator",
    )

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Simulated audit write failure")

    monkeypatch.setattr(store, "_insert_case_event", _boom)

    with pytest.raises(RuntimeError, match="Simulated audit write failure"):
        store.record_ruling(
            case_id=opened.case_id,
            decision="VALID",
            answer="Giữ nguyên nhãn motorbike.",
            actor="Hưng",
            role="Lead",
        )

    monkeypatch.undo()
    reloaded = store.get_case(opened.case_id)
    assert reloaded.status == "OPEN"
    assert reloaded.decision is None
    assert reloaded.answer == ""
    assert [ev.action for ev in reloaded.events] == ["OPEN"]


def test_concurrent_rulings_one_succeeds_one_raises_conflict(db_pool: ConnectionPool) -> None:
    """Concurrent rulings on an OPEN case: one succeeds, the other raises CaseRulingConflictError."""
    project_slug = _unique_project("proj-conflict")
    store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-cf")
    opened = store.open_case(
        frame_id="frame_cf.jpg",
        annotation_id="ann_cf",
        error_type="OCCLUDED_OBJECT",
        class_name="pedestrian",
        lane="ASK_MODELING",
        question="Bị che 70% có giữ box không?",
        actor="Lan",
        role="QC",
    )

    def _rule(actor: str) -> str:
        local_store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-cf")
        try:
            rec = local_store.record_ruling(
                case_id=opened.case_id,
                decision="VALID",
                answer=f"Chốt bởi {actor}",
                actor=actor,
                role="Lead",
            )
            return f"OK:{rec.answer}"
        except CaseRulingConflictError:
            return "CONFLICT"

    with ThreadPoolExecutor(max_workers=2) as executor:
        r1 = executor.submit(_rule, "Lead-1")
        r2 = executor.submit(_rule, "Lead-2")
        outcomes = [r1.result(timeout=10), r2.result(timeout=10)]

    assert sorted(outcomes)[0] == "CONFLICT"
    assert sorted(outcomes)[1].startswith("OK:")

    final = store.get_case(opened.case_id)
    assert final.status == "ANSWERED"
    assert len([ev for ev in final.events if ev.action == "RULING"]) == 1


def test_append_message_and_ordering(db_pool: ConnectionPool) -> None:
    """append_message writes MESSAGE events and returns them ordered by (ts, seq, id)."""
    project_slug = _unique_project("proj-msg")
    store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key="ds-msg")
    opened = store.open_case(
        frame_id="frame_msg.jpg",
        annotation_id="ann_msg",
        error_type="BBOX_TINY",
        class_name="car",
        lane="ASK_LEAD",
        question="Cần trao đổi thêm.",
        actor="Minh",
        role="Annotator",
    )

    m1 = add_case_message(store, opened.case_id, actor="Minh", role="Annotator", text="Tin nhắn 1")
    m2 = add_case_message(store, opened.case_id, actor="Hưng", role="Lead", text="Tin nhắn 2")
    m3 = add_case_message(store, opened.case_id, actor="Lan", role="QC", text="Tin nhắn 3")

    assert m1["text"] == "Tin nhắn 1"
    assert m2["text"] == "Tin nhắn 2"
    assert m3["text"] == "Tin nhắn 3"

    listed = list_case_messages(store, opened.case_id)
    assert [m["text"] for m in listed] == ["Tin nhắn 1", "Tin nhắn 2", "Tin nhắn 3"]

    reloaded = store.get_case(opened.case_id)
    assert [m["text"] for m in reloaded.messages] == ["Tin nhắn 1", "Tin nhắn 2", "Tin nhắn 3"]


def test_sql_compute_process_metrics_matches_python_reference(db_pool: ConnectionPool) -> None:
    """SQL-backed compute_metrics matches compute_process_metrics on empty and populated stores."""
    empty_slug = _unique_project("proj-empty-metrics")
    empty_store = PostgresRulingStore(db_pool, project_slug=empty_slug, dataset_key="ds-m0")
    empty_metrics = empty_store.compute_metrics()
    assert empty_metrics == {
        "total_cases": 0,
        "open_cases": 0,
        "answered_cases": 0,
        "median_time_to_ruling_min": None,
        "precedent_hit_rate": 0.0,
        "cases_by_lane": {},
    }

    pop_slug = _unique_project("proj-pop-metrics")
    store = PostgresRulingStore(db_pool, project_slug=pop_slug, dataset_key="ds-m1")

    c1 = store.open_case(
        frame_id="f1.jpg",
        annotation_id="a1",
        error_type="E1",
        class_name="truck",
        lane="ASK_MODELING",
        question="Q1",
        actor="Minh",
        role="Annotator",
    )
    store.record_ruling(c1.case_id, decision="VALID", answer="A1", actor="Dũng", role="Modeling")

    # c2 has same (error_type, class_name) as answered c1 -> gets 1 precedent link
    c2 = store.open_case(
        frame_id="f2.jpg",
        annotation_id="a2",
        error_type="E1",
        class_name="truck",
        lane="ASK_MODELING",
        question="Q2",
        actor="Minh",
        role="Annotator",
    )
    store.record_ruling(c2.case_id, decision="VALID", answer="A2", actor="Dũng", role="Modeling")

    store.open_case(
        frame_id="f3.jpg",
        annotation_id="a3",
        error_type="E2",
        class_name="car",
        lane="ASK_LEAD",
        question="Q3",
        actor="Lan",
        role="QC",
    )
    store.open_case(
        frame_id="f4.jpg",
        annotation_id="a4",
        error_type="E3",
        class_name="car",
        lane="SELF_FIX",
        question="Q4",
        actor="Minh",
        role="Annotator",
    )

    # Set deterministic OPEN and RULING timestamps (10 min and 30 min -> median 20.0)
    t0 = datetime(2026, 12, 8, 0, 0, 0, tzinfo=timezone.utc)
    with db_pool.connection() as conn:
        for case_code, delta_min in [(c1.case_id, 10), (c2.case_id, 30)]:
            row = conn.execute(
                "SELECT c.project_id, c.id FROM cases c "
                "JOIN projects p ON p.id = c.project_id "
                "WHERE p.slug = %s AND c.case_code = %s",
                (pop_slug, case_code),
            ).fetchone()
            assert row is not None
            pid, cid = row[0], row[1]
            conn.execute(
                "UPDATE case_events SET ts = %s WHERE project_id = %s AND case_id = %s AND action = 'OPEN'",
                (t0, pid, cid),
            )
            conn.execute(
                "UPDATE case_events SET ts = %s WHERE project_id = %s AND case_id = %s AND action = 'RULING'",
                (t0 + timedelta(minutes=delta_min), pid, cid),
            )
        conn.commit()

    metrics = store.compute_metrics()
    assert metrics["total_cases"] == 4
    assert metrics["open_cases"] == 2
    assert metrics["answered_cases"] == 2
    assert metrics["median_time_to_ruling_min"] == 20.0
    assert metrics["precedent_hit_rate"] == 0.25
    assert metrics["cases_by_lane"] == {"ASK_MODELING": 2, "ASK_LEAD": 1, "SELF_FIX": 1}


def test_orca_server_postgres_wiring_and_409_conflict(
    db_pool: ConnectionPool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_get_ruling_store returns PostgresRulingStore when DATABASE_URL is set and maps conflicts to 409."""
    from fastapi.testclient import TestClient

    from app import orca_server
    from app.db import pool as db_pool_mod

    db_url = _get_test_db_url()
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.delenv("T022_RULINGS_PATH", raising=False)

    project_slug = _unique_project("proj-api")
    orig_get_store = orca_server._get_ruling_store

    def _scoped_store() -> PostgresRulingStore:
        store = orig_get_store(project_slug=project_slug, dataset_key="api-ds")
        assert isinstance(store, PostgresRulingStore)
        return store

    assert isinstance(orig_get_store(), PostgresRulingStore)
    monkeypatch.setattr(orca_server, "_get_ruling_store", _scoped_store)

    client = TestClient(orca_server.app)
    open_resp = client.post(
        "/api/cases",
        json={
            "frame_id": "f_api.jpg",
            "annotation_id": "a_api",
            "error_type": "BBOX_TINY",
            "class_name": "car",
            "lane": "ASK_LEAD",
            "question": "API test question",
            "actor": "Minh",
            "role": "Annotator",
        },
    )
    assert open_resp.status_code == 200
    case_id = open_resp.json()["case"]["case_id"]

    first_ruling = client.post(
        f"/api/cases/{case_id}/ruling",
        json={
            "decision": "VALID",
            "answer": "First ruling",
            "actor": "Hưng",
            "role": "Lead",
        },
    )
    assert first_ruling.status_code == 200

    second_ruling = client.post(
        f"/api/cases/{case_id}/ruling",
        json={
            "decision": "INVALID",
            "answer": "Second ruling",
            "actor": "Hưng",
            "role": "Lead",
        },
    )
    assert second_ruling.status_code == 409

    metrics_resp = client.get("/api/process-metrics")
    assert metrics_resp.status_code == 200
    assert metrics_resp.json()["answered_cases"] == 1

    db_pool_mod.close_pool()
