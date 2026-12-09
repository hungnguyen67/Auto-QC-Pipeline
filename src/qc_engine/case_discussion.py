"""In-app private discussion thread and Case Card builder for difficult cases."""
from __future__ import annotations

from typing import Any, Optional

from qc_engine.rulings import CaseRecord, RulingStore

MAX_CARD_SUMMARY_CHARS = 1800


def add_case_message(
    store: RulingStore,
    case_id: str,
    *,
    actor: str,
    role: str,
    text: str,
) -> dict[str, str]:
    """Append a private discussion message to an existing case."""
    return store.append_message(case_id=case_id, actor=actor, role=role, text=text)


def list_case_messages(store: RulingStore, case_id: str) -> list[dict[str, str]]:
    """Return the append-only private discussion messages for a case."""
    case = store.get_case(case_id)
    return [dict(m) for m in case.messages]


def build_case_card(
    case: CaseRecord,
    cvat_url: Optional[str] = None,
    app_url: Optional[str] = None,
) -> dict[str, Any]:
    """Build a structured in-app Case Card with summary text bounded under 1800 chars."""
    lines = [
        f"[{case.case_id}] {case.error_type} ({case.class_name}) | Lane: {case.lane} | Status: {case.status}",
        f"Frame: {case.frame_id} | Annotation: {case.annotation_id}",
        f"Question: {case.question}",
    ]
    if case.decision:
        lines.append(f"Ruling: {case.decision} — {case.answer}")
    if cvat_url:
        lines.append(f"CVAT: {cvat_url}")
    if app_url:
        lines.append(f"App: {app_url}")

    summary_text = "\n".join(lines)
    if len(summary_text) > MAX_CARD_SUMMARY_CHARS:
        summary_text = summary_text[: MAX_CARD_SUMMARY_CHARS - 3] + "..."

    return {
        "case_id": case.case_id,
        "error_type": case.error_type,
        "class_name": case.class_name,
        "frame_id": case.frame_id,
        "annotation_id": case.annotation_id,
        "lane": case.lane,
        "status": case.status,
        "question": case.question,
        "decision": case.decision,
        "answer": case.answer,
        "cvat_url": cvat_url,
        "app_url": app_url,
        "summary_text": summary_text,
    }
