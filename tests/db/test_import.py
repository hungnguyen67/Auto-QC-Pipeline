"""Integration and CLI tests for the idempotent legacy JSON importer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from psycopg_pool import ConnectionPool

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app.db.cases import PostgresRulingStore  # noqa: E402
from app.db.reviews import load_warning_reviews  # noqa: E402
from scripts.import_legacy_state import (  # noqa: E402
    import_legacy_state,
    inspect_legacy_files,
)


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL / DATABASE_URL not set")
    return url


@pytest.fixture(scope="module")
def db_pool() -> ConnectionPool:
    """Ensure schema is migrated and yield a ConnectionPool for import tests."""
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

    pool = ConnectionPool(conninfo=db_url, min_size=1, max_size=4, open=True)
    try:
        yield pool
    finally:
        pool.close()


def _unique_project(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _write_sample_files(tmp_path: Path) -> tuple[Path, Path]:
    rulings_payload = {
        "cases": [
            {
                "case_id": "C-1407bb2f",
                "error_type": "INVALID_CLASS_NAME",
                "class_name": "person",
                "frame_id": "G01_B007.jpg",
                "annotation_id": "G01_B007.jpg::shape_0",
                "lane": "ASK_MODELING",
                "status": "ANSWERED",
                "question": "Xe tải bị cột điện che tách làm 2 polygon có hợp lệ không?",
                "decision": "VALID",
                "answer": "Hợp lệ, giữ nguyên nhãn và bật occluded=true.",
                "precedent_ids": [],
                "events": [
                    {
                        "ts": "2026-12-09T01:57:36.007592+00:00",
                        "actor": "Minh",
                        "role": "Annotator",
                        "action": "OPEN",
                        "note": "Xe tải bị cột điện che tách làm 2 polygon có hợp lệ không?",
                    },
                    {
                        "ts": "2026-12-09T01:57:47.883800+00:00",
                        "actor": "Lan",
                        "role": "QC",
                        "action": "MESSAGE",
                        "note": "Đã kiểm tra frame, cần Lead/Modeling xác nhận theo guideline mục 2.4.",
                    },
                    {
                        "ts": "2026-12-09T01:57:58.231434+00:00",
                        "actor": "Hung",
                        "role": "Lead",
                        "action": "RULING",
                        "note": "[VALID] Hợp lệ, giữ nguyên nhãn và bật occluded=true.",
                    },
                ],
                "messages": [
                    {
                        "ts": "2026-12-09T01:57:47.883800+00:00",
                        "actor": "Lan",
                        "role": "QC",
                        "text": "Đã kiểm tra frame, cần Lead/Modeling xác nhận theo guideline mục 2.4.",
                    }
                ],
            },
            {
                "case_id": "C-12ca692d",
                "error_type": "INVALID_CLASS_NAME",
                "class_name": "person",
                "frame_id": "G01_B007_DUP.jpg",
                "annotation_id": "G01_B007_DUP.jpg::shape_0",
                "lane": "ASK_MODELING",
                "status": "OPEN",
                "question": "Ca tương tự cần kiểm tra theo tiền lệ.",
                "decision": None,
                "answer": "",
                "precedent_ids": ["C-1407bb2f", "C-missing999"],
                "events": [
                    {
                        "ts": "2026-12-09T01:58:08.679634+00:00",
                        "actor": "Minh",
                        "role": "Annotator",
                        "action": "OPEN",
                        "note": "Ca tương tự cần kiểm tra theo tiền lệ.",
                    },
                    {
                        "ts": "2026-12-09T01:59:33.690367+00:00",
                        "actor": "Lan",
                        "role": "QC",
                        "action": "MESSAGE",
                        "note": "Đã kiểm tra frame, cần Lead/Modeling xác nhận theo guideline mục 2.4.",
                    },
                ],
                "messages": [
                    {
                        "ts": "2026-12-09T01:59:33.690367+00:00",
                        "actor": "Lan",
                        "role": "QC",
                        "text": "Đã kiểm tra frame, cần Lead/Modeling xác nhận theo guideline mục 2.4.",
                    },
                    {
                        "ts": "2026-12-09T02:00:00+00:00",
                        "actor": "Hung",
                        "role": "Lead",
                        "action": "MESSAGE",
                        "text": "Tin nhắn bổ sung chỉ có trong messages.",
                    },
                ],
            },
        ]
    }
    reviews_payload = {
        "reviewed": [
            {
                "frame_id": "G01_B001.jpg",
                "annotation_id": "G01_B001.jpg::shape_2",
                "error_type": "SMALL_OBJECT",
                "reason": "Đã kiểm tra mắt, hợp lệ",
            }
        ]
    }
    rulings_path = tmp_path / "rulings.json"
    reviews_path = tmp_path / "reviewed_warnings.json"
    rulings_path.write_text(json.dumps(rulings_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    reviews_path.write_text(json.dumps(reviews_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return rulings_path, reviews_path


def test_dry_run_reports_inventory_without_writing_db(
    tmp_path: Path,
    db_pool: ConnectionPool,
) -> None:
    """--dry-run returns inventory counts and missing-source/ambiguous info without DB writes."""
    rulings_path, reviews_path = _write_sample_files(tmp_path)
    project_slug = _unique_project("proj-dryrun")

    inventory = inspect_legacy_files(rulings_path=rulings_path, reviews_path=reviews_path)
    assert inventory.cases == 2
    assert inventory.events == 5
    assert inventory.messages == 3
    assert inventory.reviews == 1
    assert inventory.precedent_links == 2
    assert any("C-missing999" in item for item in inventory.missing_sources)

    result = import_legacy_state(
        rulings_path=rulings_path,
        reviews_path=reviews_path,
        project_slug=project_slug,
        dataset_key="legacy-import",
        database_url=_get_test_db_url(),
        dry_run=True,
    )
    assert result.dry_run is True
    assert result.inventory.cases == 2

    with db_pool.connection() as conn:
        row = conn.execute("SELECT id FROM projects WHERE slug = %s", (project_slug,)).fetchone()
        assert row is None


def test_full_import_preserves_utf8_timestamps_precedents_and_is_idempotent(
    tmp_path: Path,
    db_pool: ConnectionPool,
) -> None:
    """Full import preserves legacy case_code, UTF-8, timestamps, checksums, and deduplicates on re-run."""
    rulings_path, reviews_path = _write_sample_files(tmp_path)
    project_slug = _unique_project("proj-import")
    dataset_key = "legacy-import"
    db_url = _get_test_db_url()

    first = import_legacy_state(
        rulings_path=rulings_path,
        reviews_path=reviews_path,
        project_slug=project_slug,
        dataset_key=dataset_key,
        database_url=db_url,
        dry_run=False,
    )
    assert first.dry_run is False
    assert first.cases_upserted == 2
    assert first.reviews_upserted == 1
    assert first.precedent_links_inserted == 1

    # Re-run the exact same import: must be 100% idempotent
    second = import_legacy_state(
        rulings_path=rulings_path,
        reviews_path=reviews_path,
        project_slug=project_slug,
        dataset_key=dataset_key,
        database_url=db_url,
        dry_run=False,
    )
    assert second.events_inserted == 0
    assert second.precedent_links_inserted == 0

    store = PostgresRulingStore(db_pool, project_slug=project_slug, dataset_key=dataset_key)
    cases = {c.case_id: c for c in store.list_cases()}
    assert set(cases.keys()) == {"C-1407bb2f", "C-12ca692d"}

    c1 = cases["C-1407bb2f"]
    assert c1.status == "ANSWERED"
    assert c1.decision == "VALID"
    assert c1.question == "Xe tải bị cột điện che tách làm 2 polygon có hợp lệ không?"
    assert c1.answer == "Hợp lệ, giữ nguyên nhãn và bật occluded=true."
    assert [ev.action for ev in c1.events] == ["OPEN", "MESSAGE", "RULING"]
    assert c1.events[0].ts.startswith("2026-12-09T01:57:36.007592")
    assert len(c1.messages) == 1

    c2 = cases["C-12ca692d"]
    assert c2.precedent_ids == ["C-1407bb2f"]
    # 2 events in events[] + 1 unique extra message from messages[] = 3 events, 2 MESSAGEs
    assert [ev.action for ev in c2.events] == ["OPEN", "MESSAGE", "MESSAGE"]
    assert len(c2.messages) == 2

    with db_pool.connection() as conn:
        rows = conn.execute(
            "SELECT c.case_code, c.source_checksum, c.source_key "
            "FROM cases c JOIN projects p ON p.id = c.project_id "
            "WHERE p.slug = %s ORDER BY c.case_code",
            (project_slug,),
        ).fetchall()
        assert len(rows) == 2
        for case_code, checksum, source_key in rows:
            assert checksum and len(checksum) == 64
            assert source_key and case_code in source_key

    reviews = load_warning_reviews(db_pool, project_slug=project_slug, dataset_key=dataset_key)
    assert reviews == {
        "G01_B001.jpg|G01_B001.jpg::shape_2|SMALL_OBJECT": {
            "reason": "Đã kiểm tra mắt, hợp lệ"
        }
    }


def test_corrupt_json_stops_cleanly_without_partial_writes(
    tmp_path: Path,
    db_pool: ConnectionPool,
) -> None:
    """Invalid JSON stops import cleanly with non-zero exit / ValueError and no DB writes."""
    rulings_path, reviews_path = _write_sample_files(tmp_path)
    corrupt_text = "{not valid json"
    reviews_path.write_text(corrupt_text, encoding="utf-8")
    project_slug = _unique_project("proj-corrupt")

    with pytest.raises(ValueError, match="Invalid JSON"):
        import_legacy_state(
            rulings_path=rulings_path,
            reviews_path=reviews_path,
            project_slug=project_slug,
            dataset_key="legacy-import",
            database_url=_get_test_db_url(),
            dry_run=False,
        )

    assert reviews_path.read_text(encoding="utf-8") == corrupt_text

    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT_DIR / "scripts" / "import_legacy_state.py"),
            "--rulings",
            str(rulings_path),
            "--reviews",
            str(reviews_path),
            "--project",
            project_slug,
            "--database-url",
            _get_test_db_url(),
        ],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0

    with db_pool.connection() as conn:
        row = conn.execute("SELECT id FROM projects WHERE slug = %s", (project_slug,)).fetchone()
        assert row is None
