from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import orca_server
from qc_engine.integrations.cvat_client import CVATAuthError, CVATJobMeta


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(orca_server, "REVIEWED_PATH", tmp_path / "reviewed_warnings.json")
    monkeypatch.delenv("ORCA_UPLOAD_ONLY", raising=False)
    monkeypatch.delenv("ORCA_ALLOW_CVAT", raising=False)
    monkeypatch.delenv("CVAT_LOCAL_TOKEN", raising=False)
    monkeypatch.delenv("CVAT_ALLOWED_HOSTS", raising=False)
    monkeypatch.delenv("CVAT_ALLOW_PUBLIC_HTTPS", raising=False)
    orca_server._clear_session_cache()
    return TestClient(orca_server.app)


def test_cvat_endpoints_blocked_in_upload_only_mode(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ORCA_UPLOAD_ONLY", "1")

    test_resp = client.post("/api/cvat/test", json={"base_url": "http://localhost:8080"})
    assert test_resp.status_code == 403

    pull_resp = client.post(
        "/api/cvat/pull",
        json={"base_url": "http://localhost:8080", "job_id": 1},
    )
    assert pull_resp.status_code == 403


def test_cvat_test_rejects_external_url_with_403(client: TestClient) -> None:
    resp = client.post("/api/cvat/test", json={"base_url": "https://cvat.org"})
    assert resp.status_code == 403


def test_cvat_test_maps_unreachable_and_401_cleanly(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_token = "super-secret-cvat-token-xyz"

    class UnreachableClient:
        def __init__(self, base_url: str, token: str | None = None, **kwargs: Any) -> None:
            self.base_url = base_url
            self.token = token

        def __enter__(self) -> UnreachableClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def check_connection(self) -> dict[str, str]:
            raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(orca_server, "CVATLocalClient", UnreachableClient)
    resp_502 = client.post(
        "/api/cvat/test",
        json={"base_url": "http://localhost:8080"},
        headers={"X-CVAT-Token": secret_token},
    )
    assert resp_502.status_code == 502
    assert secret_token not in resp_502.text

    class UnauthorizedClient(UnreachableClient):
        def check_connection(self) -> dict[str, str]:
            raise CVATAuthError("CVAT authentication failed with HTTP 401")

    monkeypatch.setattr(orca_server, "CVATLocalClient", UnauthorizedClient)
    resp_401 = client.post(
        "/api/cvat/test",
        json={"base_url": "http://localhost:8080"},
        headers={"X-CVAT-Token": secret_token},
    )
    assert resp_401.status_code == 401
    assert secret_token not in resp_401.text


def test_cvat_pull_runs_qc_and_returns_frame_deep_links(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demo_xml = (orca_server.DEMO_DIR / "annotations.xml").read_bytes()
    frame_names = ["G01_B001.jpg", "G01_B004.jpg", "G01_B007.jpg", "G01_B009.jpg"]
    frame_index_by_name = {name: 10 + idx for idx, name in enumerate(frame_names)}
    frame_bytes_by_idx = {
        10 + idx: (orca_server.DEMO_DIR / "images" / name).read_bytes()
        for idx, name in enumerate(frame_names)
    }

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
                start_frame=10,
                stop_frame=13,
                frame_index_by_name=frame_index_by_name,
            )

        def export_job_cvat_xml(self, job_id: int) -> bytes:
            return demo_xml

        def fetch_frame_image(self, job_id: int, frame_number: int) -> bytes:
            return frame_bytes_by_idx[frame_number]

    monkeypatch.setattr(orca_server, "CVATLocalClient", FakeCVATClient)

    resp = client.post(
        "/api/cvat/pull",
        json={
            "base_url": "http://localhost:8080/",
            "job_id": 7,
            "profile": "cvat_bbox_polygon_polyline",
            "fetch_images": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["session_id"]
    assert data["gate_decision"] in {"RELEASE", "HOLD", "REWORK"}
    assert data["cvat_context"]["base_url"] == "http://localhost:8080"
    assert data["cvat_context"]["task_id"] == 42
    assert data["cvat_context"]["job_id"] == 7
    assert (
        data["cvat_context"]["frame_urls"]["G01_B001.jpg"]
        == "http://localhost:8080/tasks/42/jobs/7?frame=10"
    )

    overlay_resp = client.get(f"/api/overlay/{data['session_id']}", params={"error_index": 0})
    assert overlay_resp.status_code == 200
    assert overlay_resp.headers["content-type"] == "image/png"
    assert overlay_resp.content.startswith(b"\x89PNG\r\n\x1a\n")


def test_session_eviction_cleans_temp_cvat_frame_dir(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    demo_xml = (orca_server.DEMO_DIR / "annotations.xml").read_bytes()
    first_img = (orca_server.DEMO_DIR / "images" / "G01_B001.jpg").read_bytes()

    class FakeCVATClient:
        def __init__(self, base_url: str, token: str | None = None, **kwargs: Any) -> None:
            self.base_url = base_url.rstrip("/")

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
    monkeypatch.setattr(orca_server, "MAX_SESSIONS", 1)

    resp1 = client.post(
        "/api/cvat/pull",
        json={"base_url": "http://localhost:8080", "job_id": 1, "fetch_images": True},
    )
    assert resp1.status_code == 200
    sid1 = resp1.json()["session_id"]

    with orca_server._SESSION_LOCK:
        assets_dir_1 = orca_server._SESSION_CACHE[sid1].assets_dir
    assert assets_dir_1 is not None
    assert assets_dir_1.is_dir()

    resp2 = client.post(
        "/api/cvat/pull",
        json={"base_url": "http://localhost:8080", "job_id": 2, "fetch_images": True},
    )
    assert resp2.status_code == 200

    assert not assets_dir_1.exists()


def test_cvat_allowed_in_upload_only_mode_when_explicitly_enabled(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ORCA_UPLOAD_ONLY", "1")
    monkeypatch.setenv("ORCA_ALLOW_CVAT", "1")
    monkeypatch.setenv("CVAT_ALLOWED_HOSTS", "app.cvat.ai")

    class FakeRemoteCVATClient:
        def __init__(self, base_url: str, token: str | None = None, **kwargs: Any) -> None:
            from qc_engine.integrations.cvat_client import validate_cvat_base_url

            self.base_url = validate_cvat_base_url(base_url)

        def __enter__(self) -> FakeRemoteCVATClient:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def check_connection(self) -> dict[str, str]:
            return {"version": "2.82.0"}

    monkeypatch.setattr(orca_server, "CVATLocalClient", FakeRemoteCVATClient)

    ok_resp = client.post("/api/cvat/test", json={"base_url": "https://app.cvat.ai"})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["ok"] is True

    blocked_host = client.post("/api/cvat/test", json={"base_url": "http://localhost:8080"})
    assert blocked_host.status_code == 403
