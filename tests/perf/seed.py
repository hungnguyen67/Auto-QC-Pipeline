"""Deterministic PostgreSQL benchmark seeder for T022 performance testing."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np
import psycopg

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from app.db.sessions import serialize_annotation  # noqa: E402
from qc_engine.config import load_config  # noqa: E402
from qc_engine.models import AnnotationRecord, BBox  # noqa: E402

ERROR_TYPES = ["BBOX_TINY", "BBOX_OOB", "CLASS_DRIFT", "OCCLUSION_MISSING", "DUPLICATE_BOX"]
CLASS_NAMES = ["car", "pedestrian", "cyclist", "truck", "traffic_sign"]
LANES = ["ASK_LEAD", "ASK_MODELING", "AUTO_FIX"]
VI_NOTES = [
    "Xe bị che khuất một phần ở góc khung hình, đề nghị kiểm tra lại nhãn.",
    "Biển báo nhỏ hơn ngưỡng 8px nhưng vẫn nhận diện được chữ.",
    "Người đi bộ đứng sát lề đường, cần xác nhận theo guideline v2.",
    "Khung bao hơi lệch sang phải khoảng 2px so với mép xe.",
]


def _make_jpeg_blob(seed_val: int, width: int = 640, height: int = 360) -> tuple[str, int, bytes]:
    rng = np.random.default_rng(seed_val)
    img = rng.integers(40, 200, size=(height, width, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
    if not ok:
        raise RuntimeError("Failed to encode synthetic JPEG blob")
    payload = buf.tobytes()
    sha = hashlib.sha256(payload).hexdigest()
    return sha, len(payload), payload


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Seed PostgreSQL with synthetic T022 benchmark data."
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL") or os.environ.get("TEST_DATABASE_URL") or "",
        help="PostgreSQL connection URL.",
    )
    parser.add_argument(
        "--confirm-benchmark",
        action="store_true",
        help="Required safety flag confirming this database may be truncated and seeded.",
    )
    parser.add_argument("--seed", type=int, default=42, help="PRNG seed (default: 42).")
    parser.add_argument("--projects", type=int, default=10, help="Benchmark project count.")
    parser.add_argument("--findings", type=int, default=100000, help="Total qc_findings rows.")
    parser.add_argument("--cases", type=int, default=10000, help="Total cases rows.")
    parser.add_argument("--messages", type=int, default=100000, help="Total MESSAGE events.")
    return parser.parse_args(argv)


def seed_database(
    *,
    database_url: str,
    seed: int = 42,
    projects: int = 10,
    findings: int = 100000,
    cases: int = 10000,
    messages: int = 100000,
) -> dict[str, int]:
    """Truncate and deterministically seed benchmark projects plus uat-clean."""
    if projects < 1:
        raise ValueError("--projects must be >= 1")

    rng = random.Random(seed)
    base_time = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    cfg = load_config(ROOT / "configs" / "qc_config.yaml")
    cfg_snapshot = json.dumps(cfg.raw, ensure_ascii=False)
    cfg_sha = cfg.config_sha256

    project_slugs = ["default"] + [f"proj-{idx:02d}" for idx in range(1, projects)]
    all_slugs = project_slugs + ["uat-clean"]

    blobs = [_make_jpeg_blob(seed + idx) for idx in range(5)]

    def _frame_annotations_json(frame_name: str) -> str:
        ann = AnnotationRecord(
            frame_id=frame_name,
            annotation_id="ann_0",
            class_name="car",
            shape_type="bbox",
            bbox=BBox(100.0, 120.0, 148.0, 152.0),
            attributes={"occluded": False, "truncated": False},
        )
        return json.dumps([serialize_annotation(ann)], ensure_ascii=False)

    with psycopg.connect(database_url, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE projects, asset_blobs RESTART IDENTITY CASCADE;")

            for sha, size_bytes, payload in blobs:
                cur.execute(
                    "INSERT INTO asset_blobs (sha256, size_bytes, payload) "
                    "VALUES (%s, %s, %s) ON CONFLICT (sha256) DO NOTHING",
                    (sha, size_bytes, payload),
                )

            project_rows: list[tuple[uuid.UUID, uuid.UUID, str]] = []
            for slug in all_slugs:
                pid = uuid.uuid5(uuid.NAMESPACE_DNS, f"t022.bench.project.{slug}.{seed}")
                did = uuid.uuid5(uuid.NAMESPACE_DNS, f"t022.bench.dataset.{slug}.{seed}")
                cur.execute(
                    "INSERT INTO projects (id, slug, name) VALUES (%s, %s, %s)",
                    (pid, slug, f"Benchmark {slug}"),
                )
                cur.execute(
                    "INSERT INTO datasets (id, project_id, external_key, source_type, name) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (did, pid, "default", "benchmark", f"Dataset {slug}"),
                )
                if slug != "uat-clean":
                    project_rows.append((pid, did, slug))

            # Seed 1 published qc_run + 10 qc_frames per benchmark project
            frames_per_project = 10
            for p_idx, (pid, did, slug) in enumerate(project_rows):
                session_id = f"bench-{slug}"
                proj_findings = (findings // len(project_rows)) + (1 if p_idx < (findings % len(project_rows)) else 0)
                err_count = sum(1 for k in range(proj_findings) if k % 5 == 0)
                warn_count = proj_findings - err_count
                summary_json = json.dumps(
                    {
                        "total_frames": frames_per_project,
                        "total_annotations": frames_per_project * 5,
                        "total_findings": proj_findings,
                        "error_count": err_count,
                        "warning_count": warn_count,
                        "unreviewed_warning_count": warn_count,
                        "gate_decision": "REWORK",
                    }
                )
                cur.execute(
                    "INSERT INTO qc_runs ("
                    "session_id, project_id, dataset_id, source_name, profile, dataset_format, "
                    "warn_hold_ratio, gate_decision, config_sha256, config_snapshot, summary, "
                    "consistency_stats, published"
                    ") VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, true)",
                    (
                        session_id,
                        pid,
                        did,
                        f"{slug}.zip",
                        "cvat_bbox_polygon_polyline",
                        "cvat_xml",
                        0.10,
                        "REWORK",
                        cfg_sha,
                        cfg_snapshot,
                        summary_json,
                        json.dumps([]),
                    ),
                )
                with cur.copy(
                    "COPY qc_frames (project_id, session_id, frame_idx, frame_id, width, height, "
                    "frame_attributes, asset_sha256, annotations) FROM STDIN"
                ) as copy:
                    for f_idx in range(frames_per_project):
                        blob_sha = blobs[(p_idx + f_idx) % len(blobs)][0]
                        frame_name = f"frame_{f_idx:05d}.jpg"
                        copy.write_row(
                            (
                                pid,
                                session_id,
                                f_idx,
                                frame_name,
                                640,
                                360,
                                "{}",
                                blob_sha,
                                _frame_annotations_json(frame_name),
                            )
                        )

            # Seed qc_findings using COPY
            n_proj = len(project_rows)
            with cur.copy(
                "COPY qc_findings (project_id, session_id, finding_idx, frame_id, annotation_id, "
                "class_name, error_type, severity, qc_category, lane, message, location, metrics) "
                "FROM STDIN"
            ) as copy:
                per_proj_idx = [0] * n_proj
                loc_json = json.dumps({"bbox": [100.0, 120.0, 148.0, 152.0]})
                met_json = json.dumps({"width_px": 6.0})
                for i in range(findings):
                    p_idx = i % n_proj
                    pid, _, slug = project_rows[p_idx]
                    f_idx = per_proj_idx[p_idx]
                    per_proj_idx[p_idx] += 1
                    frame_num = f_idx % frames_per_project
                    copy.write_row(
                        (
                            pid,
                            f"bench-{slug}",
                            f_idx,
                            f"frame_{frame_num:05d}.jpg",
                            f"ann_{f_idx}",
                            CLASS_NAMES[i % len(CLASS_NAMES)],
                            ERROR_TYPES[i % len(ERROR_TYPES)],
                            "WARNING" if i % 5 else "ERROR",
                            "geometry",
                            LANES[i % len(LANES)],
                            f"Synthetic finding {i}",
                            loc_json,
                            met_json,
                        )
                    )

            # Seed cases using COPY
            case_refs: list[tuple[uuid.UUID, uuid.UUID, str, str, datetime, bool]] = []
            answered_by_key: dict[tuple[int, str, str], list[uuid.UUID]] = {}
            precedent_links: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]] = []

            with cur.copy(
                "COPY cases (id, project_id, dataset_id, case_code, error_type, class_name, "
                "frame_id, annotation_id, lane, status, question, decision, answer, "
                "created_at, ruled_at) FROM STDIN"
            ) as copy:
                for i in range(cases):
                    p_idx = i % n_proj
                    pid, did, _ = project_rows[p_idx]
                    cid = uuid.uuid5(uuid.NAMESPACE_DNS, f"t022.bench.case.{seed}.{i}")
                    err_type = ERROR_TYPES[i % len(ERROR_TYPES)]
                    cls_name = CLASS_NAMES[(i // len(ERROR_TYPES)) % len(CLASS_NAMES)]
                    lane = LANES[i % len(LANES)]
                    is_answered = ((i // n_proj) % 10) < 7  # 70% ANSWERED, 30% OPEN per project
                    status = "ANSWERED" if is_answered else "OPEN"
                    decision = "VALID" if is_answered else None
                    answer = "Theo guideline v2: giữ nhãn." if is_answered else ""
                    created_at = base_time + timedelta(seconds=i * 3)
                    ruled_at = (created_at + timedelta(minutes=12)) if is_answered else None
                    case_code = f"CASE-BENCH-{i:06d}"

                    copy.write_row(
                        (
                            cid,
                            pid,
                            did,
                            case_code,
                            err_type,
                            cls_name,
                            f"frame_{i:06d}.jpg",
                            f"ann_{i}",
                            lane,
                            status,
                            f"Cần xác nhận trường hợp {err_type} cho {cls_name}?",
                            decision,
                            answer,
                            created_at,
                            ruled_at,
                        )
                    )
                    case_refs.append((pid, cid, case_code, lane, created_at, is_answered))
                    key = (p_idx, err_type, cls_name)
                    existing_precs = answered_by_key.get(key, [])
                    for prev_cid in existing_precs[-2:]:
                        precedent_links.append((pid, cid, prev_cid))
                    if is_answered:
                        answered_by_key.setdefault(key, []).append(cid)

            if precedent_links:
                with cur.copy(
                    "COPY case_precedents (project_id, case_id, precedent_case_id) FROM STDIN"
                ) as copy:
                    for row in precedent_links:
                        copy.write_row(row)

            # Seed case_events: OPEN + RULE events plus --messages MESSAGE events
            with cur.copy(
                "COPY case_events (project_id, case_id, ts, actor, role, action, note) FROM STDIN"
            ) as copy:
                for pid, cid, _, _, created_at, is_answered in case_refs:
                    copy.write_row((pid, cid, created_at, "Minh", "Annotator", "OPEN", "Opened"))
                    if is_answered:
                        copy.write_row(
                            (
                                pid,
                                cid,
                                created_at + timedelta(minutes=12),
                                "Hưng",
                                "Lead",
                                "RULING",
                                "VALID: Theo guideline v2",
                            )
                        )
                if case_refs:
                    for m_idx in range(messages):
                        pid, cid, _, _, created_at, _ = case_refs[m_idx % len(case_refs)]
                        note = VI_NOTES[m_idx % len(VI_NOTES)]
                        ts = created_at + timedelta(seconds=30 + (m_idx % 600))
                        actor = "Lan" if m_idx % 2 == 0 else "Minh"
                        role = "QC" if m_idx % 2 == 0 else "Annotator"
                        copy.write_row((pid, cid, ts, actor, role, "MESSAGE", note))

            cur.execute("ANALYZE;")

            counts: dict[str, int] = {}
            for table in (
                "projects",
                "datasets",
                "asset_blobs",
                "qc_runs",
                "qc_frames",
                "qc_findings",
                "cases",
                "case_events",
                "case_precedents",
            ):
                counts[table] = int(cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            counts["asset_blobs_bytes"] = int(
                cur.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM asset_blobs").fetchone()[0]
            )
            counts["rng_check"] = rng.randint(1, 1000)

        conn.commit()
    return counts


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if not args.confirm_benchmark:
        print(
            "Refusing to run without --confirm-benchmark (safety guard against non-benchmark DBs).",
            file=sys.stderr,
        )
        return 2
    if not args.database_url:
        print("Missing --database-url (or DATABASE_URL / TEST_DATABASE_URL).", file=sys.stderr)
        return 2

    counts = seed_database(
        database_url=args.database_url,
        seed=args.seed,
        projects=args.projects,
        findings=args.findings,
        cases=args.cases,
        messages=args.messages,
    )
    print("Benchmark seed complete:")
    for key, val in counts.items():
        if key != "rng_check":
            print(f"  {key}: {val}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
