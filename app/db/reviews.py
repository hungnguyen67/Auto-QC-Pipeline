"""PostgreSQL persistence for dataset-scoped warning sign-off reviews."""

from __future__ import annotations

import uuid

import psycopg
from psycopg_pool import ConnectionPool


def load_warning_reviews(
    pool: ConnectionPool,
    project_slug: str = "default",
    dataset_key: str = "default",
) -> dict[str, dict[str, str]]:
    """Load persisted warning sign-offs keyed by 'frame_id|annotation_id|error_type'."""
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT wr.frame_id, wr.annotation_id, wr.error_type, wr.reason "
            "FROM warning_reviews wr "
            "JOIN projects p ON p.id = wr.project_id "
            "JOIN datasets d ON d.project_id = wr.project_id AND d.id = wr.dataset_id "
            "WHERE p.slug = %s AND d.external_key = %s "
            "ORDER BY wr.frame_id, wr.annotation_id, wr.error_type",
            (project_slug, dataset_key),
        ).fetchall()

    return {
        f"{frame_id}|{annotation_id}|{error_type}": {"reason": reason}
        for frame_id, annotation_id, error_type, reason in rows
    }


def upsert_warning_review(
    conn: psycopg.Connection,
    project_id: uuid.UUID,
    dataset_id: uuid.UUID,
    frame_id: str,
    annotation_id: str,
    error_type: str,
    acknowledged: bool,
    reason: str,
) -> None:
    """Insert, update, or delete a warning_reviews row within the caller's transaction."""
    if acknowledged:
        conn.execute(
            "INSERT INTO warning_reviews "
            "(id, project_id, dataset_id, frame_id, annotation_id, error_type, reason) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (project_id, dataset_id, frame_id, annotation_id, error_type) "
            "DO UPDATE SET reason = EXCLUDED.reason, reviewed_at = now()",
            (uuid.uuid4(), project_id, dataset_id, frame_id, annotation_id, error_type, reason),
        )
    else:
        conn.execute(
            "DELETE FROM warning_reviews "
            "WHERE project_id = %s AND dataset_id = %s "
            "  AND frame_id = %s AND annotation_id = %s AND error_type = %s",
            (project_id, dataset_id, frame_id, annotation_id, error_type),
        )
