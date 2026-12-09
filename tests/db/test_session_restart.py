"""Integration tests for PostgreSQL QC session, blob, and warning review persistence."""

from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import psycopg
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server
from app.db import pool as db_pool
from qc_engine.integrations.cvat_client import CVATJobMeta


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


@pytest.fixture()
def pg_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_url = _get_test_db_url()
    db_pool.close_pool()
    orca_server._clear_session_cache()
    _ensure_clean_migrated_db(db_url)
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.delenv("ORCA_UPLOAD_ONLY", raising=False)
    monkeypatch.delenv("ORCA_ALLOW_CVAT", raising=False)
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")
    yield TestClient(orca_server.app)
    orca_server._clear_session_cache()
    db_pool.close_pool()


def _simulate_worker_restart() -> TestClient:
    orca_server._clear_session_cache()
    db_pool.close_pool()
    return TestClient(orca_server.app)


def _decode_png_shape(png_bytes: bytes) -> tuple[int, int, int]:
    arr = np.frombuffer(png_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    assert img is not None
    return img.shape


def _build_warning_only_cvat_xml() -> bytes:
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        "<annotations>\n"
        "  <version>1.1</version>\n"
        '  <image id="0" name="warn_frame.jpg" width="1280" height="720">\n'
        '    <box label="car" source="manual" occluded="0" '
        'xtl="100.0" ytl="100.0" xbr="106.0" ybr="120.0" z_order="0">\n'
        '      <attribute name="occluded">false</attribute>\n'
        '      <attribute name="truncated">false</attribute>\n'
        "    </box>\n"
        "  </image>\n"
        "</annotations>\n"
    ).encode("utf-8")


def _make_solid_jpg_bytes(width: int = 1280, height: int = 720) -> bytes:
    img = np.full((height, width, 3), 128, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def test_demo_a_sample_survives_worker_restart(pg_client: TestClient) -> None:
    run_resp = pg_client.post(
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
    sid = run_data["session_id"]

    overlay_before = pg_client.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_before.status_code == 200
    csv_before = pg_client.get(f"/api/export/{sid}/errors.csv")
    assert csv_before.status_code == 200
    json_before = pg_client.get(f"/api/export/{sid}/errors.json")
    assert json_before.status_code == 200

    worker_b = _simulate_worker_restart()

    sess_after = worker_b.get(f"/api/session/{sid}")
    assert sess_after.status_code == 200
    after_data = sess_after.json()
    assert after_data["gate_decision"] == run_data["gate_decision"]
    assert [
        (e["frame_id"], e["annotation_id"], e["error_type"], e["severity"])
        for e in after_data["errors"]
    ] == [
        (e["frame_id"], e["annotation_id"], e["error_type"], e["severity"])
        for e in run_data["errors"]
    ]

    overlay_after = worker_b.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_after.status_code == 200
    assert _decode_png_shape(overlay_after.content) == _decode_png_shape(overlay_before.content)
    assert overlay_after.content == overlay_before.content

    csv_after = worker_b.get(f"/api/export/{sid}/errors.csv")
    assert csv_after.status_code == 200
    rows_before = list(csv.DictReader(io.StringIO(csv_before.text)))
    rows_after = list(csv.DictReader(io.StringIO(csv_after.text)))
    assert rows_after == rows_before

    json_after = worker_b.get(f"/api/export/{sid}/errors.json")
    assert json_after.status_code == 200
    j_before = json_before.json()
    j_after = json_after.json()
    j_before.pop("generated_at_utc", None)
    j_after.pop("generated_at_utc", None)
    assert j_after == j_before


def test_zip_upload_and_guideline_survive_worker_restart(pg_client: TestClient) -> None:
    sample_path = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.md"
    preview_resp = pg_client.post(
        "/api/guideline/preview",
        files={"file": (sample_path.name, sample_path.read_bytes(), "text/markdown")},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()

    xml_bytes = _build_warning_only_cvat_xml()
    jpg_bytes = _make_solid_jpg_bytes()
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("annotations.xml", xml_bytes)
        zf.writestr("images/warn_frame.jpg", jpg_bytes)

    run_resp = pg_client.post(
        "/api/run",
        data={
            "profile": preview["profile"],
            "dataset_format": preview["dataset_format"],
            "use_demo": "false",
            "guideline_config": json.dumps(preview["config"]),
            "guideline_id": preview["guideline"]["id"],
            "guideline_version": preview["guideline"]["version"],
        },
        files={"file": ("dataset.zip", zip_buf.getvalue(), "application/zip")},
    )
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    sid = run_data["session_id"]
    expected_guideline = {
        "id": preview["guideline"]["id"],
        "version": preview["guideline"]["version"],
    }
    assert run_data["guideline"] == expected_guideline

    overlay_before = pg_client.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_before.status_code == 200

    worker_b = _simulate_worker_restart()
    sess_after = worker_b.get(f"/api/session/{sid}")
    assert sess_after.status_code == 200
    after_data = sess_after.json()
    assert after_data["guideline"] == expected_guideline
    assert after_data["gate_decision"] == run_data["gate_decision"]
    assert after_data["errors"] == run_data["errors"]

    overlay_after = worker_b.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_after.status_code == 200
    assert overlay_after.content == overlay_before.content


def test_cvat_pull_survives_restart_without_storing_token(
    pg_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_token = "cvat-secret-token-should-never-be-in-db"
    demo_xml = (orca_server.DEMO_DIR / "annotations.xml").read_bytes()
    first_img = (orca_server.DEMO_DIR / "images" / "G01_B001.jpg").read_bytes()

    class FakeCVATClient:
        def __init__(self, base_url: str, token: str | None = None, **kwargs: Any) -> None:
            self.base_url = base_url.rstrip("/")
            self.token = token

        def __enter__(self) -> FakeCVATClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def fetch_job_meta(self, job_id: int) -> CVATJobMeta:
            return CVATJobMeta(
                job_id=job_id,
                task_id=42,
                stage="annotation",
                state="in progress",
                start_frame=0,
                stop_frame=0,
                frame_index_by_name={"G01_B001.jpg": 0},
            )

        def export_job_cvat_xml(self, job_id: int) -> bytes:
            return demo_xml

        def fetch_frame_image(self, job_id: int, frame_number: int) -> bytes:
            return first_img

    monkeypatch.setattr(orca_server, "CVATLocalClient", FakeCVATClient)
    resp = pg_client.post(
        "/api/cvat/pull",
        json={"base_url": "http://localhost:8080", "job_id": 7, "fetch_images": True},
        headers={"X-CVAT-Token": secret_token},
    )
    assert resp.status_code == 200
    sid = resp.json()["session_id"]

    overlay_before = pg_client.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_before.status_code == 200

    db_url = _get_test_db_url()
    with psycopg.connect(db_url) as conn:
        row = conn.execute(
            "SELECT cvat_context::text FROM qc_runs WHERE session_id = %s",
            (sid,),
        ).fetchone()
    assert row is not None
    assert secret_token not in (row[0] or "")

    worker_b = _simulate_worker_restart()
    sess_after = worker_b.get(f"/api/session/{sid}")
    assert sess_after.status_code == 200
    assert sess_after.json()["source_name"] == "cvat://job/7"

    overlay_after = worker_b.get(f"/api/overlay/{sid}", params={"error_index": 0})
    assert overlay_after.status_code == 200
    assert overlay_after.content == overlay_before.content


def test_warning_review_persists_across_restart_and_rerun(pg_client: TestClient) -> None:
    xml_bytes = _build_warning_only_cvat_xml()
    jpg_bytes = _make_solid_jpg_bytes()

    def _run_once(client: TestClient) -> dict[str, Any]:
        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("annotations.xml", xml_bytes)
            zf.writestr("images/warn_frame.jpg", jpg_bytes)
        resp = client.post(
            "/api/run",
            data={
                "profile": "cvat_bbox_polygon_polyline",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
                "warn_ratio_hold_pct": "10",
            },
            files={"file": ("warn.zip", zip_buf.getvalue(), "application/zip")},
        )
        assert resp.status_code == 200
        return resp.json()

    run1 = _run_once(pg_client)
    sid1 = run1["session_id"]
    assert run1["gate_decision"] == "HOLD"
    err = run1["errors"][0]

    rev_resp = pg_client.post(
        "/api/reviewed",
        json={
            "session_id": sid1,
            "frame_id": err["frame_id"],
            "annotation_id": err["annotation_id"],
            "error_type": err["error_type"],
            "acknowledged": True,
            "reason": "Verified small distant car",
        },
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["gate_decision"] == "RELEASE"

    worker_b = _simulate_worker_restart()
    sess_after = worker_b.get(f"/api/session/{sid1}")
    assert sess_after.status_code == 200
    assert sess_after.json()["gate_decision"] == "RELEASE"
    wkey = f"{err['frame_id']}|{err['annotation_id']}|{err['error_type']}"
    assert wkey in sess_after.json()["reviewed_warnings"]

    run2 = _run_once(worker_b)
    assert run2["gate_decision"] == "RELEASE"
    assert wkey in run2["reviewed_warnings"]


def test_evicted_session_restored_from_postgresql(
    pg_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(orca_server, "MAX_SESSIONS", 3)
    xml_bytes = _build_warning_only_cvat_xml()

    session_ids: list[str] = []
    for idx in range(5):
        resp = pg_client.post(
            "/api/run",
            data={
                "profile": "cvat_bbox_polygon_polyline",
                "dataset_format": "cvat_xml",
                "use_demo": "false",
            },
            files={"file": (f"ann_{idx}.xml", xml_bytes, "application/xml")},
        )
        assert resp.status_code == 200
        session_ids.append(resp.json()["session_id"])

    first_sid = session_ids[0]
    with orca_server._SESSION_LOCK:
        assert first_sid not in orca_server._SESSION_CACHE
        assert len(orca_server._SESSION_CACHE) == 3

    restored = pg_client.get(f"/api/session/{first_sid}")
    assert restored.status_code == 200
    assert restored.json()["session_id"] == first_sid
