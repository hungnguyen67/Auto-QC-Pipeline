"""Process metrics computed from the escalated case & ruling store."""
from __future__ import annotations

from datetime import datetime
from statistics import median
from typing import Any, Optional

from qc_engine.rulings import CaseRecord


def _parse_iso(ts: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def compute_process_metrics(cases: list[CaseRecord]) -> dict[str, Any]:
    """Compute escalation process metrics from a list of CaseRecord objects."""
    total_cases = len(cases)
    open_cases = sum(1 for c in cases if c.status == "OPEN")
    answered_cases = sum(1 for c in cases if c.status == "ANSWERED")

    durations_min: list[float] = []
    cases_by_lane: dict[str, int] = {}
    precedent_hits = 0

    for case in cases:
        cases_by_lane[case.lane] = cases_by_lane.get(case.lane, 0) + 1
        if case.precedent_ids:
            precedent_hits += 1

        open_ev = next((ev for ev in case.events if ev.action == "OPEN"), None)
        ruling_ev = next((ev for ev in reversed(case.events) if ev.action == "RULING"), None)
        if open_ev is not None and ruling_ev is not None:
            t_open = _parse_iso(open_ev.ts)
            t_ruling = _parse_iso(ruling_ev.ts)
            if t_open is not None and t_ruling is not None:
                delta_min = max(0.0, (t_ruling - t_open).total_seconds() / 60.0)
                durations_min.append(delta_min)

    median_time: Optional[float] = round(median(durations_min), 2) if durations_min else None
    precedent_hit_rate = round(precedent_hits / total_cases, 4) if total_cases > 0 else 0.0

    return {
        "total_cases": total_cases,
        "open_cases": open_cases,
        "answered_cases": answered_cases,
        "median_time_to_ruling_min": median_time,
        "precedent_hit_rate": precedent_hit_rate,
        "cases_by_lane": cases_by_lane,
    }
