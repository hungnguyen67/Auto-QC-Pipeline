"""Atomic JSON-backed case store, precedent lookup, and append-only audit trail."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

Role = Literal["Annotator", "QC", "Lead", "Modeling"]
Decision = Literal["VALID", "INVALID", "NEEDS_CHANGE"]
CaseStatus = Literal["OPEN", "ANSWERED"]
EventAction = Literal["OPEN", "RULING", "MESSAGE"]

VALID_ROLES: set[str] = {"Annotator", "QC", "Lead", "Modeling"}
RULING_ROLES: set[str] = {"Lead", "Modeling"}
VALID_DECISIONS: set[str] = {"VALID", "INVALID", "NEEDS_CHANGE"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_case_id(frame_id: str, annotation_id: str, error_type: str) -> str:
    """Return a deterministic short case ID for a (frame_id, annotation_id, error_type) tuple."""
    raw = f"{frame_id}|{annotation_id}|{error_type}".encode("utf-8")
    return "C-" + hashlib.sha1(raw).hexdigest()[:8]


@dataclass
class CaseEvent:
    """Append-only audit event for a difficult case."""

    ts: str
    actor: str
    role: str
    action: str
    note: str


@dataclass
class CaseRecord:
    """Persistent record for an escalated difficult case and its ruling."""

    case_id: str
    error_type: str
    class_name: str
    frame_id: str
    annotation_id: str
    lane: str
    status: CaseStatus
    question: str
    decision: Optional[str]
    answer: str
    precedent_ids: list[str] = field(default_factory=list)
    events: list[CaseEvent] = field(default_factory=list)
    messages: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "error_type": self.error_type,
            "class_name": self.class_name,
            "frame_id": self.frame_id,
            "annotation_id": self.annotation_id,
            "lane": self.lane,
            "status": self.status,
            "question": self.question,
            "decision": self.decision,
            "answer": self.answer,
            "precedent_ids": list(self.precedent_ids),
            "events": [asdict(ev) for ev in self.events],
            "messages": [dict(m) for m in self.messages],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CaseRecord":
        events = [
            CaseEvent(
                ts=str(ev["ts"]),
                actor=str(ev["actor"]),
                role=str(ev["role"]),
                action=str(ev["action"]),
                note=str(ev.get("note", "")),
            )
            for ev in data.get("events", [])
        ]
        messages = [
            {
                "ts": str(m["ts"]),
                "actor": str(m["actor"]),
                "role": str(m["role"]),
                "text": str(m["text"]),
            }
            for m in data.get("messages", [])
        ]
        return cls(
            case_id=str(data["case_id"]),
            error_type=str(data["error_type"]),
            class_name=str(data["class_name"]),
            frame_id=str(data["frame_id"]),
            annotation_id=str(data["annotation_id"]),
            lane=str(data["lane"]),
            status=data["status"],
            question=str(data["question"]),
            decision=data.get("decision"),
            answer=str(data.get("answer", "")),
            precedent_ids=[str(pid) for pid in data.get("precedent_ids", [])],
            events=events,
            messages=messages,
        )


class RulingStore:
    """Thread-safe, atomic JSON store for escalated cases and precedents."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._cases: dict[str, CaseRecord] = {}
        self._load()

    def _backup_corrupt(self) -> None:
        if not self.path.exists():
            return
        candidate = self.path.with_name(f"{self.path.name}.corrupt")
        if candidate.exists():
            ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
            candidate = self.path.with_name(f"{self.path.name}.corrupt.{ts}")
        os.replace(self.path, candidate)

    def _load(self) -> None:
        if not self.path.is_file():
            self._cases = {}
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            items = raw.get("cases", []) if isinstance(raw, dict) else raw
            if not isinstance(items, list):
                raise ValueError("Invalid rulings store format")
            loaded: dict[str, CaseRecord] = {}
            for item in items:
                record = CaseRecord.from_dict(item)
                loaded[record.case_id] = record
            self._cases = loaded
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            self._backup_corrupt()
            self._cases = {}

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"cases": [case.to_dict() for case in self._cases.values()]}
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    def _find_precedents_locked(
        self, error_type: str, class_name: str, limit: int = 3
    ) -> list[CaseRecord]:
        matched = [
            case
            for case in self._cases.values()
            if case.status == "ANSWERED"
            and case.error_type == error_type
            and case.class_name == class_name
        ]
        matched.sort(
            key=lambda c: c.events[-1].ts if c.events else "",
            reverse=True,
        )
        return matched[:limit]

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
        if role not in VALID_ROLES:
            raise ValueError(f"Unsupported role: {role}")
        clean_question = question.strip()
        clean_actor = actor.strip()
        if not clean_question or not clean_actor:
            raise ValueError("question and actor must not be empty")

        case_id = make_case_id(frame_id, annotation_id, error_type)
        with self._lock:
            existing = self._cases.get(case_id)
            if existing is not None:
                return existing

            precedents = self._find_precedents_locked(error_type, class_name, limit=3)
            record = CaseRecord(
                case_id=case_id,
                error_type=error_type,
                class_name=class_name,
                frame_id=frame_id,
                annotation_id=annotation_id,
                lane=lane,
                status="OPEN",
                question=clean_question,
                decision=None,
                answer="",
                precedent_ids=[p.case_id for p in precedents],
                events=[
                    CaseEvent(
                        ts=_utc_now_iso(),
                        actor=clean_actor,
                        role=role,
                        action="OPEN",
                        note=clean_question,
                    )
                ],
                messages=[],
            )
            self._cases[case_id] = record
            self._save_locked()
            return record

    def record_ruling(
        self,
        case_id: str,
        decision: str,
        answer: str,
        actor: str,
        role: str,
    ) -> CaseRecord:
        if role not in RULING_ROLES:
            raise PermissionError(f"Role {role!r} is not permitted to record rulings.")
        if decision not in VALID_DECISIONS:
            raise ValueError(f"Unsupported decision: {decision}")
        clean_answer = answer.strip()
        clean_actor = actor.strip()
        if not clean_answer or not clean_actor:
            raise ValueError("answer and actor must not be empty")

        with self._lock:
            case = self._cases.get(case_id)
            if case is None:
                raise KeyError(case_id)
            case.status = "ANSWERED"
            case.decision = decision
            case.answer = clean_answer
            case.events.append(
                CaseEvent(
                    ts=_utc_now_iso(),
                    actor=clean_actor,
                    role=role,
                    action="RULING",
                    note=f"[{decision}] {clean_answer}",
                )
            )
            self._save_locked()
            return case

    def append_message(
        self,
        case_id: str,
        actor: str,
        role: str,
        text: str,
    ) -> dict[str, str]:
        if role not in VALID_ROLES:
            raise ValueError(f"Unsupported role: {role}")
        clean_actor = actor.strip()
        clean_text = text.strip()
        if not clean_actor or not clean_text:
            raise ValueError("actor and text must not be empty")

        with self._lock:
            case = self._cases.get(case_id)
            if case is None:
                raise KeyError(case_id)
            ts = _utc_now_iso()
            msg = {
                "ts": ts,
                "actor": clean_actor,
                "role": role,
                "text": clean_text,
            }
            case.messages.append(msg)
            case.events.append(
                CaseEvent(
                    ts=ts,
                    actor=clean_actor,
                    role=role,
                    action="MESSAGE",
                    note=clean_text,
                )
            )
            self._save_locked()
            return dict(msg)

    def get_case(self, case_id: str) -> CaseRecord:
        with self._lock:
            case = self._cases.get(case_id)
            if case is None:
                raise KeyError(case_id)
            return case

    def list_cases(self, status: Optional[str] = None) -> list[CaseRecord]:
        with self._lock:
            cases = list(self._cases.values())
            if status is not None and status != "":
                cases = [c for c in cases if c.status == status]
            return cases

    def find_precedents(
        self, error_type: str, class_name: str, limit: int = 3
    ) -> list[CaseRecord]:
        with self._lock:
            return self._find_precedents_locked(error_type, class_name, limit=limit)
