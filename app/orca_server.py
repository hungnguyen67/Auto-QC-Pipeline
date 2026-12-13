"""FastAPI backend & REST API for the T022 ORCA Web IDE."""
from __future__ import annotations

import atexit
import hashlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Optional

import cv2
import httpx
import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

if __package__:
    from .db.cases import CaseRulingConflictError, PostgresRulingStore
    from .db.pool import get_database_url, get_pool
    from .db.reviews import load_warning_reviews
    from .db.sessions import load_session, save_session, update_session_gate
    from .guideline_import import GuidelineImportError, MAX_GUIDELINE_BYTES, parse_guideline_document
else:
    from db.cases import CaseRulingConflictError, PostgresRulingStore
    from db.pool import get_database_url, get_pool
    from db.reviews import load_warning_reviews
    from db.sessions import load_session, save_session, update_session_gate
    from guideline_import import GuidelineImportError, MAX_GUIDELINE_BYTES, parse_guideline_document

from qc_engine.case_discussion import (  # noqa: E402
    add_case_message,
    build_case_card,
    list_case_messages,
)
from qc_engine.config import QCConfig, load_config  # noqa: E402
from qc_engine.engine import QCRunResult, run_qc  # noqa: E402
from qc_engine.integrations.cvat_client import (  # noqa: E402
    CVATAuthError,
    CVATClientError,
    CVATExportTimeoutError,
    CVATForbiddenHostError,
    CVATLocalClient,
    build_cvat_frame_url,
)
from qc_engine.hermes_copilot import (  # noqa: E402
    coach_annotation_fix,
    draft_lead_ruling,
    get_hermes_status,
)
from qc_engine.models import AnnotationRecord, ErrorRecord, FrameRecord  # noqa: E402
from qc_engine.parsers.bdd100k_parser import BDD100KParser  # noqa: E402
from qc_engine.parsers.cvat_xml_parser import CVATXMLParser  # noqa: E402
from qc_engine.parsers.normalizer import normalize_frames  # noqa: E402
from qc_engine.process_metrics import compute_process_metrics  # noqa: E402
from qc_engine.reporter import write_reports  # noqa: E402
from qc_engine.rulings import RulingStore  # noqa: E402
from qc_engine.triage import classify_lane, load_triage_rules  # noqa: E402
from qc_engine.visualizer import draw_overlay  # noqa: E402

CONFIG_PATH = ROOT / "configs" / "qc_config.yaml"
TRIAGE_CONFIG_PATH = ROOT / "configs" / "triage.yaml"
GUIDELINE_TEMPLATE_PATH = ROOT / "docs" / "GUIDELINE_UPLOAD_SAMPLE.docx"
DEMO_DIR = ROOT / "tests" / "fixtures" / "demo_sample"
REVIEWED_PATH = ROOT / "reports" / "reviewed_warnings.json"
WEB_DIR = Path(__file__).resolve().parent / "web"
ALLOWED_DATA_ROOTS = (ROOT / "tests" / "fixtures", ROOT / "private")
ON_RENDER = os.environ.get("RENDER") == "true"
MAX_SESSIONS = max(1, int(os.environ.get("T022_MAX_CACHED_SESSIONS", "3" if ON_RENDER else "128")))
MAX_PENDING_PILOT_RUNS = max(1, int(os.environ.get("T022_MAX_PENDING_PILOT_RUNS", "2" if ON_RENDER else "16")))
MAX_QC_RUNS_PER_WINDOW = max(1, int(os.environ.get("T022_MAX_QC_RUNS_PER_WINDOW", "3" if ON_RENDER else "128")))
QC_RUN_WINDOW_SECONDS = max(1, int(os.environ.get("T022_QC_RUN_WINDOW_SECONDS", "60")))
DEPLOY_COMMIT = os.environ.get("RENDER_GIT_COMMIT")
_QC_RUN_TIMES: deque[float] = deque()
_QC_RUN_LIMIT_LOCK = threading.Lock()


def _enforce_qc_run_limit() -> None:
    """Limit accepted QC runs across the whole server over a rolling time window."""
    now = time.monotonic()
    with _QC_RUN_LIMIT_LOCK:
        cutoff = now - QC_RUN_WINDOW_SECONDS
        while _QC_RUN_TIMES and _QC_RUN_TIMES[0] <= cutoff:
            _QC_RUN_TIMES.popleft()
        if len(_QC_RUN_TIMES) >= MAX_QC_RUNS_PER_WINDOW:
            retry_after = max(1, math.ceil(QC_RUN_WINDOW_SECONDS - (now - _QC_RUN_TIMES[0])))
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "QC_RUN_LIMIT",
                    "limit": MAX_QC_RUNS_PER_WINDOW,
                    "window_seconds": QC_RUN_WINDOW_SECONDS,
                    "retry_after_seconds": retry_after,
                },
                headers={"Retry-After": str(retry_after)},
            )
        _QC_RUN_TIMES.append(now)


@dataclass
class CachedSession:
    """In-memory cached QC run for overlay rendering, review updates, and exports."""

    session_id: str
    profile: str
    dataset_format: str
    config: QCConfig
    warn_hold_ratio: float
    frames: list[FrameRecord]
    result: QCRunResult
    gate_decision: str
    reviewed_warnings: dict[str, dict[str, str]]
    assets_dir: Optional[Path] = None
    source_name: str = ""
    task_type: str = "combined"
    guideline_id: Optional[str] = None
    guideline_version: Optional[str] = None
    cvat_context: Optional[dict[str, Any]] = None


class ReviewedUpdateRequest(BaseModel):
    """Payload for acknowledging or unacknowledging a WARNING finding."""

    session_id: str
    frame_id: str
    annotation_id: str
    error_type: str
    acknowledged: bool
    reason: str = ""


class CVATConnectionRequest(BaseModel):
    """Payload for testing connectivity to a local read-only CVAT instance."""

    base_url: str = "http://localhost:8080"


class CVATPullRunRequest(BaseModel):
    """Payload for pulling annotations and frames from local CVAT and running QC."""

    base_url: str = "http://localhost:8080"
    job_id: int
    profile: str = "cvat_bbox_polygon_polyline"
    fetch_images: bool = True
    tolerance_px: float = 1.0
    min_width_px: float = 8.0
    iou_error_threshold: float = 0.90
    warn_ratio_hold_pct: float = 10.0


_SESSION_CACHE: OrderedDict[str, CachedSession] = OrderedDict()
_SESSION_LOCK = threading.Lock()
_RUN_JOB_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_RUN_JOB_LOCK = threading.Lock()
_RUN_JOB_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="qc-run")
_REVIEWED_LOCK = threading.Lock()
_RULING_STORES: dict[Path, RulingStore] = {}
_RULING_STORES_LOCK = threading.Lock()


def _get_ruling_store(
    project_slug: str = "default",
    dataset_key: str = "default",
) -> RulingStore | PostgresRulingStore:
    raw_path = os.environ.get("T022_RULINGS_PATH", "").strip()
    if get_database_url() and not (raw_path and not os.environ.get("DATABASE_URL", "").strip()):
        return PostgresRulingStore(
            get_pool(),
            project_slug=project_slug,
            dataset_key=dataset_key,
        )
    path = Path(raw_path) if raw_path else (ROOT / "reports" / "rulings.json")
    resolved = path.resolve()
    with _RULING_STORES_LOCK:
        store = _RULING_STORES.get(resolved)
        if store is None:
            store = RulingStore(resolved)
            _RULING_STORES[resolved] = store
        return store


class OpenCaseRequest(BaseModel):
    """Payload for opening or retrieving a difficult case."""

    frame_id: str
    annotation_id: str
    error_type: str
    class_name: str
    lane: str = "ASK_LEAD"
    question: str
    actor: str
    role: str = "Annotator"


class RecordRulingRequest(BaseModel):
    """Payload for recording a Lead/Modeling ruling on a case."""

    decision: str
    answer: str
    actor: str
    role: str


class CaseMessageRequest(BaseModel):
    """Payload for appending a private discussion message to a case."""

    actor: str
    role: str
    text: str


class HermesCaseRequest(BaseModel):
    """Payload for read-only Hermes Copilot actions on an escalation case."""

    case_id: str
    lang: str = "vi"

def _ensure_postgres_schema() -> None:
    if not get_database_url():
        return
    if os.environ.get("T022_AUTO_MIGRATE", "1") == "0":
        return
    pool = get_pool()
    with pool.connection() as conn:
        row = conn.execute("SELECT to_regclass('public.cases')").fetchone()
        if row is not None and row[0] is not None:
            return
    from alembic import command
    from alembic.config import Config

    alembic_cfg = Config(str(ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(alembic_cfg, "head")


app = FastAPI(title="T022 ORCA Web IDE", version="1.0.0")


@app.on_event("startup")
def _on_startup() -> None:
    _ensure_postgres_schema()
if WEB_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.middleware("http")
async def _revalidate_html_and_static(request: Request, call_next: Any) -> Response:
    """Force the browser to revalidate HTML/JS/CSS so edited modules are not reused from cache."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    if request.url.path == "/api/config" and DEPLOY_COMMIT:
        response.headers["X-T022-Deploy-Commit"] = DEPLOY_COMMIT
    return response


def _validate_allowed_dir(path_str: str) -> Optional[Path]:
    """Validate that a server-side directory path is permitted and within ALLOWED_DATA_ROOTS."""
    cleaned = path_str.strip()
    if not cleaned:
        return None
    if os.environ.get("ORCA_UPLOAD_ONLY", "").strip() == "1":
        raise HTTPException(
            status_code=403,
            detail="Server-side directory paths are disabled in ORCA_UPLOAD_ONLY mode",
        )
    try:
        resolved = Path(cleaned).expanduser().resolve()
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=403,
            detail="Directory path is outside allowed data roots",
        ) from exc
    if not any(resolved.is_relative_to(root.resolve()) for root in ALLOWED_DATA_ROOTS):
        raise HTTPException(
            status_code=403,
            detail="Directory path is outside allowed data roots",
        )
    return resolved


def _discover_presets() -> dict[str, dict[str, Any]]:
    """Return available local demo/UAT presets whose required assets exist."""
    mentor_root = ROOT / "private" / "mentor_test"
    candidates = [
        {
            "id": "demo_a_sample",
            "label": "Profile A · Built-in Demo Sample",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": DEMO_DIR / "annotations.xml",
            "images_dir": DEMO_DIR / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "mentor_profile_a",
            "label": "Profile A · Mentor Test (Urban)",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": mentor_root / "01_profile_a_cvat_urban" / "annotations.xml",
            "images_dir": mentor_root / "01_profile_a_cvat_urban" / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "mentor_profile_b",
            "label": "Profile B · Mentor Test (SemSeg)",
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "ann_path": mentor_root / "02_profile_b_semseg" / "annotations.xml",
            "images_dir": mentor_root / "02_profile_b_semseg" / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "benchmark_v2_profile_a_200",
            "label": "UAT \u00b7 Profile A \u2014 CVAT (200 \u1ea3nh)",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": ROOT / "data" / "work" / "benchmark v2" / "profile a" / "det_200_cvat" / "annotations.xml",
            "images_dir": ROOT / "data" / "work" / "benchmark v2" / "profile a" / "det_200_cvat" / "images",
            "ins_seg_dir": None,
            "guideline_path": ROOT / "data" / "work" / "benchmark v2" / "profile a" / "det_200_cvat" / "GUIDELINE_PROFILE_A_200.docx",
            "preset_summary": "UAT m\u00f4 ph\u1ecfng \u00b7 benchmark v2 \u00b7 200 \u1ea3nh/profile.",
        },
        {
            "id": "benchmark_v2_profile_b_200",
            "label": "UAT \u00b7 Profile B \u2014 Semantic Segmentation (200 \u1ea3nh)",
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "ann_path": ROOT / "data" / "work" / "benchmark v2" / "profile b" / "seg_200" / "annotations.xml",
            "images_dir": ROOT / "data" / "work" / "benchmark v2" / "profile b" / "seg_200" / "images",
            "ins_seg_dir": None,
            "guideline_path": ROOT / "data" / "work" / "benchmark v2" / "profile b" / "seg_200" / "GUIDELINE_SEG_200.docx",
            "preset_summary": "UAT m\u00f4 ph\u1ecfng \u00b7 benchmark v2 \u00b7 200 \u1ea3nh/profile.",
        },
        {
            "id": "benchmark_v2_profile_c_200",
            "label": "UAT \u00b7 Profile C \u2014 BDD100K Detection (200 \u1ea3nh)",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "task_type": "combined",
            "ann_path": ROOT / "data" / "work" / "benchmark v2" / "profile c" / "det_200" / "annotations.json",
            "images_dir": ROOT / "data" / "work" / "benchmark v2" / "profile c" / "det_200" / "images",
            "ins_seg_dir": None,
            "guideline_path": ROOT / "data" / "work" / "benchmark v2" / "profile c" / "det_200" / "GUIDELINE_DET_200.docx",
            "preset_summary": "UAT m\u00f4 ph\u1ecfng \u00b7 benchmark v2 \u00b7 200 \u1ea3nh/profile.",
        },
        {
            "id": "extra_smoke_a",
            "label": "Profile A · Extra Smoke",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": mentor_root / "04_extra_smoke" / "annotations.xml",
            "images_dir": mentor_root / "04_extra_smoke" / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "drive_smoke",
            "label": "Profile A · Drive Smoke (25 cases)",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": mentor_root / "05_drive_smoke" / "annotations.xml",
            "images_dir": mentor_root / "05_drive_smoke" / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "drive_smoke_b",
            "label": "Profile B · Drive Smoke SemSeg",
            "profile": "cvat_semantic_seg",
            "dataset_format": "cvat_xml",
            "ann_path": mentor_root / "06_profile_b_semseg" / "annotations.xml",
            "images_dir": mentor_root / "06_profile_b_semseg" / "images",
            "ins_seg_dir": None,
        },
        {
            "id": "drive_smoke_c",
            "label": "Profile C · Drive Smoke BDD100K",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "task_type": "combined",
            "ann_path": mentor_root / "07_profile_c_bdd100k" / "annotations.json",
            "images_dir": mentor_root / "07_profile_c_bdd100k" / "images",
            "ins_seg_dir": mentor_root / "07_profile_c_bdd100k" / "ins_seg",
        },
    ]
    return {
        c["id"]: c
        for c in candidates
        if c["ann_path"].is_file()
        and c["images_dir"].is_dir()
        and (c.get("guideline_path") is None or c["guideline_path"].is_file())
    }


def _cache_session_in_memory(session: CachedSession) -> None:
    evicted_sessions: list[CachedSession] = []
    with _SESSION_LOCK:
        _SESSION_CACHE[session.session_id] = session
        _SESSION_CACHE.move_to_end(session.session_id)
        while len(_SESSION_CACHE) > MAX_SESSIONS:
            _, evicted = _SESSION_CACHE.popitem(last=False)
            evicted_sessions.append(evicted)
    for evicted in evicted_sessions:
        _remove_session_assets(evicted)


def _get_session(session_id: str) -> CachedSession:
    with _SESSION_LOCK:
        session = _SESSION_CACHE.get(session_id)
        if session is not None:
            _SESSION_CACHE.move_to_end(session_id)
            return session

    if get_database_url():
        loaded = load_session(get_pool(), session_id)
        if loaded is not None:
            _cache_session_in_memory(loaded)
            return loaded

    raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}")


def _store_session(session: CachedSession) -> None:
    if get_database_url():
        save_session(
            get_pool(),
            session,
            consistency_stats=_compute_consistency_stats(session.frames),
        )
    _cache_session_in_memory(session)


def _remove_session_assets(session: CachedSession) -> None:
    if session.assets_dir is not None and session.assets_dir.exists():
        shutil.rmtree(session.assets_dir)


def _clear_session_cache() -> None:
    with _SESSION_LOCK:
        sessions = list(_SESSION_CACHE.values())
        _SESSION_CACHE.clear()
    for session in sessions:
        _remove_session_assets(session)


atexit.register(_clear_session_cache)


def _build_override_config(
    base_cfg: QCConfig,
    tol_px: float,
    min_w: float,
    dup_iou: float,
    warn_hold_ratio: float,
    min_h: Optional[float] = None,
) -> QCConfig:
    raw = json.loads(json.dumps(base_cfg.raw))
    raw["rules"]["bbox_bounds"]["tolerance_px"] = float(tol_px)
    raw["rules"]["bbox_tiny"]["min_width_px"] = float(min_w)
    raw["rules"]["bbox_tiny"]["min_height_px"] = float(min_h if min_h is not None else min_w)
    raw["rules"]["bbox_duplicate"]["iou_error_threshold"] = float(dup_iou)
    raw["gate"]["warn_ratio_hold"] = float(warn_hold_ratio)
    cfg_sha = hashlib.sha256(json.dumps(raw, sort_keys=True).encode("utf-8")).hexdigest()
    return replace(
        base_cfg,
        raw=raw,
        config_sha256=cfg_sha,
        gate=raw["gate"],
        rules=raw["rules"],
    )


def _merge_guideline_config(base_cfg: QCConfig, guideline_config: Any) -> QCConfig:
    if not isinstance(guideline_config, dict):
        raise ValueError("qc_config must be a mapping.")
    allowed_keys = {"dataset", "gate", "class_alias_map", "profiles", "rules"}
    unknown_keys = set(guideline_config) - allowed_keys
    if unknown_keys:
        raise ValueError(f"Unsupported qc_config keys: {', '.join(sorted(unknown_keys))}")
    profile_updates = guideline_config.get("profiles", {})
    if not isinstance(profile_updates, dict):
        raise ValueError("qc_config profiles must be a mapping.")
    unknown_profiles = set(profile_updates) - set(base_cfg.profiles)
    if unknown_profiles:
        raise ValueError(f"Unsupported QC profiles: {', '.join(sorted(unknown_profiles))}")

    raw = json.loads(json.dumps(base_cfg.raw))

    def merge(target: dict[str, Any], updates: dict[str, Any]) -> None:
        for key, value in updates.items():
            if key == "profiles":
                for profile_name, profile_config in value.items():
                    target[key][profile_name] = profile_config
                continue
            if isinstance(value, dict) and isinstance(target.get(key), dict):
                merge(target[key], value)
            else:
                target[key] = value

    try:
        merge(raw, guideline_config)
    except RecursionError as exc:
        raise ValueError("qc_config is nested too deeply.") from exc
    if not all(isinstance(raw.get(key), dict) for key in allowed_keys):
        raise ValueError("qc_config must contain valid dataset, gate, profiles, and rules mappings.")
    if not all(isinstance(value, dict) for value in raw["profiles"].values()):
        raise ValueError("Every qc_config profile must be a mapping.")
    if not all(isinstance(value, dict) for value in raw["rules"].values()):
        raise ValueError("Every qc_config rule must be a mapping.")

    dataset = raw["dataset"]
    profile = dataset.get("profile")
    dataset_format = dataset.get("format")
    if not isinstance(profile, str) or profile not in raw["profiles"]:
        raise ValueError(f"qc_config selects an unknown profile: {profile!r}")
    if dataset_format not in {"cvat_xml", "bdd100k"}:
        raise ValueError(f"qc_config selects an unsupported format: {dataset_format!r}")
    expected_format = "bdd100k" if profile == "bdd100k" else "cvat_xml"
    if dataset_format != expected_format:
        raise ValueError(f"qc_config profile {profile!r} requires format {expected_format!r}.")

    def number(mapping: dict[str, Any], key: str, label: str) -> float:
        value = mapping.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"qc_config {label} must be a finite number.")
        return float(value)

    bounds = raw["rules"].get("bbox_bounds")
    tiny = raw["rules"].get("bbox_tiny")
    duplicate = raw["rules"].get("bbox_duplicate")
    if not all(isinstance(value, dict) for value in (bounds, tiny, duplicate)):
        raise ValueError("qc_config must define bbox_bounds, bbox_tiny, and bbox_duplicate rules.")
    tolerance = number(bounds, "tolerance_px", "bbox_bounds.tolerance_px")
    min_width = number(tiny, "min_width_px", "bbox_tiny.min_width_px")
    min_height = number(tiny, "min_height_px", "bbox_tiny.min_height_px")
    duplicate_iou = number(duplicate, "iou_error_threshold", "bbox_duplicate.iou_error_threshold")
    warn_ratio = number(raw["gate"], "warn_ratio_hold", "gate.warn_ratio_hold")
    if not 0 <= tolerance <= 10:
        raise ValueError("qc_config bbox bounds tolerance must be between 0 and 10 px.")
    if not math.isclose(tolerance * 2, round(tolerance * 2), abs_tol=1e-9):
        raise ValueError("qc_config bbox bounds tolerance must use 0.5 px increments.")
    if not 1 <= min_width <= 50 or not 1 <= min_height <= 50:
        raise ValueError("qc_config minimum box width and height must be between 1 and 50 px.")
    if not math.isclose(min_width, round(min_width), abs_tol=1e-9):
        raise ValueError("qc_config minimum box width must use whole-pixel increments.")
    if not 0.5 <= duplicate_iou <= 0.99:
        raise ValueError("qc_config duplicate IoU threshold must be between 0.50 and 0.99.")
    if not math.isclose(duplicate_iou * 100, round(duplicate_iou * 100), abs_tol=1e-9):
        raise ValueError("qc_config duplicate IoU threshold must use 0.01 increments.")
    if not 0 <= warn_ratio <= 1:
        raise ValueError("qc_config gate.warn_ratio_hold must be between 0 and 1.")
    if not math.isclose(warn_ratio * 100, round(warn_ratio * 100), abs_tol=1e-9):
        raise ValueError("qc_config gate.warn_ratio_hold must use whole-percentage increments.")

    try:
        canonical_config = json.dumps(raw, sort_keys=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("qc_config values must be finite JSON-compatible data.") from exc
    aliases = {str(key): str(value) for key, value in raw["class_alias_map"].items()}
    config_sha256 = hashlib.sha256(canonical_config).hexdigest()
    return replace(
        base_cfg,
        raw=raw,
        config_sha256=config_sha256,
        dataset=raw["dataset"],
        gate=raw["gate"],
        class_alias_map=aliases,
        profiles=raw["profiles"],
        rules=raw["rules"],
    )


def _guideline_preview(cfg: QCConfig, guideline: dict[str, Any]) -> dict[str, Any]:
    dataset = cfg.dataset
    expected_size = dataset.get("expected_image_size")
    image_size = (
        f"{expected_size[0]} × {expected_size[1]} px"
        if isinstance(expected_size, list) and len(expected_size) == 2
        else "Not specified"
    )
    thresholds = [{"label": "Expected image size", "value": image_size}]

    def append_values(prefix: str, values: Any) -> None:
        if isinstance(values, dict):
            for key, value in values.items():
                append_values(f"{prefix}.{key}" if prefix else str(key), value)
        elif isinstance(values, list):
            thresholds.append({"label": prefix, "value": ", ".join(str(value) for value in values)})
        elif isinstance(values, bool):
            thresholds.append({"label": prefix, "value": "enabled" if values else "disabled"})
        elif isinstance(values, (int, float, str)):
            thresholds.append({"label": prefix, "value": str(values)})

    append_values("gate", cfg.gate)
    append_values("rules", cfg.rules)
    append_values(f"profile.{dataset['profile']}", cfg.get_profile(dataset["profile"]))
    return {
        "guideline": {
            "id": guideline["id"],
            "version": guideline["version"],
            "approval_status": guideline["approval_status"],
        },
        "profile": dataset["profile"],
        "dataset_format": dataset["format"],
        "defaults": {
            "tolerance_px": float(cfg.rules["bbox_bounds"]["tolerance_px"]),
            "min_width_px": float(cfg.rules["bbox_tiny"]["min_width_px"]),
            "iou_error_threshold": float(cfg.rules["bbox_duplicate"]["iou_error_threshold"]),
            "warn_ratio_hold_pct": int(round(float(cfg.gate["warn_ratio_hold"]) * 100)),
        },
        "thresholds": thresholds,
        "config": cfg.raw,
    }


def _get_triage_rules() -> dict[str, Any]:
    return load_triage_rules(TRIAGE_CONFIG_PATH)


def _error_to_dict(err: ErrorRecord) -> dict[str, Any]:
    return {
        "frame_id": err.frame_id,
        "annotation_id": err.annotation_id,
        "related_annotation_id": err.related_annotation_id,
        "class_name": err.class_name,
        "error_type": err.error_type,
        "severity": err.severity,
        "qc_category": err.qc_category,
        "cvat_issue_type": err.cvat_issue_type,
        "lane": classify_lane(err, _get_triage_rules()),
        "guideline_ref": err.guideline_ref,
        "message": err.message,
        "location": err.location,
        "metrics": err.metrics,
    }


def _compute_gate_with_reviewed(
    result: QCRunResult,
    reviewed: dict[str, dict[str, str]],
    warn_ratio_hold: float,
) -> tuple[str, int, int, int, float]:
    n_errors = int(result.summary.get("error_count", 0))
    total_frames = max(1, int(result.summary.get("total_frames", 0)))
    unreviewed_warn_frames = {
        e.frame_id
        for e in result.errors
        if e.severity == "WARNING"
        and f"{e.frame_id}|{e.annotation_id}|{e.error_type}" not in reviewed
    }
    n_unreviewed_warns = sum(
        1
        for e in result.errors
        if e.severity == "WARNING"
        and f"{e.frame_id}|{e.annotation_id}|{e.error_type}" not in reviewed
    )
    warn_ratio = len(unreviewed_warn_frames) / total_frames
    if n_errors > 0:
        return "REWORK", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio
    if warn_ratio >= warn_ratio_hold:
        return "HOLD", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio
    return "RELEASE", n_errors, n_unreviewed_warns, len(unreviewed_warn_frames), warn_ratio


def _load_initial_reviewed() -> dict[str, dict[str, str]]:
    if get_database_url():
        return load_warning_reviews(get_pool())
    if not REVIEWED_PATH.is_file():
        return {}
    try:
        payload = json.loads(REVIEWED_PATH.read_text(encoding="utf-8"))
        items = payload.get("reviewed", []) if isinstance(payload, dict) else payload
        out: dict[str, dict[str, str]] = {}
        for item in items:
            key = f"{item['frame_id']}|{item['annotation_id']}|{item['error_type']}"
            out[key] = {"reason": str(item.get("reason", "Đã kiểm tra mắt, hợp lệ"))}
        return out
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return {}


def _save_reviewed_file(reviewed: dict[str, dict[str, str]]) -> None:
    REVIEWED_PATH.parent.mkdir(parents=True, exist_ok=True)
    items = []
    for key, meta in sorted(reviewed.items()):
        frame_id, ann_id, error_type = key.split("|", 2)
        items.append(
            {
                "frame_id": frame_id,
                "annotation_id": ann_id,
                "error_type": error_type,
                "reason": meta.get("reason", ""),
            }
        )
    payload = json.dumps({"reviewed": items}, indent=2, ensure_ascii=False)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".reviewed_",
        suffix=".tmp",
        dir=str(REVIEWED_PATH.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, REVIEWED_PATH)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _annotation_area_px2(ann: AnnotationRecord) -> float:
    """Return annotation area in px^2 for stats aggregation, or NaN if unavailable."""
    if ann.bbox is not None:
        return float(ann.bbox.area)
    if ann.mask is not None and ann.mask.mask is not None:
        return float(np.count_nonzero(ann.mask.mask))
    if ann.shape_type == "polygon" and ann.polygons:
        total_area = 0.0
        has_valid = False
        for poly in ann.polygons:
            pts = poly.exterior
            if len(pts) >= 3 and all(math.isfinite(x) and math.isfinite(y) for x, y in pts):
                s = sum(
                    pts[i][0] * pts[(i + 1) % len(pts)][1]
                    - pts[(i + 1) % len(pts)][0] * pts[i][1]
                    for i in range(len(pts))
                )
                total_area += abs(s) * 0.5
                has_valid = True
        return total_area if has_valid else float("nan")
    return float("nan")


def _safe_float(val: Any) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    return f if math.isfinite(f) else None


def _compute_consistency_stats(frames: list[FrameRecord]) -> list[dict[str, Any]]:
    rows = [
        {
            "frame_id": fr.frame_id,
            "class_name": ann.class_name,
            "area_px2": _annotation_area_px2(ann),
            "occluded": ann.attributes.get("occluded"),
            "truncated": ann.attributes.get("truncated"),
        }
        for fr in frames
        for ann in fr.annotations
    ]
    if not rows:
        return []

    sdf = pd.DataFrame(rows)
    sdf["area_px2"] = pd.to_numeric(sdf["area_px2"], errors="coerce")
    sdf["occluded_num"] = pd.to_numeric(sdf["occluded"], errors="coerce")
    sdf["truncated_num"] = pd.to_numeric(sdf["truncated"], errors="coerce")

    stats: list[dict[str, Any]] = []
    for class_name, grp in sdf.groupby("class_name", sort=True):
        area_valid = grp["area_px2"].dropna()
        occ_valid = grp["occluded_num"].dropna()
        trunc_valid = grp["truncated_num"].dropna()
        stats.append(
            {
                "class_name": str(class_name),
                "count": int(len(grp)),
                "median_area_px2": _safe_float(area_valid.median()) if len(area_valid) else None,
                "occluded_rate": round(float(occ_valid.mean()), 2) if len(occ_valid) else None,
                "truncated_rate": round(float(trunc_valid.mean()), 2) if len(trunc_valid) else None,
            }
        )
    return stats


def _parse_frames_from_bytes(
    ann_bytes: bytes,
    cfg: QCConfig,
    profile: str,
    dataset_format: str,
    images_dir_str: str,
    ins_seg_dir_str: str,
    persistent_upload_dir: Optional[Path] = None,
) -> list[FrameRecord]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        img_dir = Path(images_dir_str) if images_dir_str else None
        resolved_img_dir = img_dir if (img_dir and img_dir.is_dir()) else None

        if zipfile.is_zipfile(io.BytesIO(ann_bytes)):
            extract_root = persistent_upload_dir or (Path(tmp_dir) / "uploaded")
            extract_root.mkdir(parents=True, exist_ok=True)
            extract_root_resolved = extract_root.resolve()

            with zipfile.ZipFile(io.BytesIO(ann_bytes)) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    member_path = Path(member.filename)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError("ZIP contains unsafe file paths")
                    target = (extract_root / member_path).resolve()
                    if not target.is_relative_to(extract_root_resolved):
                        raise ValueError("ZIP contains unsafe file paths")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(member))

            xml_candidates = sorted(
                (p for p in extract_root.rglob("*") if p.is_file() and p.suffix.lower() == ".xml"),
                key=lambda p: (p.name.lower() != "annotations.xml", len(p.parts)),
            )
            json_candidates = sorted(
                (p for p in extract_root.rglob("*") if p.is_file() and p.suffix.lower() == ".json"),
                key=lambda p: (p.name.lower() not in {"annotations.json", "labels.json"}, len(p.parts)),
            )

            zip_ann_path = xml_candidates[0] if xml_candidates else None
            if zip_ann_path is not None:
                dataset_format = "cvat_xml"
            if zip_ann_path is None and json_candidates:
                zip_ann_path = json_candidates[0]
                dataset_format = "bdd100k"
            if zip_ann_path is None:
                raise ValueError("ZIP must contain annotations.xml or a BDD100K JSON annotation file")

            ann_bytes = zip_ann_path.read_bytes()
            zip_images_dirs = [
                p for p in (extract_root.rglob("*")) if p.is_dir() and p.name.lower() in {"images", "image"}
            ]
            if zip_images_dirs:
                resolved_img_dir = zip_images_dirs[0]
            else:
                image_files = [
                    p for p in extract_root.rglob("*")
                    if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
                ]
                if image_files:
                    resolved_img_dir = extract_root

        if dataset_format == "bdd100k":
            ann_path = Path(tmp_dir) / "annotations.json"
            ann_path.write_bytes(ann_bytes)
            bezier_samples = int(
                cfg.get_rule("polygon_validity").get("bezier_samples_per_segment", 8)
            )
            ins_dir = Path(ins_seg_dir_str) if ins_seg_dir_str else None
            resolved_ins_dir = ins_dir if (ins_dir and ins_dir.is_dir()) else None
            ins_seg_category_map = cfg.get_profile(profile).get("ins_seg_category_map")
            return BDD100KParser(
                bezier_samples=bezier_samples,
                ins_seg_dir=resolved_ins_dir,
                ins_seg_category_map=ins_seg_category_map,
            ).parse(ann_path, images_dir=resolved_img_dir)

        xml_path = Path(tmp_dir) / "annotations.xml"
        xml_path.write_bytes(ann_bytes)
        return CVATXMLParser().parse(xml_path, images_dir=resolved_img_dir)


def _render_reports_bytes(result: QCRunResult) -> tuple[bytes, bytes]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path, json_path = write_reports(result, Path(tmp_dir))
        return csv_path.read_bytes(), json_path.read_bytes()


@app.get("/")
def serve_index() -> Response:
    """Serve the Web IDE entry HTML if present, or 404 JSON otherwise."""
    index_path = WEB_DIR / "index.html"
    if index_path.is_file():
        return FileResponse(index_path)
    return JSONResponse({"detail": "Web UI not found"}, status_code=404)


@app.get("/landing")
def serve_landing() -> RedirectResponse:
    """Keep older landing-page bookmarks on the current application entry page."""
    return RedirectResponse(url="/", status_code=302)


@app.get("/api/config")
def get_config() -> dict[str, Any]:
    """Return available QC profiles, formats, default thresholds, and demo status."""
    cfg = load_config(CONFIG_PATH)
    return {
        "profiles": list(cfg.profiles.keys()),
        "formats": ["cvat_xml", "bdd100k"],
        "default_profile": cfg.dataset["profile"],
        "default_format": cfg.dataset["format"],
        "defaults": {
            "tolerance_px": float(cfg.rules["bbox_bounds"]["tolerance_px"]),
            "min_width_px": float(cfg.rules["bbox_tiny"]["min_width_px"]),
            "iou_error_threshold": float(cfg.rules["bbox_duplicate"]["iou_error_threshold"]),
            "warn_ratio_hold_pct": int(round(float(cfg.gate["warn_ratio_hold"]) * 100)),
        },
        "demo_available": (DEMO_DIR / "annotations.xml").is_file(),
        "default_demo_images_dir": str(DEMO_DIR / "images"),
    }


@app.get("/api/presets")
def get_presets() -> dict[str, Any]:
    """Return available demo presets without exposing server-side filesystem paths."""
    presets = [
        {
            "id": pid,
            "label": p["label"],
            "profile": p["profile"],
            "dataset_format": p["dataset_format"],
            **({"task_type": p["task_type"]} if p.get("task_type", "combined") != "combined" else {}),
            "has_ins_seg": bool(p["ins_seg_dir"] is not None and p["ins_seg_dir"].is_dir()),
            **({"guideline_name": p["guideline_path"].name} if p.get("guideline_path") else {}),
            **({"preset_summary": p["preset_summary"]} if p.get("preset_summary") else {}),
        }
        for pid, p in _discover_presets().items()
    ]
    return {"presets": presets}


@app.post("/api/guideline/preview")
async def preview_guideline(file: UploadFile = File(...)) -> dict[str, Any]:
    """Extract and validate a guideline without changing the server's default config."""
    content = await file.read(MAX_GUIDELINE_BYTES + 1)
    if len(content) > MAX_GUIDELINE_BYTES:
        raise HTTPException(status_code=413, detail="Guideline file exceeds the 10 MB upload limit.")
    try:
        guideline = parse_guideline_document(file.filename or "", content)
        cfg = _merge_guideline_config(load_config(CONFIG_PATH), guideline["qc_config"])
    except (GuidelineImportError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _guideline_preview(cfg, guideline)


@app.get("/api/guideline/template")
def download_guideline_template() -> FileResponse:
    """Download the editable Vietnamese DOCX guideline form."""
    if not GUIDELINE_TEMPLATE_PATH.is_file():
        raise HTTPException(status_code=404, detail="Vietnamese guideline template is unavailable.")
    return FileResponse(
        GUIDELINE_TEMPLATE_PATH,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename="T022_Guideline_Form_VI.docx",
    )


@app.post("/api/run")
async def post_run(
    profile: str = Form("cvat_bbox_polygon_polyline"),
    dataset_format: str = Form("cvat_xml"),
    task_type: str = Form("combined"),
    use_demo: bool = Form(True),
    preset_id: str = Form(""),
    images_dir: str = Form(""),
    ins_seg_dir: str = Form(""),
    tolerance_px: float = Form(1.0),
    min_width_px: float = Form(8.0),
    iou_error_threshold: float = Form(0.90),
    warn_ratio_hold_pct: float = Form(10.0),
    guideline_config: str = Form(""),
    guideline_id: str = Form(""),
    guideline_version: str = Form(""),
    file: Optional[UploadFile] = File(default=None),
    _background_job_id: str = "",
) -> dict[str, Any]:
    """Execute Auto-QC on a preset, demo data, or an uploaded annotation file and cache the session."""
    _enforce_qc_run_limit()
    base_cfg = load_config(CONFIG_PATH)
    guideline_config_json = guideline_config.strip()
    guideline_id = guideline_id.strip()
    guideline_version = guideline_version.strip()
    if guideline_config_json:
        if not guideline_id or not guideline_version:
            raise HTTPException(
                status_code=400,
                detail="Confirmed guideline ID and version are required with guideline_config.",
            )
        try:
            uploaded_config = json.loads(guideline_config_json)
            base_cfg = _merge_guideline_config(base_cfg, uploaded_config)
        except (json.JSONDecodeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=f"Invalid guideline config: {exc}") from exc
        if profile != base_cfg.dataset["profile"] or dataset_format != base_cfg.dataset["format"]:
            raise HTTPException(
                status_code=400,
                detail="Selected profile and format must match the confirmed guideline.",
            )
    elif guideline_id or guideline_version:
        raise HTTPException(status_code=400, detail="Guideline metadata requires guideline_config.")
    else:
        guideline_id = ""
        guideline_version = ""

    images_dir_warning: Optional[str] = None
    cleaned_preset_id = preset_id.strip()
    cleaned_images_dir = images_dir.strip()
    cleaned_ins_seg_dir = ins_seg_dir.strip()
    default_demo_img_dir = str(DEMO_DIR / "images")
    source_name = ""
    uploaded_asset_dir: Optional[Path] = None

    if cleaned_preset_id:
        presets = _discover_presets()
        preset = presets.get(cleaned_preset_id)
        if preset is None:
            raise HTTPException(status_code=404, detail=f"Unknown preset: {cleaned_preset_id}")
        profile = preset["profile"]
        dataset_format = preset["dataset_format"]
        task_type = preset.get("task_type", "combined")
        if not guideline_config_json and preset.get("guideline_path") is not None:
            try:
                preset_guideline = parse_guideline_document(
                    preset["guideline_path"].name,
                    preset["guideline_path"].read_bytes(),
                )
                preset_cfg = _merge_guideline_config(base_cfg, preset_guideline["qc_config"])
            except (GuidelineImportError, ValueError) as exc:
                raise HTTPException(status_code=500, detail=f"Bundled preset guideline is invalid: {exc}") from exc
            if preset_cfg.dataset["profile"] != profile or preset_cfg.dataset["format"] != dataset_format:
                raise HTTPException(status_code=500, detail="Bundled preset guideline does not match its dataset.")
            base_cfg = preset_cfg
            guideline_id = preset_guideline["id"]
            guideline_version = preset_guideline["version"]
        if guideline_config_json and (
            profile != base_cfg.dataset["profile"] or dataset_format != base_cfg.dataset["format"]
        ):
            raise HTTPException(
                status_code=400,
                detail="Selected preset profile and format do not match the confirmed guideline.",
            )
        cleaned_images_dir = str(preset["images_dir"])
        cleaned_ins_seg_dir = (
            str(preset["ins_seg_dir"])
            if (
                preset.get("decode_ins_seg_masks", True)
                and preset["ins_seg_dir"] is not None
                and preset["ins_seg_dir"].is_dir()
            )
            else ""
        )
        ann_bytes = preset["ann_path"].read_bytes()
        source_name = cleaned_preset_id
    else:
        if profile not in base_cfg.profiles:
            raise HTTPException(status_code=400, detail=f"Unknown profile: {profile}")
        if dataset_format not in {"cvat_xml", "bdd100k"}:
            raise HTTPException(status_code=400, detail=f"Unsupported dataset_format: {dataset_format}")

        if use_demo:
            if dataset_format != "cvat_xml":
                raise HTTPException(status_code=400, detail="Demo sample only supports cvat_xml format.")
            demo_xml = DEMO_DIR / "annotations.xml"
            if not demo_xml.is_file():
                raise HTTPException(status_code=404, detail="Demo annotations.xml not found.")
            if cleaned_images_dir and not (
                cleaned_images_dir == default_demo_img_dir
                or Path(cleaned_images_dir).expanduser().resolve() == (DEMO_DIR / "images").resolve()
            ):
                resolved_img = _validate_allowed_dir(cleaned_images_dir)
                cleaned_images_dir = str(resolved_img) if resolved_img else ""
            resolved_ins = _validate_allowed_dir(cleaned_ins_seg_dir)
            cleaned_ins_seg_dir = str(resolved_ins) if resolved_ins else ""
            ann_bytes = demo_xml.read_bytes()
            source_name = "demo_sample"
        else:
            if file is None:
                raise HTTPException(status_code=400, detail="Annotation file is required when use_demo is false.")
            if cleaned_images_dir:
                is_default_demo = cleaned_images_dir == default_demo_img_dir
                if not is_default_demo:
                    try:
                        is_default_demo = (
                            Path(cleaned_images_dir).expanduser().resolve()
                            == (DEMO_DIR / "images").resolve()
                        )
                    except (OSError, ValueError):
                        is_default_demo = False
                if is_default_demo:
                    images_dir_warning = (
                        "Default demo_sample/images folder was skipped for custom upload to prevent false "
                        "'Image file not found' errors. Provide your own images directory if needed."
                    )
                    cleaned_images_dir = ""
                else:
                    resolved_img = _validate_allowed_dir(cleaned_images_dir)
                    cleaned_images_dir = str(resolved_img) if resolved_img else ""
            resolved_ins = _validate_allowed_dir(cleaned_ins_seg_dir)
            cleaned_ins_seg_dir = str(resolved_ins) if resolved_ins else ""
            ann_bytes = await file.read()
            if zipfile.is_zipfile(io.BytesIO(ann_bytes)):
                with zipfile.ZipFile(io.BytesIO(ann_bytes)) as archive:
                    contains_images = any(
                        not member.is_dir()
                        and Path(member.filename).suffix.lower() in {".jpg", ".jpeg", ".png"}
                        for member in archive.infolist()
                    )
                if contains_images:
                    if images_dir_warning:
                        images_dir_warning = None
                    uploaded_asset_dir = Path(tempfile.mkdtemp(prefix="orca-session-assets-"))
            source_name = file.filename or "upload"

    if profile not in base_cfg.profiles:
        raise HTTPException(status_code=400, detail=f"Unknown profile: {profile}")
    if dataset_format not in {"cvat_xml", "bdd100k"}:
        raise HTTPException(status_code=400, detail=f"Unsupported dataset_format: {dataset_format}")
    if task_type not in {"bbox", "segmentation", "combined"}:
        raise HTTPException(status_code=400, detail=f"Unsupported task_type: {task_type}")

    warn_hold_ratio = float(warn_ratio_hold_pct) / 100.0
    guideline_min_height = (
        float(base_cfg.rules["bbox_tiny"]["min_height_px"])
        if guideline_config_json
        else None
    )
    active_cfg = _build_override_config(
        base_cfg,
        tol_px=tolerance_px,
        min_w=min_width_px,
        dup_iou=iou_error_threshold,
        warn_hold_ratio=warn_hold_ratio,
        min_h=guideline_min_height,
    )

    try:
        frames = _parse_frames_from_bytes(
            ann_bytes=ann_bytes,
            cfg=active_cfg,
            profile=profile,
            dataset_format=dataset_format,
            images_dir_str=cleaned_images_dir,
            ins_seg_dir_str=cleaned_ins_seg_dir,
            persistent_upload_dir=uploaded_asset_dir,
        )
    except (ET.ParseError, json.JSONDecodeError, ValueError, UnicodeDecodeError) as exc:
        if uploaded_asset_dir is not None:
            shutil.rmtree(uploaded_asset_dir)
        raise HTTPException(status_code=400, detail=f"Invalid annotation file: {exc}") from exc
    if dataset_format == "bdd100k" and task_type != "combined":
        allowed_shapes = {"bbox"} if task_type == "bbox" else {"polygon", "polyline", "mask"}
        for frame in frames:
            frame.annotations = [ann for ann in frame.annotations if ann.shape_type in allowed_shapes]
    frames = normalize_frames(frames, active_cfg)
    result = run_qc(
        frames=frames,
        config=active_cfg,
        profile_name=profile,
        dataset_format=dataset_format,
    )

    reviewed = _load_initial_reviewed()
    gate_decision, _, _, _, _ = _compute_gate_with_reviewed(result, reviewed, warn_hold_ratio)

    session_id = uuid.uuid4().hex
    _store_session(
        CachedSession(
            session_id=session_id,
            profile=profile,
            dataset_format=dataset_format,
            config=active_cfg,
            warn_hold_ratio=warn_hold_ratio,
            frames=frames,
            result=result,
            gate_decision=gate_decision,
            reviewed_warnings=dict(reviewed),
            assets_dir=uploaded_asset_dir,
            source_name=source_name,
            task_type=task_type,
            guideline_id=guideline_id or None,
            guideline_version=guideline_version or None,
        )
    )

    frame_list = [
        {
            "frame_id": f.frame_id,
            "width": f.width,
            "height": f.height,
            "annotation_count": len(f.annotations),
        }
        for f in frames
    ]

    return {
        "session_id": session_id,
        "source_name": source_name,
        "profile": profile,
        "dataset_format": dataset_format,
        "task_type": task_type,
        "config_sha256": active_cfg.config_sha256,
        "guideline": (
            {"id": guideline_id, "version": guideline_version}
            if guideline_id and guideline_version
            else None
        ),
        "gate_decision": gate_decision,
        "summary": result.summary,
        "errors": [_error_to_dict(e) for e in result.errors],
        "frame_list": frame_list,
        "consistency_stats": _compute_consistency_stats(frames),
        "reviewed_warnings": reviewed,
        "images_dir_warning": images_dir_warning,
    }


@app.get("/api/run-jobs/{job_id}")
def get_run_job(job_id: str) -> dict[str, Any]:
    """Return the state or result of a background QC run."""
    with _RUN_JOB_LOCK:
        job = _RUN_JOB_CACHE.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="QC run job not found or expired.")
    return job


@app.get("/api/session/{session_id}")
def get_session_result(session_id: str) -> dict[str, Any]:
    """Return a cached QC result so the web client can restore it after a page refresh."""
    session = _get_session(session_id)
    frames = session.frames
    frame_list = [
        {
            "frame_id": frame.frame_id,
            "width": frame.width,
            "height": frame.height,
            "annotation_count": len(frame.annotations),
        }
        for frame in frames
    ]
    return {
        "session_id": session.session_id,
        "source_name": session.source_name,
        "profile": session.profile,
        "dataset_format": session.dataset_format,
        "task_type": session.task_type,
        "config_sha256": session.config.config_sha256,
        "guideline": (
            {"id": session.guideline_id, "version": session.guideline_version}
            if session.guideline_id and session.guideline_version
            else None
        ),
        "gate_decision": session.gate_decision,
        "summary": session.result.summary,
        "errors": [_error_to_dict(error) for error in session.result.errors],
        "frame_list": frame_list,
        "consistency_stats": _compute_consistency_stats(frames),
        "reviewed_warnings": session.reviewed_warnings,
        "images_dir_warning": None,
    }


@app.get("/api/overlay/{session_id}")
def get_overlay(
    session_id: str,
    error_index: Optional[int] = None,
    frame_id: Optional[str] = None,
    show_all: bool = True,
    zoom_crop: bool = False,
    show_repair: bool = True,
) -> Response:
    """Render and return a PNG overlay image for a finding or a clean-frame preview."""
    session = _get_session(session_id)

    if error_index is not None:
        if error_index < 0 or error_index >= len(session.result.errors):
            raise HTTPException(status_code=404, detail=f"error_index out of range: {error_index}")
        error_obj = session.result.errors[error_index]
        frame_obj = next((f for f in session.frames if f.frame_id == error_obj.frame_id), None)
        if frame_obj is None:
            raise HTTPException(status_code=404, detail=f"Frame not found: {error_obj.frame_id}")
    else:
        if frame_id is not None:
            frame_obj = next((f for f in session.frames if f.frame_id == frame_id), None)
            if frame_obj is None:
                raise HTTPException(status_code=404, detail=f"Frame not found: {frame_id}")
        elif session.frames:
            frame_obj = session.frames[0]
        else:
            raise HTTPException(status_code=404, detail="No frames available in session.")

        error_obj = ErrorRecord(
            frame_id=frame_obj.frame_id,
            annotation_id="FRAME",
            class_name="",
            error_type="CLEAN",
            severity="WARNING",
            message="",
            location={},
        )

    img_path = Path(frame_obj.image_path) if frame_obj.image_path else None
    rgb = draw_overlay(
        image_path=img_path,
        frame=frame_obj,
        error=error_obj,
        show_all=show_all,
        show_repair=show_repair,
        zoom_crop=zoom_crop,
        color_map_hex=session.config.get_profile(session.profile).get("color_map_hex"),
    )
    ok, encoded = cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to encode overlay PNG.")
    return Response(content=encoded.tobytes(), media_type="image/png")


@app.post("/api/reviewed")
def post_reviewed(body: ReviewedUpdateRequest) -> dict[str, Any]:
    """Persist a WARNING review decision and recompute the session gate."""
    session = _get_session(body.session_id)
    wkey = f"{body.frame_id}|{body.annotation_id}|{body.error_type}"

    with _REVIEWED_LOCK:
        reason = body.reason or "Đã kiểm tra mắt, hợp lệ"
        if get_database_url():
            pool = get_pool()
            reviewed = load_warning_reviews(pool)
            if body.acknowledged:
                reviewed[wkey] = {"reason": reason}
            else:
                reviewed.pop(wkey, None)
            gate_decision, n_errors, n_unrev_warns, n_unrev_frames, warn_ratio = (
                _compute_gate_with_reviewed(session.result, reviewed, session.warn_hold_ratio)
            )
            update_session_gate(
                pool=pool,
                session_id=body.session_id,
                project_slug="default",
                dataset_key="default",
                frame_id=body.frame_id,
                annotation_id=body.annotation_id,
                error_type=body.error_type,
                acknowledged=body.acknowledged,
                reason=reason,
                new_gate_decision=gate_decision,
            )
        else:
            reviewed = _load_initial_reviewed()
            if body.acknowledged:
                reviewed[wkey] = {"reason": reason}
            else:
                reviewed.pop(wkey, None)

            _save_reviewed_file(reviewed)
            gate_decision, n_errors, n_unrev_warns, n_unrev_frames, warn_ratio = (
                _compute_gate_with_reviewed(session.result, reviewed, session.warn_hold_ratio)
            )
        session.gate_decision = gate_decision
        session.reviewed_warnings = dict(reviewed)

    return {
        "gate_decision": gate_decision,
        "error_count": n_errors,
        "unreviewed_warning_count": n_unrev_warns,
        "unreviewed_warning_frames": n_unrev_frames,
        "warn_ratio": warn_ratio,
        "reviewed_warnings": reviewed,
    }


@app.get("/api/export/{session_id}/errors.csv")
def export_errors_csv(session_id: str) -> Response:
    """Download the cached session's QC findings as errors.csv."""
    session = _get_session(session_id)
    csv_bytes, _ = _render_reports_bytes(session.result)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="errors.csv"'},
    )


@app.get("/api/export/{session_id}/errors.json")
def export_errors_json(session_id: str) -> Response:
    """Download the cached session's QC findings as errors.json."""
    session = _get_session(session_id)
    _, json_bytes = _render_reports_bytes(session.result)
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="errors.json"'},
    )


def _ensure_cvat_enabled() -> None:
    if (
        os.environ.get("ORCA_UPLOAD_ONLY", "").strip() == "1"
        and os.environ.get("ORCA_ALLOW_CVAT", "").strip() != "1"
    ):
        raise HTTPException(
            status_code=403,
            detail="CVAT integration is disabled in ORCA_UPLOAD_ONLY mode (set ORCA_ALLOW_CVAT=1 to enable)",
        )


def _resolve_cvat_token(x_cvat_token: Optional[str]) -> Optional[str]:
    token = (x_cvat_token or "").strip()
    if token:
        return token
    env_token = os.environ.get("CVAT_LOCAL_TOKEN", "").strip()
    return env_token or None


def _safe_cvat_frame_target(assets_dir: Path, frame_name: str) -> Path:
    rel_path = Path(frame_name)
    if rel_path.is_absolute() or ".." in rel_path.parts or not rel_path.name:
        raise CVATClientError(f"Unsafe CVAT frame path: {frame_name}")
    assets_resolved = assets_dir.resolve()
    target = (assets_dir / rel_path).resolve()
    if not target.is_relative_to(assets_resolved):
        raise CVATClientError(f"Unsafe CVAT frame path: {frame_name}")
    return target


@app.post("/api/cvat/test")
def post_cvat_test(
    body: CVATConnectionRequest,
    x_cvat_token: Optional[str] = Header(default=None, alias="X-CVAT-Token"),
) -> dict[str, Any]:
    """Verify read-only connectivity to a local CVAT server."""
    _ensure_cvat_enabled()
    token = _resolve_cvat_token(x_cvat_token)
    try:
        with CVATLocalClient(base_url=body.base_url, token=token) as cvat_client:
            info = cvat_client.check_connection()
            normalized_url = cvat_client.base_url
    except CVATForbiddenHostError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CVATAuthError as exc:
        raise HTTPException(
            status_code=401,
            detail="CVAT authentication failed. Verify X-CVAT-Token or CVAT_LOCAL_TOKEN.",
        ) from exc
    except (
        httpx.ConnectError,
        httpx.TimeoutException,
        httpx.RequestError,
        CVATExportTimeoutError,
        CVATClientError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"CVAT server error: {type(exc).__name__}",
        ) from exc

    return {
        "ok": True,
        "cvat_version": info.get("version", ""),
        "base_url": normalized_url,
    }


@app.post("/api/cvat/jobs")
def post_cvat_jobs(
    body: CVATConnectionRequest,
    x_cvat_token: Optional[str] = Header(default=None, alias="X-CVAT-Token"),
) -> dict[str, Any]:
    """List jobs from a local CVAT server (strictly read-only)."""
    _ensure_cvat_enabled()
    token = _resolve_cvat_token(x_cvat_token)
    try:
        with CVATLocalClient(base_url=body.base_url, token=token) as cvat_client:
            jobs = cvat_client.list_jobs(page_size=50)
            normalized_url = cvat_client.base_url
    except CVATForbiddenHostError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CVATAuthError as exc:
        raise HTTPException(
            status_code=401,
            detail="CVAT authentication failed. Verify X-CVAT-Token or CVAT_LOCAL_TOKEN.",
        ) from exc
    except (
        httpx.ConnectError,
        httpx.TimeoutException,
        httpx.RequestError,
        CVATExportTimeoutError,
        CVATClientError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"CVAT server error: {type(exc).__name__}",
        ) from exc

    return {
        "ok": True,
        "base_url": normalized_url,
        "jobs": jobs,
    }


@app.post("/api/cvat/pull")
def post_cvat_pull(
    body: CVATPullRunRequest,
    x_cvat_token: Optional[str] = Header(default=None, alias="X-CVAT-Token"),
) -> dict[str, Any]:
    """Pull job XML and optional frame images from local CVAT (read-only) and run Auto-QC."""
    _ensure_cvat_enabled()
    base_cfg = load_config(CONFIG_PATH)
    if body.profile not in base_cfg.profiles:
        raise HTTPException(status_code=400, detail=f"Unknown profile: {body.profile}")

    token = _resolve_cvat_token(x_cvat_token)
    cvat_assets_dir: Optional[Path] = None

    try:
        with CVATLocalClient(base_url=body.base_url, token=token) as cvat_client:
            normalized_url = cvat_client.base_url
            job_meta = cvat_client.fetch_job_meta(body.job_id)
            xml_bytes = cvat_client.export_job_cvat_xml(body.job_id)
    except CVATForbiddenHostError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CVATAuthError as exc:
        raise HTTPException(
            status_code=401,
            detail="CVAT authentication failed. Verify X-CVAT-Token or CVAT_LOCAL_TOKEN.",
        ) from exc
    except (
        httpx.ConnectError,
        httpx.TimeoutException,
        httpx.RequestError,
        CVATExportTimeoutError,
        CVATClientError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"CVAT server error: {type(exc).__name__}",
        ) from exc

    warn_hold_ratio = float(body.warn_ratio_hold_pct) / 100.0
    active_cfg = _build_override_config(
        base_cfg,
        tol_px=body.tolerance_px,
        min_w=body.min_width_px,
        dup_iou=body.iou_error_threshold,
        warn_hold_ratio=warn_hold_ratio,
    )

    try:
        frames = _parse_frames_from_bytes(
            ann_bytes=xml_bytes,
            cfg=active_cfg,
            profile=body.profile,
            dataset_format="cvat_xml",
            images_dir_str="",
            ins_seg_dir_str="",
        )
    except (ET.ParseError, json.JSONDecodeError, ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CVAT annotation XML: {exc}") from exc

    frames = normalize_frames(frames, active_cfg)
    result = run_qc(
        frames=frames,
        config=active_cfg,
        profile_name=body.profile,
        dataset_format="cvat_xml",
    )

    if body.fetch_images and job_meta.frame_index_by_name:
        error_frame_ids = {e.frame_id for e in result.errors}
        first_frame_ids = {fr.frame_id for fr in frames[:5]}
        fetch_all = len(job_meta.frame_index_by_name) <= 24
        wanted_names = (
            set(job_meta.frame_index_by_name.keys())
            if fetch_all
            else {
                name
                for name in job_meta.frame_index_by_name
                if name in error_frame_ids
                or name in first_frame_ids
                or Path(name).name in error_frame_ids
                or Path(name).name in first_frame_ids
            }
        )
        # Cap eager image downloads on huge jobs to keep pull snappy while covering error frames.
        download_items = [
            (name, idx)
            for name, idx in job_meta.frame_index_by_name.items()
            if name in wanted_names
        ][:60]

        if download_items:
            cvat_assets_dir = Path(tempfile.mkdtemp(prefix="orca-cvat-frames-"))
            try:
                def _download_one(item: tuple[str, int]) -> tuple[str, Path]:
                    f_name, f_idx = item
                    target = _safe_cvat_frame_target(cvat_assets_dir, f_name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with CVATLocalClient(base_url=body.base_url, token=token) as worker_client:
                        img_bytes = worker_client.fetch_frame_image(body.job_id, f_idx)
                    target.write_bytes(img_bytes)
                    return f_name, target

                downloaded_paths: dict[str, Path] = {}
                with ThreadPoolExecutor(max_workers=6) as pool:
                    for f_name, target_path in pool.map(_download_one, download_items):
                        downloaded_paths[f_name] = target_path
                        downloaded_paths[Path(f_name).name] = target_path

                for fr in frames:
                    matched = downloaded_paths.get(fr.frame_id) or downloaded_paths.get(Path(fr.frame_id).name)
                    if matched is not None:
                        fr.image_path = str(matched)
            except CVATForbiddenHostError as exc:
                shutil.rmtree(cvat_assets_dir, ignore_errors=True)
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except CVATAuthError as exc:
                shutil.rmtree(cvat_assets_dir, ignore_errors=True)
                raise HTTPException(
                    status_code=401,
                    detail="CVAT authentication failed. Verify X-CVAT-Token or CVAT_LOCAL_TOKEN.",
                ) from exc
            except (
                httpx.ConnectError,
                httpx.TimeoutException,
                httpx.RequestError,
                CVATExportTimeoutError,
                CVATClientError,
            ) as exc:
                shutil.rmtree(cvat_assets_dir, ignore_errors=True)
                raise HTTPException(
                    status_code=502,
                    detail=f"CVAT server error: {type(exc).__name__}",
                ) from exc

    reviewed = _load_initial_reviewed()
    gate_decision, _, _, _, _ = _compute_gate_with_reviewed(result, reviewed, warn_hold_ratio)

    session_id = uuid.uuid4().hex
    source_name = f"cvat://job/{job_meta.job_id}"
    frame_urls: dict[str, str] = {}
    for fr in frames:
        frame_idx = job_meta.frame_index_by_name.get(fr.frame_id)
        if frame_idx is None:
            frame_idx = job_meta.frame_index_by_name.get(Path(fr.frame_id).name)
        if frame_idx is not None:
            frame_urls[fr.frame_id] = build_cvat_frame_url(
                base_url=normalized_url,
                task_id=job_meta.task_id,
                job_id=job_meta.job_id,
                frame_number=frame_idx,
            )
    cvat_context = {
        "base_url": normalized_url,
        "task_id": job_meta.task_id,
        "job_id": job_meta.job_id,
        "frame_urls": frame_urls,
    }
    _store_session(
        CachedSession(
            session_id=session_id,
            profile=body.profile,
            dataset_format="cvat_xml",
            config=active_cfg,
            warn_hold_ratio=warn_hold_ratio,
            frames=frames,
            result=result,
            gate_decision=gate_decision,
            reviewed_warnings=dict(reviewed),
            assets_dir=cvat_assets_dir,
            source_name=source_name,
            cvat_context=cvat_context,
        )
    )

    frame_list = [
        {
            "frame_id": f.frame_id,
            "width": f.width,
            "height": f.height,
            "annotation_count": len(f.annotations),
        }
        for f in frames
    ]

    return {
        "session_id": session_id,
        "source_name": source_name,
        "profile": body.profile,
        "dataset_format": "cvat_xml",
        "config_sha256": active_cfg.config_sha256,
        "gate_decision": gate_decision,
        "summary": result.summary,
        "errors": [_error_to_dict(e) for e in result.errors],
        "frame_list": frame_list,
        "consistency_stats": _compute_consistency_stats(frames),
        "reviewed_warnings": reviewed,
        "images_dir_warning": None,
        "cvat_context": {
            "base_url": normalized_url,
            "task_id": job_meta.task_id,
            "job_id": job_meta.job_id,
            "frame_urls": frame_urls,
        },
    }


@app.post("/api/cases")
def open_case(body: OpenCaseRequest) -> dict[str, Any]:
    store = _get_ruling_store()
    try:
        record = store.open_case(
            frame_id=body.frame_id,
            annotation_id=body.annotation_id,
            error_type=body.error_type,
            class_name=body.class_name,
            lane=body.lane,
            question=body.question,
            actor=body.actor,
            role=body.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"case": record.to_dict()}


@app.get("/api/cases")
def list_cases(status: Optional[str] = None) -> dict[str, Any]:
    store = _get_ruling_store()
    cases = store.list_cases(status=status)
    return {"cases": [c.to_dict() for c in cases]}


@app.post("/api/cases/{case_id}/ruling")
def submit_ruling(case_id: str, body: RecordRulingRequest) -> dict[str, Any]:
    store = _get_ruling_store()
    try:
        record = store.record_ruling(
            case_id=case_id,
            decision=body.decision,
            answer=body.answer,
            actor=body.actor,
            role=body.role,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CaseRulingConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown case: {case_id}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"case": record.to_dict()}


@app.get("/api/precedents")
def get_precedents(error_type: str = "", class_name: str = "", limit: int = 3) -> dict[str, Any]:
    store = _get_ruling_store()
    precedents = store.find_precedents(error_type=error_type, class_name=class_name, limit=limit)
    return {"precedents": [p.to_dict() for p in precedents]}


@app.post("/api/cases/{case_id}/messages")
def post_case_message(case_id: str, body: CaseMessageRequest) -> dict[str, Any]:
    store = _get_ruling_store()
    try:
        message = add_case_message(
            store,
            case_id,
            actor=body.actor,
            role=body.role,
            text=body.text,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown case: {case_id}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"message": message}


@app.get("/api/cases/{case_id}/messages")
def get_case_messages(case_id: str) -> dict[str, Any]:
    store = _get_ruling_store()
    try:
        case = store.get_case(case_id)
        messages = list_case_messages(store, case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown case: {case_id}") from exc
    return {
        "case_id": case_id,
        "card": build_case_card(case),
        "messages": messages,
    }


@app.get("/api/process-metrics")
def get_process_metrics() -> dict[str, Any]:
    store = _get_ruling_store()
    if hasattr(store, "compute_metrics"):
        return store.compute_metrics()
    return compute_process_metrics(store.list_cases())


@app.get("/api/hermes/status")
def hermes_status() -> dict[str, Any]:
    """Return read-only Hermes Copilot LLM availability and mode."""
    return get_hermes_status()


@app.post("/api/hermes/draft-ruling")
def hermes_draft_ruling(body: HermesCaseRequest) -> dict[str, Any]:
    """Draft a suggested Lead ruling (decision + rationale) without mutating any case."""
    store = _get_ruling_store()
    try:
        case = store.get_case(body.case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown case: {body.case_id}") from exc
    case_dict = case.to_dict()
    messages = list_case_messages(store, body.case_id)
    precedents = [
        p.to_dict()
        for p in store.find_precedents(
            error_type=case_dict.get("error_type", ""),
            class_name=case_dict.get("class_name", ""),
            limit=3,
        )
    ]
    return draft_lead_ruling(case_dict, messages, precedents, lang=body.lang)


@app.post("/api/hermes/coach-fix")
def hermes_coach_fix(body: HermesCaseRequest) -> dict[str, Any]:
    """Generate Read-Only CVAT fix steps and a polished CVAT issue note for Annotators."""
    store = _get_ruling_store()
    try:
        case = store.get_case(body.case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown case: {body.case_id}") from exc
    case_dict = case.to_dict()
    messages = list_case_messages(store, body.case_id)
    precedents = [
        p.to_dict()
        for p in store.find_precedents(
            error_type=case_dict.get("error_type", ""),
            class_name=case_dict.get("class_name", ""),
            limit=3,
        )
    ]
    return coach_annotation_fix(case_dict, messages, precedents, lang=body.lang)


if __name__ == "__main__":
    uvicorn.run("app.orca_server:app", host="127.0.0.1", port=8000, reload=False)
