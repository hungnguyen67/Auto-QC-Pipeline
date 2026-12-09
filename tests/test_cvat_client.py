from __future__ import annotations

import io
import zipfile

import httpx
import pytest

from qc_engine.integrations.cvat_client import (
    CVATAuthError,
    CVATClientError,
    CVATExportTimeoutError,
    CVATForbiddenHostError,
    CVATLocalClient,
    build_cvat_frame_url,
    validate_cvat_base_url,
)


def _make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_validate_cvat_base_url_blocks_non_local_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CVAT_ALLOWED_HOSTS", raising=False)

    assert validate_cvat_base_url("http://localhost:8080/") == "http://localhost:8080"
    assert validate_cvat_base_url("http://127.0.0.1:8080") == "http://127.0.0.1:8080"
    assert validate_cvat_base_url("https://host.docker.internal:8443/") == "https://host.docker.internal:8443"

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://app.cvat.ai")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("http://169.254.169.254")


def test_validate_cvat_base_url_public_https_mode_and_path_trim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CVAT_ALLOWED_HOSTS", raising=False)
    monkeypatch.setenv("CVAT_ALLOW_PUBLIC_HTTPS", "1")

    assert validate_cvat_base_url("https://cvat.edufun.ai/tasks") == "https://cvat.edufun.ai"
    assert (
        validate_cvat_base_url("https://app.cvat.ai/tasks/12/jobs/34")
        == "https://app.cvat.ai"
    )

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("http://cvat.edufun.ai")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://169.254.169.254")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://10.0.0.5")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://192.168.1.10")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("ftp://localhost:8080")


def test_validate_cvat_base_url_supports_allowlist_and_safe_wildcards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CVAT_ALLOWED_HOSTS", "app.cvat.ai,*.trycloudflare.com,*.com,*")

    assert validate_cvat_base_url("https://app.cvat.ai/") == "https://app.cvat.ai"
    assert (
        validate_cvat_base_url("https://demo-tunnel.trycloudflare.com")
        == "https://demo-tunnel.trycloudflare.com"
    )

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://trycloudflare.com")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://evil.com")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("http://169.254.169.254")


def test_validate_cvat_base_url_public_https_mode_and_path_trim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CVAT_ALLOWED_HOSTS", raising=False)
    monkeypatch.setenv("CVAT_ALLOW_PUBLIC_HTTPS", "1")

    assert validate_cvat_base_url("https://cvat.edufun.ai/tasks") == "https://cvat.edufun.ai"
    assert (
        validate_cvat_base_url("https://app.cvat.ai/tasks/12/jobs/34")
        == "https://app.cvat.ai"
    )

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("http://cvat.edufun.ai")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://169.254.169.254")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://10.0.0.5")

    with pytest.raises(CVATForbiddenHostError):
        validate_cvat_base_url("https://192.168.1.10")


def test_client_disallows_redirects_and_sends_token_header() -> None:
    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        return httpx.Response(
            302,
            headers={"Location": "http://169.254.169.254/latest/meta-data"},
        )

    transport = httpx.MockTransport(handler)
    client = CVATLocalClient(
        base_url="http://localhost:8080/",
        token="secret123",
        transport=transport,
    )

    with pytest.raises(CVATClientError):
        client.check_connection()

    assert len(seen_requests) == 1
    req = seen_requests[0]
    assert req.method == "GET"
    assert req.headers.get("Authorization") == "Token secret123"
    assert req.url.path == "/api/server/about"


def test_personal_access_token_uses_bearer_header() -> None:
    seen_auth: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_auth.append(request.headers.get("Authorization", ""))
        return httpx.Response(200, json={"name": "CVAT", "version": "2.82.0"})

    client = CVATLocalClient(
        base_url="http://localhost:8080",
        token="prefix123.secret456",
        transport=httpx.MockTransport(handler),
    )
    info = client.check_connection()
    assert info["version"] == "2.82.0"
    assert seen_auth == ["Bearer prefix123.secret456"]


def test_export_job_cvat_xml_polls_202_and_unpacks_zip() -> None:
    xml_payload = b'<?xml version="1.0" encoding="utf-8"?><annotations><version>1.1</version></annotations>'
    zip_payload = _make_zip_bytes({"annotations.xml": xml_payload})
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        assert request.method == "GET"
        assert request.url.path == "/api/jobs/12/dataset"
        assert request.url.params.get("format") == "CVAT for images 1.1"
        assert request.url.params.get("action") == "download"
        call_count += 1
        if call_count <= 2:
            return httpx.Response(202)
        return httpx.Response(200, content=zip_payload, headers={"Content-Type": "application/zip"})

    transport = httpx.MockTransport(handler)
    client = CVATLocalClient(base_url="http://localhost:8080", transport=transport)

    result = client.export_job_cvat_xml(job_id=12, max_polls=5, poll_interval_s=0.0)
    assert call_count == 3
    assert result == xml_payload


def test_export_job_cvat_xml_raises_timeout_and_zip_bomb_guard() -> None:
    def always_202(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(202)

    timeout_client = CVATLocalClient(
        base_url="http://localhost:8080",
        transport=httpx.MockTransport(always_202),
    )
    with pytest.raises(CVATExportTimeoutError):
        timeout_client.export_job_cvat_xml(job_id=5, max_polls=2, poll_interval_s=0.0)

    oversized_xml = b"<annotations>" + (b"x" * 2048) + b"</annotations>"
    zip_payload = _make_zip_bytes({"annotations.xml": oversized_xml})

    def zip_bomb_handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(200, content=zip_payload)

    bomb_client = CVATLocalClient(
        base_url="http://localhost:8080",
        transport=httpx.MockTransport(zip_bomb_handler),
    )
    with pytest.raises(CVATClientError):
        bomb_client.export_job_cvat_xml(
            job_id=5,
            max_polls=2,
            poll_interval_s=0.0,
            max_xml_bytes=512,
        )


def test_fetch_job_meta_computes_global_frame_numbers_with_start_frame() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        if request.url.path == "/api/jobs/12":
            return httpx.Response(
                200,
                json={
                    "id": 12,
                    "task_id": 7,
                    "stage": "annotation",
                    "state": "in progress",
                    "start_frame": 100,
                    "stop_frame": 101,
                },
            )
        if request.url.path == "/api/jobs/12/data/meta":
            return httpx.Response(
                200,
                json={
                    "start_frame": 100,
                    "stop_frame": 101,
                    "frames": [
                        {"name": "A01.jpg"},
                        {"name": "A02.jpg"},
                    ],
                },
            )
        return httpx.Response(404)

    client = CVATLocalClient(
        base_url="http://localhost:8080",
        transport=httpx.MockTransport(handler),
    )
    meta = client.fetch_job_meta(job_id=12)

    assert meta.job_id == 12
    assert meta.task_id == 7
    assert meta.stage == "annotation"
    assert meta.state == "in progress"
    assert meta.start_frame == 100
    assert meta.stop_frame == 101
    assert meta.frame_index_by_name == {"A01.jpg": 100, "A02.jpg": 101}
    assert build_cvat_frame_url("http://localhost:8080/", 7, 12, 101) == (
        "http://localhost:8080/tasks/7/jobs/12?frame=101"
    )


def test_auth_401_raises_cvat_auth_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(401, json={"detail": "Invalid token."})

    client = CVATLocalClient(
        base_url="http://localhost:8080",
        token="bad-token",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(CVATAuthError):
        client.check_connection()


def test_export_job_cvat_xml_falls_back_to_v2_export_on_410() -> None:
    xml_payload = b'<?xml version="1.0" encoding="utf-8"?><annotations><version>1.1</version></annotations>'
    zip_payload = _make_zip_bytes({"annotations.xml": xml_payload})
    polls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal polls
        if request.method == "GET" and request.url.path == "/api/jobs/78/dataset":
            return httpx.Response(410, text="This endpoint is no longer supported.")
        if request.method == "POST" and request.url.path == "/api/jobs/78/dataset/export":
            return httpx.Response(202, json={"rq_id": "export:job-78"})
        if request.method == "GET" and request.url.path == "/api/requests/export:job-78":
            polls += 1
            if polls == 1:
                return httpx.Response(200, json={"status": "started"})
            return httpx.Response(
                200,
                json={"status": "finished", "result_url": "http://localhost:8080/api/jobs/78/dataset/export?rq_id=export:job-78"},
            )
        if request.method == "GET" and request.url.path == "/api/jobs/78/dataset/export":
            return httpx.Response(200, content=zip_payload)
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    client = CVATLocalClient(base_url="http://localhost:8080", transport=httpx.MockTransport(handler))
    result = client.export_job_cvat_xml(78, max_polls=5, poll_interval_s=0)
    assert result == xml_payload
