"""Integration tests for project-scoped PostgreSQL schema and connection pool."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL / DATABASE_URL not set")
    return url


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(ROOT_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_alembic_upgrade_head_from_empty_and_idempotent() -> None:
    db_url = _get_test_db_url()

    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")

    first = _run_alembic(db_url, "upgrade", "head")
    assert first.returncode == 0, f"First upgrade failed:\n{first.stdout}\n{first.stderr}"

    second = _run_alembic(db_url, "upgrade", "head")
    assert second.returncode == 0, f"Second upgrade failed:\n{second.stdout}\n{second.stderr}"

    expected_tables = {
        "alembic_version",
        "projects",
        "datasets",
        "cases",
        "case_events",
        "case_precedents",
        "warning_reviews",
        "asset_blobs",
        "qc_runs",
        "qc_frames",
        "qc_findings",
    }
    with psycopg.connect(db_url) as conn:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
    actual_tables = {r[0] for r in rows}
    assert expected_tables.issubset(actual_tables)


def test_cross_project_foreign_keys_rejected() -> None:
    db_url = _get_test_db_url()
    upgrade = _run_alembic(db_url, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr

    p1 = uuid.uuid4()
    p2 = uuid.uuid4()
    d1 = uuid.uuid4()
    c1 = uuid.uuid4()

    with psycopg.connect(db_url) as conn:
        conn.execute(
            "INSERT INTO projects (id, slug, name) VALUES (%s, %s, %s)",
            (p1, f"p1-{p1.hex[:8]}", "Project 1"),
        )
        conn.execute(
            "INSERT INTO projects (id, slug, name) VALUES (%s, %s, %s)",
            (p2, f"p2-{p2.hex[:8]}", "Project 2"),
        )
        conn.execute(
            "INSERT INTO datasets (id, project_id, external_key, source_type, name) "
            "VALUES (%s, %s, %s, %s, %s)",
            (d1, p1, f"ext-{d1.hex[:8]}", "local", "Dataset 1"),
        )
        conn.execute(
            "INSERT INTO cases (id, project_id, dataset_id, case_code, error_type, "
            "class_name, frame_id, annotation_id, lane, status, question) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                c1,
                p1,
                d1,
                f"CASE-{c1.hex[:8]}",
                "missing_label",
                "car",
                "f001",
                "a001",
                "hard",
                "open",
                "Is this a car?",
            ),
        )
        conn.commit()

        # Cross-project cases -> datasets FK violation
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute(
                "INSERT INTO cases (id, project_id, dataset_id, case_code, error_type, "
                "class_name, frame_id, annotation_id, lane, status, question) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    uuid.uuid4(),
                    p2,
                    d1,
                    f"CASE-X-{uuid.uuid4().hex[:8]}",
                    "missing_label",
                    "car",
                    "f002",
                    "a002",
                    "hard",
                    "open",
                    "Cross-project case",
                ),
            )
        conn.rollback()

        # Cross-project case_events -> cases FK violation
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute(
                "INSERT INTO case_events (project_id, case_id, actor, role, action, note) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (p2, c1, "reviewer", "qc", "comment", "Cross-project event"),
            )
        conn.rollback()


def test_utf8_vietnamese_roundtrip() -> None:
    db_url = _get_test_db_url()
    upgrade = _run_alembic(db_url, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr

    pid = uuid.uuid4()
    did = uuid.uuid4()
    cid = uuid.uuid4()
    question_vi = (
        "Xe máy đi ngược chiều tại ngã tư?\n"
        "Cần kiểm tra nhãn `motorbike` và `pedestrian` — ưu tiên độ chính xác."
    )
    note_vi = "Đã duyệt trường hợp ngoại lệ:\n- Không che khuất\n- Đúng làn đường"

    with psycopg.connect(db_url) as conn:
        conn.execute(
            "INSERT INTO projects (id, slug, name) VALUES (%s, %s, %s)",
            (pid, f"vi-{pid.hex[:8]}", "Dự án kiểm thử Tiếng Việt"),
        )
        conn.execute(
            "INSERT INTO datasets (id, project_id, external_key, source_type, name) "
            "VALUES (%s, %s, %s, %s, %s)",
            (did, pid, f"ext-{did.hex[:8]}", "local", "Bộ dữ liệu giao thông"),
        )
        conn.execute(
            "INSERT INTO cases (id, project_id, dataset_id, case_code, error_type, "
            "class_name, frame_id, annotation_id, lane, status, question) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                cid,
                pid,
                did,
                f"CASE-VI-{cid.hex[:8]}",
                "ambiguous_class",
                "motorbike",
                "frame_01",
                "ann_01",
                "hard",
                "open",
                question_vi,
            ),
        )
        conn.execute(
            "INSERT INTO case_events (project_id, case_id, actor, role, action, note) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (pid, cid, "minh", "lead", "ruling", note_vi),
        )
        conn.commit()

        q_row = conn.execute(
            "SELECT question FROM cases WHERE project_id = %s AND id = %s",
            (pid, cid),
        ).fetchone()
        n_row = conn.execute(
            "SELECT note FROM case_events WHERE project_id = %s AND case_id = %s",
            (pid, cid),
        ).fetchone()

    assert q_row is not None and q_row[0] == question_vi
    assert n_row is not None and n_row[0] == note_vi


def test_pool_lifecycle_and_ensure_default_project(monkeypatch: pytest.MonkeyPatch) -> None:
    db_url = _get_test_db_url()
    upgrade = _run_alembic(db_url, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr

    monkeypatch.setenv("DATABASE_URL", db_url)
    from app.db import pool as db_pool

    db_pool.close_pool()
    try:
        assert db_pool.get_database_url() == db_url
        with db_pool.get_connection() as conn:
            pid_1 = db_pool.ensure_default_project(conn)
            pid_2 = db_pool.ensure_default_project(conn)
            assert pid_1 == pid_2
            row = conn.execute(
                "SELECT slug FROM projects WHERE id = %s", (pid_1,)
            ).fetchone()
            assert row is not None and row[0] == "default"
    finally:
        db_pool.close_pool()
