from __future__ import annotations

from dataclasses import dataclass
import io
import ipaddress
import os
import re
import socket
import time
from typing import Any, Optional
from urllib.parse import urlsplit
import zipfile

import httpx

DEFAULT_ALLOWED_HOSTS: frozenset[str] = frozenset(
    {"127.0.0.1", "localhost", "host.docker.internal"}
)
DEFAULT_ALLOWED_HTTPS_HOSTS: frozenset[str] = frozenset(
    {"cvat.edufun.ai"}
)
_ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})
_CVAT_EXPORT_FORMAT = "CVAT for images 1.1"


class CVATClientError(Exception):
    """Base error for local read-only CVAT client operations."""


class CVATForbiddenHostError(CVATClientError):
    """Raised when a CVAT URL targets a disallowed scheme or non-local host."""


class CVATAuthError(CVATClientError):
    """Raised when CVAT rejects authentication (HTTP 401 or 403)."""


class CVATExportTimeoutError(CVATClientError):
    """Raised when CVAT dataset export polling exceeds max_polls."""


@dataclass(frozen=True)
class CVATJobMeta:
    """Metadata and frame-to-global-index mapping for a CVAT job."""

    job_id: int
    task_id: int
    stage: str
    state: str
    start_frame: int
    stop_frame: int
    frame_index_by_name: dict[str, int]


def _resolve_allowed_hosts(allowed_hosts: Optional[set[str]]) -> set[str]:
    if allowed_hosts is not None:
        return {h.strip().lower() for h in allowed_hosts if h.strip()}
    env_hosts = os.environ.get("CVAT_ALLOWED_HOSTS", "")
    parsed = {h.strip().lower() for h in env_hosts.split(",") if h.strip()}
    return parsed if parsed else set(DEFAULT_ALLOWED_HOSTS)


_CVAT_UI_PATH_RE = re.compile(r"/(?:tasks|projects|jobs)(?:/.*)?$")


def _is_public_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _is_safe_public_https_host(hostname: str) -> bool:
    """Allow public HTTPS domains while blocking loopback, private, link-local, and internal hosts."""
    if not hostname or hostname in {"localhost"} or hostname.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        ipaddress.ip_address(hostname)
        return _is_public_ip(hostname)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(hostname, None)
    except OSError:
        return "." in hostname
    return bool(infos) and all(_is_public_ip(info[4][0]) for info in infos)


def _host_matches_allowlist(hostname: str, allowed: set[str]) -> bool:
    """Return True if hostname matches an exact entry or safe '*.domain' pattern."""
    if not hostname:
        return False
    for entry in allowed:
        if entry.startswith("*."):
            suffix = entry[2:]
            if suffix and "." in suffix and hostname.endswith(f".{suffix}") and len(hostname) > len(suffix) + 1:
                return True
        elif hostname == entry:
            return True
    return False


def validate_cvat_base_url(
    base_url: str,
    allowed_hosts: Optional[set[str]] = None,
) -> str:
    """Validate and normalize a CVAT base URL against an SSRF allowlist."""
    raw = (base_url or "").strip()
    if not raw:
        raise CVATForbiddenHostError("CVAT base URL must not be empty.")

    parsed = urlsplit(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise CVATForbiddenHostError(
            f"Disallowed URL scheme '{parsed.scheme}'; only http/https are permitted."
        )

    if parsed.username or parsed.password:
        raise CVATForbiddenHostError("CVAT base URL must not contain user credentials.")

    if parsed.query or parsed.fragment:
        raise CVATForbiddenHostError("CVAT base URL must not contain query or fragment.")

    hostname = (parsed.hostname or "").lower()
    allowed = _resolve_allowed_hosts(allowed_hosts)
    allow_public_https = (
        allowed_hosts is None
        and os.environ.get("CVAT_ALLOW_PUBLIC_HTTPS", "").strip() == "1"
    )
    if not _host_matches_allowlist(hostname, allowed):
        default_https_ok = (
            allowed_hosts is None
            and scheme == "https"
            and _host_matches_allowlist(hostname, set(DEFAULT_ALLOWED_HTTPS_HOSTS))
        )
        if not (default_https_ok or (allow_public_https and scheme == "https" and _is_safe_public_https_host(hostname))):
            raise CVATForbiddenHostError(
                f"Host '{hostname or '<empty>'}' is not in CVAT_ALLOWED_HOSTS."
            )

    normalized_path = _CVAT_UI_PATH_RE.sub("", parsed.path).rstrip("/")
    return f"{scheme}://{parsed.netloc}{normalized_path}"


def build_cvat_frame_url(
    base_url: str,
    task_id: int,
    job_id: int,
    frame_number: int,
) -> str:
    """Build a direct CVAT web UI deep-link to a specific job frame."""
    normalized = validate_cvat_base_url(base_url)
    return f"{normalized}/tasks/{task_id}/jobs/{job_id}?frame={frame_number}"


def _extract_annotations_xml(raw_bytes: bytes, max_xml_bytes: int) -> bytes:
    """Return XML bytes directly or unpack annotations.xml safely from a ZIP payload."""
    if not zipfile.is_zipfile(io.BytesIO(raw_bytes)):
        if len(raw_bytes) > max_xml_bytes:
            raise CVATClientError(
                f"CVAT XML payload exceeds limit ({len(raw_bytes)} > {max_xml_bytes} bytes)."
            )
        return raw_bytes

    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            infos = zf.infolist()
            target_info = next(
                (info for info in infos if info.filename == "annotations.xml"),
                None,
            )
            if target_info is None:
                target_info = next(
                    (info for info in infos if info.filename.endswith("/annotations.xml")),
                    None,
                )
            if target_info is None:
                raise CVATClientError("CVAT export archive does not contain annotations.xml.")

            if target_info.file_size > max_xml_bytes:
                raise CVATClientError(
                    f"annotations.xml uncompressed size ({target_info.file_size} bytes) "
                    f"exceeds limit ({max_xml_bytes} bytes)."
                )

            with zf.open(target_info, "r") as handle:
                data = handle.read(max_xml_bytes + 1)
    except zipfile.BadZipFile as exc:
        raise CVATClientError("CVAT export returned a corrupted ZIP archive.") from exc

    if len(data) > max_xml_bytes:
        raise CVATClientError(
            f"annotations.xml stream size exceeds limit ({max_xml_bytes} bytes)."
        )
    return data


class CVATLocalClient:
    """Strict read-only HTTP GET client for a local CVAT v2 server."""

    def __init__(
        self,
        base_url: str,
        token: Optional[str] = None,
        timeout_s: float = 15.0,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = validate_cvat_base_url(base_url)
        clean_token = (token or "").strip()
        headers: dict[str, str] = {}
        if clean_token:
            if clean_token.startswith(("Bearer ", "Token ")):
                headers["Authorization"] = clean_token
            elif "." in clean_token:
                headers["Authorization"] = f"Bearer {clean_token}"
            else:
                headers["Authorization"] = f"Token {clean_token}"

        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            follow_redirects=False,
            timeout=timeout_s,
            transport=transport,
        )

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> CVATLocalClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        allow_statuses: tuple[int, ...] = (),
    ) -> httpx.Response:
        resp = self._client.request(method, path, params=params)
        if 300 <= resp.status_code < 400:
            raise CVATClientError(
                f"Blocked HTTP {resp.status_code} redirect from CVAT on {method} {path}."
            )
        if resp.status_code in allow_statuses:
            return resp
        if resp.status_code in (401, 403):
            raise CVATAuthError(
                f"CVAT authentication failed with HTTP {resp.status_code} on {method} {path}."
            )
        if resp.status_code >= 400:
            raise CVATClientError(
                f"CVAT API error HTTP {resp.status_code} on {method} {path}."
            )
        return resp

    def _get(
        self,
        path: str,
        params: Optional[dict[str, Any]] = None,
        *,
        allow_statuses: tuple[int, ...] = (),
    ) -> httpx.Response:
        return self._request("GET", path, params=params, allow_statuses=allow_statuses)

    def check_connection(self) -> dict[str, str]:
        """Verify reachability and server version via GET /api/server/about."""
        resp = self._get("/api/server/about")
        if resp.status_code != 200:
            raise CVATClientError(f"Unexpected status {resp.status_code} from /api/server/about.")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise CVATClientError("Invalid JSON from /api/server/about.") from exc
        return {
            "name": str(payload.get("name", "CVAT")),
            "version": str(payload.get("version", "")),
        }

    def list_jobs(self, page_size: int = 50) -> list[dict[str, Any]]:
        """List accessible CVAT jobs (read-only) via GET /api/jobs."""
        resp = self._get("/api/jobs", params={"page_size": max(1, min(100, int(page_size)))})
        if resp.status_code != 200:
            raise CVATClientError(f"Unexpected status {resp.status_code} from /api/jobs.")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise CVATClientError("Invalid JSON from /api/jobs.") from exc

        results = payload.get("results") if isinstance(payload, dict) else payload
        if not isinstance(results, list):
            return []

        jobs: list[dict[str, Any]] = []
        for item in results:
            if not isinstance(item, dict) or item.get("id") is None:
                continue
            job_id = int(item["id"])
            task_id = int(item.get("task_id") or 0)
            start_frame = int(item.get("start_frame") or 0)
            stop_frame = int(item.get("stop_frame") or start_frame)
            assignee_obj = item.get("assignee")
            assignee = (
                str(assignee_obj.get("username") or assignee_obj.get("email") or "")
                if isinstance(assignee_obj, dict)
                else str(assignee_obj or "")
            )
            jobs.append(
                {
                    "job_id": job_id,
                    "task_id": task_id,
                    "task_name": str(item.get("task_name") or f"Task #{task_id}"),
                    "stage": str(item.get("stage") or "annotation"),
                    "state": str(item.get("state") or "new"),
                    "start_frame": start_frame,
                    "stop_frame": stop_frame,
                    "frame_count": max(0, stop_frame - start_frame + 1),
                    "assignee": assignee,
                    "cvat_url": (
                        f"{self.base_url}/tasks/{task_id}/jobs/{job_id}"
                        if task_id
                        else f"{self.base_url}/jobs/{job_id}"
                    ),
                }
            )
        return jobs

    def fetch_job_meta(self, job_id: int) -> CVATJobMeta:
        """Fetch job metadata and build a filename-to-global-frame-index map."""
        job_resp = self._get(f"/api/jobs/{job_id}")
        meta_resp = self._get(f"/api/jobs/{job_id}/data/meta")
        try:
            job_data = job_resp.json()
            meta_data = meta_resp.json()
        except ValueError as exc:
            raise CVATClientError("Invalid JSON from CVAT job metadata endpoints.") from exc

        start_frame = int(meta_data.get("start_frame", job_data.get("start_frame", 0)))
        stop_frame = int(meta_data.get("stop_frame", job_data.get("stop_frame", start_frame)))

        frame_index_by_name: dict[str, int] = {}
        frames = meta_data.get("frames") or []
        for local_idx, frame_info in enumerate(frames):
            if isinstance(frame_info, dict) and frame_info.get("name"):
                frame_index_by_name[str(frame_info["name"])] = start_frame + local_idx

        return CVATJobMeta(
            job_id=int(job_data.get("id", job_id)),
            task_id=int(job_data["task_id"]),
            stage=str(job_data.get("stage", "")),
            state=str(job_data.get("state", "")),
            start_frame=start_frame,
            stop_frame=stop_frame,
            frame_index_by_name=frame_index_by_name,
        )

    def _export_via_requests_api(
        self,
        job_id: int,
        *,
        max_polls: int,
        poll_interval_s: float,
        max_xml_bytes: int,
    ) -> bytes:
        """Export dataset via CVAT >= 2.80 POST /dataset/export + GET /requests/{rq_id}."""
        init_resp = self._request(
            "POST",
            f"/api/jobs/{job_id}/dataset/export",
            params={"format": _CVAT_EXPORT_FORMAT, "save_images": "false"},
        )
        if init_resp.status_code in (200, 201) and init_resp.content and not init_resp.headers.get("content-type", "").startswith("application/json"):
            return _extract_annotations_xml(init_resp.content, max_xml_bytes=max_xml_bytes)

        try:
            init_data = init_resp.json()
        except ValueError as exc:
            raise CVATClientError("Invalid JSON from CVAT dataset/export.") from exc

        rq_id = str(init_data.get("rq_id", "")).strip()
        if not rq_id:
            raise CVATClientError("Missing rq_id in CVAT dataset/export response.")

        for attempt in range(max_polls):
            status_resp = self._get(f"/api/requests/{rq_id}")
            try:
                req_data = status_resp.json()
            except ValueError as exc:
                raise CVATClientError("Invalid JSON from CVAT /api/requests.") from exc

            req_status = str(req_data.get("status", "")).lower()
            if req_status == "finished":
                result_url = str(req_data.get("result_url", "")).strip()
                if not result_url:
                    raise CVATClientError("Missing result_url in finished CVAT export request.")
                parsed_res = urlsplit(result_url)
                if parsed_res.scheme and parsed_res.netloc:
                    validate_cvat_base_url(f"{parsed_res.scheme}://{parsed_res.netloc}")
                    dl_target = parsed_res.path + (f"?{parsed_res.query}" if parsed_res.query else "")
                else:
                    dl_target = result_url
                dl_resp = self._get(dl_target)
                return _extract_annotations_xml(dl_resp.content, max_xml_bytes=max_xml_bytes)
            if req_status == "failed":
                msg = str(req_data.get("message", "Export failed on CVAT server."))
                raise CVATClientError(f"CVAT dataset export failed: {msg}")
            if attempt < max_polls - 1 and poll_interval_s > 0:
                time.sleep(poll_interval_s)

        raise CVATExportTimeoutError(
            f"CVAT dataset export for job {job_id} timed out after {max_polls} polls."
        )

    def export_job_cvat_xml(
        self,
        job_id: int,
        max_polls: int = 20,
        poll_interval_s: float = 0.5,
        max_xml_bytes: int = 50 * 1024 * 1024,
    ) -> bytes:
        """Export job annotations in CVAT for images 1.1 XML, supporting both legacy GET and >=2.80 async export."""
        if max_polls < 1:
            raise CVATExportTimeoutError("max_polls must be at least 1.")

        path = f"/api/jobs/{job_id}/dataset"
        params = {"format": _CVAT_EXPORT_FORMAT, "action": "download"}

        for attempt in range(max_polls):
            resp = self._get(path, params=params, allow_statuses=(410,))
            if resp.status_code == 410:
                return self._export_via_requests_api(
                    job_id,
                    max_polls=max_polls,
                    poll_interval_s=poll_interval_s,
                    max_xml_bytes=max_xml_bytes,
                )
            if resp.status_code in (200, 201):
                return _extract_annotations_xml(resp.content, max_xml_bytes=max_xml_bytes)
            if resp.status_code == 202:
                if attempt < max_polls - 1 and poll_interval_s > 0:
                    time.sleep(poll_interval_s)
                continue
            raise CVATClientError(
                f"Unexpected status {resp.status_code} during CVAT dataset export."
            )

        raise CVATExportTimeoutError(
            f"CVAT dataset export for job {job_id} timed out after {max_polls} polls."
        )

    def fetch_frame_image(self, job_id: int, frame_number: int) -> bytes:
        """Download a compressed frame image for the given global frame number."""
        resp = self._get(
            f"/api/jobs/{job_id}/data",
            params={"type": "frame", "quality": "compressed", "number": frame_number},
        )
        if resp.status_code != 200:
            raise CVATClientError(
                f"Unexpected status {resp.status_code} fetching frame {frame_number}."
            )
        return resp.content
