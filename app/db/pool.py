"""PostgreSQL connection pool lifecycle and default project helpers."""

from __future__ import annotations

import os
import threading
import uuid
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg_pool import ConnectionPool

_pool_lock = threading.Lock()
_pool: ConnectionPool | None = None
_pool_url: str | None = None


def get_database_url() -> str | None:
    """Return the configured PostgreSQL connection URL, or None if unset."""
    raw = os.environ.get("DATABASE_URL") or os.environ.get("TEST_DATABASE_URL") or ""
    url = "".join(raw.split())
    return url or None


def _read_pool_bounds() -> tuple[int, int]:
    min_size = max(1, int(os.environ.get("T022_DB_POOL_MIN", "1")))
    max_size = max(min_size, int(os.environ.get("T022_DB_POOL_MAX", "5")))
    return min_size, max_size


def get_pool() -> ConnectionPool:
    """Return the process-wide ConnectionPool, initializing it on first use."""
    global _pool, _pool_url
    url = get_database_url()
    if not url:
        raise RuntimeError("DATABASE_URL or TEST_DATABASE_URL is not configured.")

    with _pool_lock:
        if _pool is not None and not _pool.closed and _pool_url == url:
            return _pool
        if _pool is not None and not _pool.closed:
            _pool.close()
        min_size, max_size = _read_pool_bounds()
        _pool = ConnectionPool(
            conninfo=url,
            min_size=min_size,
            max_size=max_size,
            open=True,
        )
        _pool_url = url
        return _pool


def close_pool() -> None:
    """Close and clear the process-wide ConnectionPool if active."""
    global _pool, _pool_url
    with _pool_lock:
        if _pool is not None:
            if not _pool.closed:
                _pool.close()
            _pool = None
            _pool_url = None


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    """Yield a pooled PostgreSQL connection."""
    pool = get_pool()
    with pool.connection() as conn:
        yield conn


def ensure_default_project(
    conn: psycopg.Connection,
    slug: str = "default",
    name: str = "Default Project",
) -> uuid.UUID:
    """Ensure the default project row exists and return its UUID."""
    conn.execute(
        "INSERT INTO projects (id, slug, name) VALUES (%s, %s, %s) "
        "ON CONFLICT (slug) DO NOTHING",
        (uuid.uuid4(), slug, name),
    )
    row = conn.execute("SELECT id FROM projects WHERE slug = %s", (slug,)).fetchone()
    if row is None:
        raise RuntimeError(f"Failed to ensure project row for slug={slug!r}.")
    project_id = row[0]
    return project_id if isinstance(project_id, uuid.UUID) else uuid.UUID(str(project_id))


def ensure_dataset(
    conn: psycopg.Connection,
    project_id: uuid.UUID,
    external_key: str = "default",
    source_type: str = "local",
    name: str | None = None,
) -> uuid.UUID:
    """Ensure a dataset row exists for the project and return its UUID."""
    dataset_name = name or external_key
    conn.execute(
        "INSERT INTO datasets (id, project_id, external_key, source_type, name) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT (project_id, external_key) DO NOTHING",
        (uuid.uuid4(), project_id, external_key, source_type, dataset_name),
    )
    row = conn.execute(
        "SELECT id FROM datasets WHERE project_id = %s AND external_key = %s",
        (project_id, external_key),
    ).fetchone()
    if row is None:
        raise RuntimeError(
            f"Failed to ensure dataset row for project_id={project_id}, external_key={external_key!r}."
        )
    dataset_id = row[0]
    return dataset_id if isinstance(dataset_id, uuid.UUID) else uuid.UUID(str(dataset_id))
