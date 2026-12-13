"""PostgreSQL persistence for QC run sessions, frames, findings, and asset blobs."""

from __future__ import annotations

import base64
import hashlib
import math
import shutil
import tempfile
import zlib
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable, Optional

import numpy as np
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.db.pool import ensure_dataset, ensure_default_project
from app.db.reviews import upsert_warning_review
from qc_engine.config import QCConfig
from qc_engine.engine import QCRunResult
from qc_engine.models import (
    AnnotationRecord,
    BBox,
    ErrorRecord,
    FrameRecord,
    MaskGeometry,
    PolygonGeometry,
)
from qc_engine.triage import classify_lane, load_triage_rules

if TYPE_CHECKING:
    from app.orca_server import CachedSession

ANNOTATION_SCHEMA_VERSION = 1
_DEFAULT_TRIAGE_PATH = Path(__file__).resolve().parents[2] / "configs" / "triage.yaml"


def _json_safe(value: Any) -> Any:
    """Recursively convert non-finite floats and numpy scalars for strict PostgreSQL jsonb."""
    if isinstance(value, (float, np.floating)):
        fval = float(value)
        return fval if math.isfinite(fval) else {"__nonfinite__": str(fval)}
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _json_restore(value: Any) -> Any:
    """Restore tagged non-finite float sentinels from PostgreSQL jsonb."""
    if isinstance(value, dict):
        if len(value) == 1 and "__nonfinite__" in value:
            return float(value["__nonfinite__"])
        return {k: _json_restore(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_restore(item) for item in value]
    return value


def serialize_annotation(ann: AnnotationRecord) -> dict[str, Any]:
    """Serialize an AnnotationRecord to a versioned JSON-compatible dict."""
    bbox_data = (
        {
            "x_min": float(ann.bbox.x_min),
            "y_min": float(ann.bbox.y_min),
            "x_max": float(ann.bbox.x_max),
            "y_max": float(ann.bbox.y_max),
        }
        if ann.bbox is not None
        else None
    )
    polygons_data = [
        {
            "exterior": [[float(x), float(y)] for x, y in poly.exterior],
            "holes": [[[float(x), float(y)] for x, y in hole] for hole in poly.holes],
            "closed": bool(poly.closed),
            "has_bezier": bool(poly.has_bezier),
        }
        for poly in ann.polygons
    ]
    mask_data: Optional[dict[str, Any]] = None
    if ann.mask is not None:
        mask_b64: Optional[str] = None
        mask_shape: Optional[list[int]] = None
        mask_dtype: Optional[str] = None
        if ann.mask.mask is not None:
            arr = np.ascontiguousarray(ann.mask.mask)
            mask_b64 = base64.b64encode(zlib.compress(arr.tobytes())).decode("ascii")
            mask_shape = [int(dim) for dim in arr.shape]
            mask_dtype = str(arr.dtype)
        mask_data = {
            "origin_xy": [int(ann.mask.origin_xy[0]), int(ann.mask.origin_xy[1])],
            "full_size_wh": [int(ann.mask.full_size_wh[0]), int(ann.mask.full_size_wh[1])],
            "mask_b64_zlib": mask_b64,
            "mask_shape": mask_shape,
            "mask_dtype": mask_dtype,
        }

    return {
        "schema_version": ANNOTATION_SCHEMA_VERSION,
        "frame_id": ann.frame_id,
        "annotation_id": ann.annotation_id,
        "class_name": ann.class_name,
        "shape_type": ann.shape_type,
        "bbox": bbox_data,
        "polygons": polygons_data,
        "mask": mask_data,
        "attributes": dict(ann.attributes),
        "track_id": ann.track_id,
        "group_id": ann.group_id,
        "z_order": ann.z_order,
        "color_hex": ann.color_hex,
        "source_format": ann.source_format,
        "canonical_class_name": ann.canonical_class_name,
    }


def deserialize_annotation(data: dict[str, Any]) -> AnnotationRecord:
    """Reconstruct an AnnotationRecord from a versioned JSON dict."""
    version = data.get("schema_version", ANNOTATION_SCHEMA_VERSION)
    if version != ANNOTATION_SCHEMA_VERSION:
        raise ValueError(f"Unsupported annotation schema_version: {version!r}")

    raw_bbox = data.get("bbox")
    bbox = (
        BBox(
            x_min=float(raw_bbox["x_min"]),
            y_min=float(raw_bbox["y_min"]),
            x_max=float(raw_bbox["x_max"]),
            y_max=float(raw_bbox["y_max"]),
        )
        if raw_bbox is not None
        else None
    )
    polygons = [
        PolygonGeometry(
            exterior=[(float(pt[0]), float(pt[1])) for pt in poly.get("exterior", [])],
            holes=[
                [(float(pt[0]), float(pt[1])) for pt in hole]
                for hole in poly.get("holes", [])
            ],
            closed=bool(poly.get("closed", True)),
            has_bezier=bool(poly.get("has_bezier", False)),
        )
        for poly in data.get("polygons", [])
    ]
    raw_mask = data.get("mask")
    mask: Optional[MaskGeometry] = None
    if raw_mask is not None:
        arr: Optional[np.ndarray] = None
        if raw_mask.get("mask_b64_zlib") is not None:
            raw_bytes = zlib.decompress(base64.b64decode(raw_mask["mask_b64_zlib"]))
            dtype = np.dtype(raw_mask["mask_dtype"])
            shape = tuple(int(dim) for dim in raw_mask["mask_shape"])
            arr = np.frombuffer(raw_bytes, dtype=dtype).reshape(shape).copy()
        origin = raw_mask.get("origin_xy", [0, 0])
        full_wh = raw_mask.get("full_size_wh", [0, 0])
        mask = MaskGeometry(
            mask=arr,
            origin_xy=(int(origin[0]), int(origin[1])),
            full_size_wh=(int(full_wh[0]), int(full_wh[1])),
        )

    return AnnotationRecord(
        frame_id=str(data["frame_id"]),
        annotation_id=str(data["annotation_id"]),
        class_name=str(data["class_name"]),
        shape_type=data["shape_type"],
        bbox=bbox,
        polygons=polygons,
        mask=mask,
        attributes=dict(data.get("attributes") or {}),
        track_id=data.get("track_id"),
        group_id=data.get("group_id"),
        z_order=data.get("z_order"),
        color_hex=data.get("color_hex"),
        source_format=str(data.get("source_format", "cvat_xml")),
        canonical_class_name=data.get("canonical_class_name"),
    )


def _config_from_snapshot(raw_snapshot: dict[str, Any], config_sha256: str) -> QCConfig:
    raw = dict(raw_snapshot)
    raw_aliases = raw.get("class_alias_map") or {}
    return QCConfig(
        raw=raw,
        config_sha256=config_sha256,
        dataset=dict(raw.get("dataset") or {}),
        gate=dict(raw.get("gate") or {}),
        class_alias_map={str(k): str(v) for k, v in raw_aliases.items()},
        profiles=dict(raw.get("profiles") or {}),
        rules=dict(raw.get("rules") or {}),
    )


def _gate_exit_code(gate_decision: str) -> int:
    if gate_decision == "REWORK":
        return 20
    if gate_decision == "HOLD":
        return 10
    return 0


def _execute_many(conn: Any, query: str, rows: list[tuple[Any, ...]]) -> None:
    """Send repeated row inserts through one cursor so psycopg can pipeline them."""
    if not rows:
        return
    with conn.cursor() as cursor:
        cursor.executemany(query, rows)


def save_session(
    pool: ConnectionPool,
    session: CachedSession,
    project_slug: str = "default",
    dataset_key: str = "default",
    consistency_stats: Optional[dict[str, Any]] = None,
    cvat_context: Optional[dict[str, Any]] = None,
) -> None:
    """Persist a QC session, its frames, findings, and deduplicated blobs atomically."""
    triage_rules = load_triage_rules(_DEFAULT_TRIAGE_PATH)
    effective_cvat_context = (
        cvat_context if cvat_context is not None else getattr(session, "cvat_context", None)
    )

    with pool.connection() as conn:
        with conn.transaction():
            project_id = ensure_default_project(conn, slug=project_slug)
            dataset_id = ensure_dataset(
                conn,
                project_id=project_id,
                external_key=dataset_key,
                source_type="local",
                name=dataset_key,
            )

            conn.execute(
                "INSERT INTO qc_runs ("
                "  session_id, project_id, dataset_id, source_name, profile, "
                "  dataset_format, warn_hold_ratio, gate_decision, config_sha256, "
                "  config_snapshot, summary, consistency_stats, guideline_id, "
                "  guideline_version, cvat_context, published"
                ") VALUES ("
                "  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, false"
                ")",
                (
                    session.session_id,
                    project_id,
                    dataset_id,
                    session.source_name,
                    session.profile,
                    session.dataset_format,
                    float(session.warn_hold_ratio),
                    session.gate_decision,
                    session.config.config_sha256,
                    Jsonb(_json_safe(session.config.raw)),
                    Jsonb(_json_safe(session.result.summary)),
                    Jsonb(_json_safe(consistency_stats or {})),
                    session.guideline_id,
                    session.guideline_version,
                    Jsonb(_json_safe(effective_cvat_context))
                    if effective_cvat_context is not None
                    else None,
                ),
            )

            asset_blob_rows: list[tuple[str, int, bytes]] = []
            frame_rows: list[tuple[Any, ...]] = []
            seen_shas: set[str] = set()
            for frame_idx, frame in enumerate(session.frames):
                asset_sha256: Optional[str] = None
                if frame.image_path:
                    img_path = Path(frame.image_path)
                    if img_path.is_file():
                        payload = img_path.read_bytes()
                        asset_sha256 = hashlib.sha256(payload).hexdigest()
                        if asset_sha256 not in seen_shas:
                            asset_blob_rows.append((asset_sha256, len(payload), payload))
                            seen_shas.add(asset_sha256)

                actual_wh = (
                    [int(frame.actual_size_wh[0]), int(frame.actual_size_wh[1])]
                    if frame.actual_size_wh is not None
                    else None
                )
                serialized_anns = [serialize_annotation(ann) for ann in frame.annotations]
                frame_rows.append(
                    (
                        project_id,
                        session.session_id,
                        frame_idx,
                        frame.frame_id,
                        int(frame.width),
                        int(frame.height),
                        Jsonb(_json_safe(frame.frame_attributes)),
                        frame.image_load_error,
                        Jsonb(actual_wh) if actual_wh is not None else None,
                        asset_sha256,
                        Jsonb(_json_safe(serialized_anns)),
                    ),
                )

            _execute_many(
                conn,
                "INSERT INTO asset_blobs (sha256, size_bytes, payload) "
                "VALUES (%s, %s, %s) ON CONFLICT (sha256) DO NOTHING",
                asset_blob_rows,
            )
            _execute_many(
                conn,
                "INSERT INTO qc_frames ("
                "  project_id, session_id, frame_idx, frame_id, width, height, "
                "  frame_attributes, image_load_error, actual_size_wh, asset_sha256, annotations"
                ") VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                frame_rows,
            )

            finding_rows: list[tuple[Any, ...]] = []
            for finding_idx, err in enumerate(session.result.errors):
                lane = classify_lane(err, triage_rules)
                finding_rows.append(
                    (
                        project_id,
                        session.session_id,
                        finding_idx,
                        err.frame_id,
                        err.annotation_id,
                        err.related_annotation_id,
                        err.class_name,
                        err.error_type,
                        err.severity,
                        err.qc_category,
                        err.cvat_issue_type,
                        lane,
                        err.guideline_ref,
                        err.message,
                        Jsonb(_json_safe(err.location)),
                        Jsonb(_json_safe(err.metrics)),
                    ),
                )

            _execute_many(
                conn,
                "INSERT INTO qc_findings ("
                "  project_id, session_id, finding_idx, frame_id, annotation_id, "
                "  related_annotation_id, class_name, error_type, severity, qc_category, "
                "  cvat_issue_type, lane, guideline_ref, message, location, metrics"
                ") VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                finding_rows,
            )

            conn.execute(
                "UPDATE qc_runs SET published = true WHERE project_id = %s AND session_id = %s",
                (project_id, session.session_id),
            )


def _materialize_frames(
    frame_rows: Iterable[tuple[Any, ...]], session_id: str
) -> tuple[list[FrameRecord], Optional[Path]]:
    assets_dir: Optional[Path] = None
    frames: list[FrameRecord] = []
    try:
        for (
            frame_idx,
            frame_id,
            width,
            height,
            frame_attributes,
            image_load_error,
            actual_size_wh,
            raw_annotations,
            blob_payload,
        ) in frame_rows:
            image_path_str: Optional[str] = None
            if blob_payload is not None:
                if assets_dir is None:
                    assets_dir = Path(tempfile.mkdtemp(prefix=f"orca_session_{session_id[:12]}_"))
                safe_name = Path(frame_id).name or f"frame_{frame_idx}.bin"
                target_path = assets_dir / f"{frame_idx:06d}_{safe_name}"
                target_path.write_bytes(blob_payload)
                image_path_str = str(target_path)

            actual_wh_tuple: Optional[tuple[int, int]] = None
            if actual_size_wh is not None and len(actual_size_wh) == 2:
                actual_wh_tuple = (int(actual_size_wh[0]), int(actual_size_wh[1]))

            frames.append(
                FrameRecord(
                    frame_id=frame_id,
                    image_path=image_path_str,
                    width=int(width),
                    height=int(height),
                    frame_attributes=dict(_json_restore(frame_attributes) or {}),
                    annotations=[deserialize_annotation(_json_restore(ann)) for ann in (raw_annotations or [])],
                    image_load_error=image_load_error,
                    actual_size_wh=actual_wh_tuple,
                )
            )
    except Exception:
        if assets_dir is not None:
            shutil.rmtree(assets_dir, ignore_errors=True)
        raise
    return frames, assets_dir


def load_session(
    pool: ConnectionPool,
    session_id: str,
    project_slug: str = "default",
) -> Optional[CachedSession]:
    """Load a published QC session from PostgreSQL and materialize frame blobs if present."""
    from app.orca_server import CachedSession

    with pool.connection() as conn:
        run_row = conn.execute(
            "SELECT r.project_id, r.dataset_id, r.source_name, r.profile, r.dataset_format, "
            "       r.warn_hold_ratio, r.gate_decision, r.config_sha256, r.config_snapshot, "
            "       r.summary, r.guideline_id, r.guideline_version, r.cvat_context "
            "FROM qc_runs r "
            "JOIN projects p ON p.id = r.project_id "
            "WHERE p.slug = %s AND r.session_id = %s AND r.published = true",
            (project_slug, session_id),
        ).fetchone()
        if run_row is None:
            return None

        (
            project_id,
            dataset_id,
            source_name,
            profile,
            dataset_format,
            warn_hold_ratio,
            gate_decision,
            config_sha256,
            config_snapshot,
            summary,
            guideline_id,
            guideline_version,
            cvat_context,
        ) = run_row

        finding_rows = conn.execute(
            "SELECT frame_id, annotation_id, related_annotation_id, class_name, "
            "       error_type, severity, qc_category, cvat_issue_type, "
            "       guideline_ref, message, location, metrics "
            "FROM qc_findings "
            "WHERE project_id = %s AND session_id = %s "
            "ORDER BY finding_idx ASC",
            (project_id, session_id),
        ).fetchall()

        review_rows = conn.execute(
            "SELECT frame_id, annotation_id, error_type, reason "
            "FROM warning_reviews "
            "WHERE project_id = %s AND dataset_id = %s",
            (project_id, dataset_id),
        ).fetchall()

        with conn.cursor(name="qc_session_frames") as frame_rows:
            frame_rows.itersize = 8
            frame_rows.execute(
                "SELECT f.frame_idx, f.frame_id, f.width, f.height, f.frame_attributes, "
                "       f.image_load_error, f.actual_size_wh, f.annotations, b.payload "
                "FROM qc_frames f "
                "LEFT JOIN asset_blobs b ON b.sha256 = f.asset_sha256 "
                "WHERE f.project_id = %s AND f.session_id = %s "
                "ORDER BY f.frame_idx ASC",
                (project_id, session_id),
            )
            frames, assets_dir = _materialize_frames(frame_rows, session_id)

    errors = [
        ErrorRecord(
            frame_id=row[0],
            annotation_id=row[1],
            related_annotation_id=row[2],
            class_name=row[3],
            error_type=row[4],
            severity=row[5],
            qc_category=row[6],
            cvat_issue_type=row[7],
            guideline_ref=row[8],
            message=row[9],
            location=dict(_json_restore(row[10]) or {}),
            metrics=dict(_json_restore(row[11]) or {}),
        )
        for row in finding_rows
    ]

    reviewed_warnings = {
        f"{frame_id}|{annotation_id}|{error_type}": {"reason": reason}
        for frame_id, annotation_id, error_type, reason in review_rows
    }
    config = _config_from_snapshot(_json_restore(config_snapshot), config_sha256)
    summary_dict = dict(_json_restore(summary) or {})
    raw_gate = str(summary_dict.get("gate_decision", gate_decision))
    result = QCRunResult(
        profile=profile,
        dataset_format=dataset_format,
        config_sha256=config_sha256,
        summary=summary_dict,
        errors=errors,
        gate_decision=raw_gate,  # type: ignore[arg-type]
        exit_code=_gate_exit_code(raw_gate),
    )

    session = CachedSession(
        session_id=session_id,
        profile=profile,
        dataset_format=dataset_format,
        config=config,
        warn_hold_ratio=float(warn_hold_ratio),
        frames=frames,
        result=result,
        gate_decision=gate_decision,
        reviewed_warnings=reviewed_warnings,
        assets_dir=assets_dir,
        source_name=source_name,
        guideline_id=guideline_id,
        guideline_version=guideline_version,
    )
    if cvat_context is not None:
        session.cvat_context = dict(cvat_context)  # type: ignore[attr-defined]
    return session


def update_session_gate(
    pool: ConnectionPool,
    session_id: str,
    project_slug: str,
    dataset_key: str,
    frame_id: str,
    annotation_id: str,
    error_type: str,
    acknowledged: bool,
    reason: str,
    new_gate_decision: str,
) -> None:
    """Update warning_reviews and qc_runs.gate_decision in a single transaction."""
    with pool.connection() as conn:
        with conn.transaction():
            project_id = ensure_default_project(conn, slug=project_slug)
            dataset_id = ensure_dataset(
                conn,
                project_id=project_id,
                external_key=dataset_key,
                source_type="local",
                name=dataset_key,
            )
            upsert_warning_review(
                conn=conn,
                project_id=project_id,
                dataset_id=dataset_id,
                frame_id=frame_id,
                annotation_id=annotation_id,
                error_type=error_type,
                acknowledged=acknowledged,
                reason=reason,
            )
            conn.execute(
                "UPDATE qc_runs SET gate_decision = %s "
                "WHERE project_id = %s AND session_id = %s",
                (new_gate_decision, project_id, session_id),
            )
