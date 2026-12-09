"""PostgreSQL-backed escalated case store, precedents, messages, and metrics."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

import psycopg
from psycopg_pool import ConnectionPool

from app.db.pool import ensure_dataset, ensure_default_project
from qc_engine.rulings import (
    RULING_ROLES,
    VALID_DECISIONS,
    VALID_ROLES,
    CaseEvent,
    CaseRecord,
    make_case_id,
)


class CaseRulingConflictError(Exception):
    """Raised when attempting to rule on a case that is no longer OPEN."""


class PostgresRulingStore:
    """PostgreSQL store for escalated cases, precedents, discussions, and metrics."""

    def __init__(
        self,
        pool: ConnectionPool,
        project_slug: str = "default",
        dataset_key: str = "default",
    ) -> None:
        self._pool = pool
        self.project_slug = project_slug
        self.dataset_key = dataset_key

    def _ensure_scope(self, conn: psycopg.Connection) -> tuple[uuid.UUID, uuid.UUID]:
        project_id = ensure_default_project(conn, slug=self.project_slug)
        dataset_id = ensure_dataset(
            conn,
            project_id=project_id,
            external_key=self.dataset_key,
            source_type="local",
            name=self.dataset_key,
        )
        return project_id, dataset_id

    def _get_project_id(self, conn: psycopg.Connection) -> uuid.UUID | None:
        row = conn.execute(
            "SELECT id FROM projects WHERE slug = %s",
            (self.project_slug,),
        ).fetchone()
        if row is None:
            return None
        pid = row[0]
        return pid if isinstance(pid, uuid.UUID) else uuid.UUID(str(pid))

    def _make_case_code(self, frame_id: str, annotation_id: str, error_type: str) -> str:
        if self.dataset_key == "default":
            return make_case_id(frame_id, annotation_id, error_type)
        return make_case_id(f"{self.dataset_key}|{frame_id}", annotation_id, error_type)

    def _insert_case_event(
        self,
        conn: psycopg.Connection,
        project_id: uuid.UUID,
        case_id: uuid.UUID,
        actor: str,
        role: str,
        action: str,
        note: str,
    ) -> datetime:
        row = conn.execute(
            "INSERT INTO case_events (project_id, case_id, actor, role, action, note) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING ts",
            (project_id, case_id, actor, role, action, note),
        ).fetchone()
        if row is None:
            raise RuntimeError("Failed to insert case_events row.")
        return row[0]

    def _hydrate_cases(
        self,
        conn: psycopg.Connection,
        project_id: uuid.UUID,
        case_rows: list[tuple[Any, ...]],
    ) -> list[CaseRecord]:
        if not case_rows:
            return []

        case_ids = [row[0] for row in case_rows]

        prec_rows = conn.execute(
            "SELECT cp.case_id, pc.case_code "
            "FROM case_precedents cp "
            "JOIN cases pc ON pc.project_id = cp.project_id AND pc.id = cp.precedent_case_id "
            "WHERE cp.project_id = %s AND cp.case_id = ANY(%s) "
            "ORDER BY pc.ruled_at DESC NULLS LAST, pc.created_at DESC",
            (project_id, case_ids),
        ).fetchall()
        precedents_by_case: dict[uuid.UUID, list[str]] = {}
        for cid, p_code in prec_rows:
            precedents_by_case.setdefault(cid, []).append(str(p_code))

        event_rows = conn.execute(
            "SELECT case_id, ts, actor, role, action, note "
            "FROM case_events "
            "WHERE project_id = %s AND case_id = ANY(%s) "
            "ORDER BY ts ASC, seq ASC, id ASC",
            (project_id, case_ids),
        ).fetchall()
        events_by_case: dict[uuid.UUID, list[CaseEvent]] = {}
        messages_by_case: dict[uuid.UUID, list[dict[str, str]]] = {}
        for cid, ts, actor, role, action, note in event_rows:
            ts_iso = ts.isoformat() if isinstance(ts, datetime) else str(ts)
            ev = CaseEvent(
                ts=ts_iso,
                actor=str(actor),
                role=str(role),
                action=str(action),
                note=str(note),
            )
            events_by_case.setdefault(cid, []).append(ev)
            if action == "MESSAGE":
                messages_by_case.setdefault(cid, []).append(
                    {
                        "ts": ts_iso,
                        "actor": str(actor),
                        "role": str(role),
                        "text": str(note),
                    }
                )

        records: list[CaseRecord] = []
        for (
            cid,
            case_code,
            error_type,
            class_name,
            frame_id,
            annotation_id,
            lane,
            status,
            question,
            decision,
            answer,
        ) in case_rows:
            records.append(
                CaseRecord(
                    case_id=str(case_code),
                    error_type=str(error_type),
                    class_name=str(class_name),
                    frame_id=str(frame_id),
                    annotation_id=str(annotation_id),
                    lane=str(lane),
                    status=status,
                    question=str(question),
                    decision=str(decision) if decision is not None else None,
                    answer=str(answer or ""),
                    precedent_ids=precedents_by_case.get(cid, []),
                    events=events_by_case.get(cid, []),
                    messages=messages_by_case.get(cid, []),
                )
            )
        return records

    def open_case(
        self,
        *,
        frame_id: str,
        annotation_id: str,
        error_type: str,
        class_name: str,
        lane: str,
        question: str,
        actor: str,
        role: str,
    ) -> CaseRecord:
        """Open a new difficult case idempotently within (project, dataset)."""
        if role not in VALID_ROLES:
            raise ValueError(f"Unsupported role: {role}")
        clean_question = question.strip()
        clean_actor = actor.strip()
        if not clean_question or not clean_actor:
            raise ValueError("question and actor must not be empty")

        case_uuid = uuid.uuid4()
        case_code = self._make_case_code(frame_id, annotation_id, error_type)

        with self._pool.connection() as conn:
            with conn.transaction():
                project_id, dataset_id = self._ensure_scope(conn)
                inserted = conn.execute(
                    "INSERT INTO cases (id, project_id, dataset_id, case_code, error_type, "
                    "class_name, frame_id, annotation_id, lane, status, question) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'OPEN', %s) "
                    "ON CONFLICT (project_id, dataset_id, frame_id, annotation_id, error_type) "
                    "DO NOTHING RETURNING id",
                    (
                        case_uuid,
                        project_id,
                        dataset_id,
                        case_code,
                        error_type,
                        class_name,
                        frame_id,
                        annotation_id,
                        lane,
                        clean_question,
                    ),
                ).fetchone()

                if inserted is not None:
                    new_id = inserted[0]
                    self._insert_case_event(
                        conn,
                        project_id,
                        new_id,
                        clean_actor,
                        role,
                        "OPEN",
                        clean_question,
                    )
                    conn.execute(
                        "INSERT INTO case_precedents (project_id, case_id, precedent_case_id) "
                        "SELECT %s, %s, id FROM cases "
                        "WHERE project_id = %s AND status = 'ANSWERED' "
                        "AND error_type = %s AND class_name = %s AND id <> %s "
                        "ORDER BY ruled_at DESC NULLS LAST, created_at DESC LIMIT 3 "
                        "ON CONFLICT DO NOTHING",
                        (project_id, new_id, project_id, error_type, class_name, new_id),
                    )

                row = conn.execute(
                    "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                    "lane, status, question, decision, answer "
                    "FROM cases "
                    "WHERE project_id = %s AND dataset_id = %s "
                    "AND frame_id = %s AND annotation_id = %s AND error_type = %s",
                    (project_id, dataset_id, frame_id, annotation_id, error_type),
                ).fetchone()
                if row is None:
                    raise RuntimeError("Failed to fetch case after open_case.")
                return self._hydrate_cases(conn, project_id, [row])[0]

    def record_ruling(
        self,
        case_id: str,
        decision: str,
        answer: str,
        actor: str,
        role: str,
    ) -> CaseRecord:
        """Record a Lead/Modeling ruling atomically using SELECT ... FOR UPDATE."""
        if role not in RULING_ROLES:
            raise PermissionError(f"Role {role!r} is not permitted to record rulings.")
        if decision not in VALID_DECISIONS:
            raise ValueError(f"Unsupported decision: {decision}")
        clean_answer = answer.strip()
        clean_actor = actor.strip()
        if not clean_answer or not clean_actor:
            raise ValueError("answer and actor must not be empty")

        with self._pool.connection() as conn:
            with conn.transaction():
                project_id = self._get_project_id(conn)
                if project_id is None:
                    raise KeyError(case_id)

                locked = conn.execute(
                    "SELECT id, status FROM cases "
                    "WHERE project_id = %s AND case_code = %s FOR UPDATE",
                    (project_id, case_id),
                ).fetchone()
                if locked is None:
                    raise KeyError(case_id)

                case_uuid, status = locked[0], locked[1]
                if status != "OPEN":
                    raise CaseRulingConflictError(
                        f"Case {case_id} already has status {status!r}."
                    )

                conn.execute(
                    "UPDATE cases SET status = 'ANSWERED', decision = %s, answer = %s, "
                    "ruled_at = now() WHERE project_id = %s AND id = %s",
                    (decision, clean_answer, project_id, case_uuid),
                )
                self._insert_case_event(
                    conn,
                    project_id,
                    case_uuid,
                    clean_actor,
                    role,
                    "RULING",
                    f"[{decision}] {clean_answer}",
                )

                row = conn.execute(
                    "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                    "lane, status, question, decision, answer "
                    "FROM cases WHERE project_id = %s AND id = %s",
                    (project_id, case_uuid),
                ).fetchone()
                if row is None:
                    raise RuntimeError("Failed to fetch case after record_ruling.")
                return self._hydrate_cases(conn, project_id, [row])[0]

    def append_message(
        self,
        case_id: str,
        actor: str,
        role: str,
        text: str,
    ) -> dict[str, str]:
        """Append a private discussion MESSAGE event to case_events."""
        if role not in VALID_ROLES:
            raise ValueError(f"Unsupported role: {role}")
        clean_actor = actor.strip()
        clean_text = text.strip()
        if not clean_actor or not clean_text:
            raise ValueError("actor and text must not be empty")

        with self._pool.connection() as conn:
            with conn.transaction():
                project_id = self._get_project_id(conn)
                if project_id is None:
                    raise KeyError(case_id)

                row = conn.execute(
                    "SELECT id FROM cases WHERE project_id = %s AND case_code = %s",
                    (project_id, case_id),
                ).fetchone()
                if row is None:
                    raise KeyError(case_id)

                ts = self._insert_case_event(
                    conn, project_id, row[0], clean_actor, role, "MESSAGE", clean_text
                )
                return {
                    "ts": ts.isoformat() if isinstance(ts, datetime) else str(ts),
                    "actor": clean_actor,
                    "role": role,
                    "text": clean_text,
                }

    def get_case(self, case_id: str) -> CaseRecord:
        """Fetch a single CaseRecord by case_code."""
        with self._pool.connection() as conn:
            project_id = self._get_project_id(conn)
            if project_id is None:
                raise KeyError(case_id)
            row = conn.execute(
                "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                "lane, status, question, decision, answer "
                "FROM cases WHERE project_id = %s AND case_code = %s",
                (project_id, case_id),
            ).fetchone()
            if row is None:
                raise KeyError(case_id)
            return self._hydrate_cases(conn, project_id, [row])[0]

    def list_cases(self, status: Optional[str] = None) -> list[CaseRecord]:
        """List all cases in the project, optionally filtered by status."""
        with self._pool.connection() as conn:
            project_id = self._get_project_id(conn)
            if project_id is None:
                return []
            if status is not None and status != "":
                rows = conn.execute(
                    "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                    "lane, status, question, decision, answer "
                    "FROM cases WHERE project_id = %s AND status = %s "
                    "ORDER BY created_at ASC, id ASC",
                    (project_id, status),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                    "lane, status, question, decision, answer "
                    "FROM cases WHERE project_id = %s "
                    "ORDER BY created_at ASC, id ASC",
                    (project_id,),
                ).fetchall()
            return self._hydrate_cases(conn, project_id, rows)

    def find_precedents(
        self, error_type: str, class_name: str, limit: int = 3
    ) -> list[CaseRecord]:
        """Find up to `limit` ANSWERED precedent cases matching error_type and class_name."""
        with self._pool.connection() as conn:
            project_id = self._get_project_id(conn)
            if project_id is None:
                return []
            rows = conn.execute(
                "SELECT id, case_code, error_type, class_name, frame_id, annotation_id, "
                "lane, status, question, decision, answer "
                "FROM cases "
                "WHERE project_id = %s AND status = 'ANSWERED' "
                "AND error_type = %s AND class_name = %s "
                "ORDER BY ruled_at DESC NULLS LAST, created_at DESC LIMIT %s",
                (project_id, error_type, class_name, limit),
            ).fetchall()
            return self._hydrate_cases(conn, project_id, rows)

    def compute_metrics(self) -> dict[str, Any]:
        """Compute escalation process metrics using SQL aggregation."""
        with self._pool.connection() as conn:
            project_id = self._get_project_id(conn)
            if project_id is None:
                return {
                    "total_cases": 0,
                    "open_cases": 0,
                    "answered_cases": 0,
                    "median_time_to_ruling_min": None,
                    "precedent_hit_rate": 0.0,
                    "cases_by_lane": {},
                }

            counts = conn.execute(
                "SELECT "
                "  COUNT(*)::int, "
                "  COUNT(*) FILTER (WHERE c.status = 'OPEN')::int, "
                "  COUNT(*) FILTER (WHERE c.status = 'ANSWERED')::int, "
                "  COUNT(*) FILTER ( "
                "    WHERE EXISTS ( "
                "      SELECT 1 FROM case_precedents cp "
                "      WHERE cp.project_id = c.project_id AND cp.case_id = c.id "
                "    ) "
                "  )::int "
                "FROM cases c WHERE c.project_id = %s",
                (project_id,),
            ).fetchone()
            total_cases, open_cases, answered_cases, precedent_hits = counts or (0, 0, 0, 0)

            lane_rows = conn.execute(
                "SELECT lane, COUNT(*)::int FROM cases WHERE project_id = %s GROUP BY lane",
                (project_id,),
            ).fetchall()
            cases_by_lane = {str(lane): int(cnt) for lane, cnt in lane_rows}

            median_row = conn.execute(
                "SELECT "
                "  PERCENTILE_CONT(0.5) WITHIN GROUP ( "
                "    ORDER BY GREATEST(0.0, EXTRACT(EPOCH FROM (ruling_ts - open_ts)) / 60.0) "
                "  ) "
                "FROM ( "
                "  SELECT "
                "    (SELECT e.ts FROM case_events e "
                "     WHERE e.project_id = c.project_id AND e.case_id = c.id AND e.action = 'OPEN' "
                "     ORDER BY e.ts ASC, e.seq ASC, e.id ASC LIMIT 1) AS open_ts, "
                "    (SELECT e.ts FROM case_events e "
                "     WHERE e.project_id = c.project_id AND e.case_id = c.id AND e.action = 'RULING' "
                "     ORDER BY e.ts DESC, e.seq DESC, e.id DESC LIMIT 1) AS ruling_ts "
                "  FROM cases c WHERE c.project_id = %s "
                ") durations "
                "WHERE open_ts IS NOT NULL AND ruling_ts IS NOT NULL",
                (project_id,),
            ).fetchone()
            median_time = (
                round(float(median_row[0]), 2)
                if median_row is not None and median_row[0] is not None
                else None
            )
            precedent_hit_rate = (
                round(precedent_hits / total_cases, 4) if total_cases > 0 else 0.0
            )

            return {
                "total_cases": total_cases,
                "open_cases": open_cases,
                "answered_cases": answered_cases,
                "median_time_to_ruling_min": median_time,
                "precedent_hit_rate": precedent_hit_rate,
                "cases_by_lane": cases_by_lane,
            }
