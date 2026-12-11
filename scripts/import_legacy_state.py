"""Idempotent importer for legacy rulings.json and reviewed_warnings.json into PostgreSQL."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app.db.pool import ensure_dataset, ensure_default_project, get_database_url  # noqa: E402
from app.db.reviews import upsert_warning_review  # noqa: E402


@dataclass
class LegacyInventory:
    """Summary of records found in legacy JSON state files."""

    cases: int = 0
    events: int = 0
    messages: int = 0
    reviews: int = 0
    precedent_links: int = 0
    missing_sources: list[str] = field(default_factory=list)
    ambiguous_records: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return asdict(self)


@dataclass
class ImportResult:
    """Result summary of a dry-run or full legacy state import."""

    dry_run: bool
    project_slug: str
    dataset_key: str
    inventory: LegacyInventory
    cases_upserted: int = 0
    events_inserted: int = 0
    precedent_links_inserted: int = 0
    reviews_upserted: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        data = asdict(self)
        data["inventory"] = self.inventory.to_dict()
        return data


def _parse_iso_ts(raw: str | None) -> datetime:
    if raw:
        dt = datetime.fromisoformat(str(raw))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def _normalize_ts(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc) if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _read_json_file(path: Path) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def _load_cases_payload(path: Path | None, missing_sources: list[str]) -> list[dict[str, Any]]:
    if path is None:
        return []
    if not path.is_file():
        missing_sources.append(f"missing_file:{path}")
        return []
    payload = _read_json_file(path)
    if isinstance(payload, dict) and isinstance(payload.get("cases"), list):
        return [dict(item) for item in payload["cases"]]
    if isinstance(payload, list):
        return [dict(item) for item in payload]
    raise ValueError(f"Invalid rulings format in {path}: expected {{'cases': [...]}} or list")


def _load_reviews_payload(path: Path | None, missing_sources: list[str]) -> list[dict[str, Any]]:
    if path is None:
        return []
    if not path.is_file():
        missing_sources.append(f"missing_file:{path}")
        return []
    payload = _read_json_file(path)
    if isinstance(payload, dict) and isinstance(payload.get("reviewed"), list):
        return [dict(item) for item in payload["reviewed"]]
    if isinstance(payload, list):
        return [dict(item) for item in payload]
    raise ValueError(f"Invalid reviews format in {path}: expected {{'reviewed': [...]}} or list")


def _case_checksum(item: dict[str, Any]) -> str:
    canonical = json.dumps(item, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _collect_case_events(item: dict[str, Any]) -> list[tuple[datetime, str, str, str, str]]:
    """Build ordered, deduplicated (ts, actor, role, action, note) tuples for a case."""
    ordered: list[tuple[datetime, str, str, str, str]] = []
    seen: set[tuple[datetime, str, str, str, str]] = set()

    for ev in item.get("events", []):
        key = (
            _normalize_ts(_parse_iso_ts(ev.get("ts"))),
            str(ev.get("actor", "")),
            str(ev.get("role", "")),
            str(ev.get("action", "")),
            str(ev.get("note", "")),
        )
        if key not in seen:
            seen.add(key)
            ordered.append(key)

    for msg in item.get("messages", []):
        key = (
            _normalize_ts(_parse_iso_ts(msg.get("ts"))),
            str(msg.get("actor", "")),
            str(msg.get("role", "")),
            "MESSAGE",
            str(msg.get("text", "")),
        )
        if key not in seen:
            seen.add(key)
            ordered.append(key)

    return ordered


def inspect_legacy_files(
    rulings_path: Path | None = None,
    reviews_path: Path | None = None,
) -> LegacyInventory:
    """Validate legacy JSON files and return inventory counts and anomalies."""
    missing_sources: list[str] = []
    cases = _load_cases_payload(rulings_path, missing_sources)
    reviews = _load_reviews_payload(reviews_path, missing_sources)

    ambiguous_records: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    seen_findings: set[tuple[str, str, str]] = set()
    all_case_codes = {str(c.get("case_id", "")) for c in cases if c.get("case_id")}

    events_count = 0
    messages_count = 0
    precedent_links = 0

    for item in cases:
        case_code = str(item.get("case_id", ""))
        finding_key = (
            str(item.get("frame_id", "")),
            str(item.get("annotation_id", "")),
            str(item.get("error_type", "")),
        )
        if not case_code or not all(finding_key):
            ambiguous_records.append({"reason": "missing_required_keys", "case_id": case_code})
        if case_code in seen_codes:
            ambiguous_records.append({"reason": "duplicate_case_code", "case_id": case_code})
        seen_codes.add(case_code)
        if finding_key in seen_findings:
            ambiguous_records.append({"reason": "duplicate_finding_key", "case_id": case_code})
        seen_findings.add(finding_key)

        events_count += len(item.get("events", []))
        messages_count += len(item.get("messages", []))

        for prec_id in item.get("precedent_ids", []):
            precedent_links += 1
            if str(prec_id) not in all_case_codes:
                missing_sources.append(f"missing_precedent:{case_code}->{prec_id}")

    return LegacyInventory(
        cases=len(cases),
        events=events_count,
        messages=messages_count,
        reviews=len(reviews),
        precedent_links=precedent_links,
        missing_sources=missing_sources,
        ambiguous_records=ambiguous_records,
    )


def import_legacy_state(
    rulings_path: Path | None = None,
    reviews_path: Path | None = None,
    project_slug: str = "default",
    dataset_key: str = "legacy-import",
    database_url: str | None = None,
    dry_run: bool = False,
) -> ImportResult:
    """Validate and idempotently import legacy JSON state into PostgreSQL."""
    inventory = inspect_legacy_files(rulings_path=rulings_path, reviews_path=reviews_path)
    if dry_run:
        return ImportResult(
            dry_run=True,
            project_slug=project_slug,
            dataset_key=dataset_key,
            inventory=inventory,
        )

    missing: list[str] = []
    cases = _load_cases_payload(rulings_path, missing)
    reviews = _load_reviews_payload(reviews_path, missing)

    db_url = database_url or get_database_url()
    if not db_url:
        raise ValueError("DATABASE_URL / TEST_DATABASE_URL is not configured.")

    cases_upserted = 0
    events_inserted = 0
    precedent_links_inserted = 0
    reviews_upserted = 0

    with psycopg.connect(db_url) as conn:
        with conn.transaction():
            project_id = ensure_default_project(conn, slug=project_slug)
            dataset_id = ensure_dataset(
                conn,
                project_id=project_id,
                external_key=dataset_key,
                source_type="legacy",
                name=dataset_key,
            )

            case_id_by_code: dict[str, uuid.UUID] = {}
            for item in cases:
                case_code = str(item["case_id"])
                frame_id = str(item["frame_id"])
                annotation_id = str(item["annotation_id"])
                error_type = str(item["error_type"])
                class_name = str(item["class_name"])
                lane = str(item["lane"])
                status = str(item["status"])
                question = str(item.get("question", ""))
                decision = item.get("decision")
                answer = str(item.get("answer", ""))
                source_checksum = _case_checksum(item)
                source_key = f"{case_code}|{frame_id}|{annotation_id}|{error_type}"

                case_events = _collect_case_events(item)
                created_at = min((ev[0] for ev in case_events), default=datetime.now(timezone.utc))
                ruling_times = [ev[0] for ev in case_events if ev[3] == "RULING"]
                ruled_at = max(ruling_times) if (status == "ANSWERED" and ruling_times) else None

                row = conn.execute(
                    "INSERT INTO cases ("
                    "  id, project_id, dataset_id, case_code, error_type, class_name,"
                    "  frame_id, annotation_id, lane, status, question, decision, answer,"
                    "  source_checksum, source_key, created_at, ruled_at"
                    ") VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (project_id, case_code) DO UPDATE SET "
                    "  status = EXCLUDED.status,"
                    "  decision = EXCLUDED.decision,"
                    "  answer = EXCLUDED.answer,"
                    "  source_checksum = EXCLUDED.source_checksum,"
                    "  source_key = EXCLUDED.source_key,"
                    "  ruled_at = COALESCE(EXCLUDED.ruled_at, cases.ruled_at) "
                    "RETURNING id",
                    (
                        uuid.uuid4(),
                        project_id,
                        dataset_id,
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
                        source_checksum,
                        source_key,
                        created_at,
                        ruled_at,
                    ),
                ).fetchone()
                if row is None:
                    raise RuntimeError(f"Failed to upsert case {case_code!r}.")
                case_uuid = row[0] if isinstance(row[0], uuid.UUID) else uuid.UUID(str(row[0]))
                case_id_by_code[case_code] = case_uuid
                cases_upserted += 1

                existing_events = {
                    (
                        _normalize_ts(ev_ts),
                        str(actor),
                        str(role),
                        str(action),
                        str(note),
                    )
                    for ev_ts, actor, role, action, note in conn.execute(
                        "SELECT ts, actor, role, action, note FROM case_events "
                        "WHERE project_id = %s AND case_id = %s",
                        (project_id, case_uuid),
                    ).fetchall()
                }
                for ev_ts, actor, role, action, note in case_events:
                    if (ev_ts, actor, role, action, note) in existing_events:
                        continue
                    conn.execute(
                        "INSERT INTO case_events (project_id, case_id, ts, actor, role, action, note) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (project_id, case_uuid, ev_ts, actor, role, action, note),
                    )
                    existing_events.add((ev_ts, actor, role, action, note))
                    events_inserted += 1

            for item in cases:
                case_uuid = case_id_by_code[str(item["case_id"])]
                for prec_code in item.get("precedent_ids", []):
                    prec_uuid = case_id_by_code.get(str(prec_code))
                    if prec_uuid is None:
                        prec_row = conn.execute(
                            "SELECT id FROM cases WHERE project_id = %s AND case_code = %s",
                            (project_id, str(prec_code)),
                        ).fetchone()
                        if prec_row is not None:
                            prec_uuid = (
                                prec_row[0]
                                if isinstance(prec_row[0], uuid.UUID)
                                else uuid.UUID(str(prec_row[0]))
                            )
                    if prec_uuid is None:
                        continue
                    cur = conn.execute(
                        "INSERT INTO case_precedents (project_id, case_id, precedent_case_id) "
                        "VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                        (project_id, case_uuid, prec_uuid),
                    )
                    precedent_links_inserted += cur.rowcount or 0

            for rev in reviews:
                upsert_warning_review(
                    conn,
                    project_id=project_id,
                    dataset_id=dataset_id,
                    frame_id=str(rev["frame_id"]),
                    annotation_id=str(rev["annotation_id"]),
                    error_type=str(rev["error_type"]),
                    acknowledged=True,
                    reason=str(rev.get("reason", "")),
                )
                reviews_upserted += 1

    return ImportResult(
        dry_run=False,
        project_slug=project_slug,
        dataset_key=dataset_key,
        inventory=inventory,
        cases_upserted=cases_upserted,
        events_inserted=events_inserted,
        precedent_links_inserted=precedent_links_inserted,
        reviews_upserted=reviews_upserted,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import legacy JSON state into PostgreSQL.")
    parser.add_argument("--rulings", type=Path, default=None, help="Path to rulings.json")
    parser.add_argument("--reviews", type=Path, default=None, help="Path to reviewed_warnings.json")
    parser.add_argument("--project", default="default", help="Target project slug (default: default)")
    parser.add_argument(
        "--dataset",
        default="legacy-import",
        help="Target dataset external_key (default: legacy-import)",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="PostgreSQL connection URL (falls back to DATABASE_URL / TEST_DATABASE_URL)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect input files and print inventory without writing to PostgreSQL",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for legacy JSON state import."""
    args = _build_parser().parse_args(argv)
    try:
        result = import_legacy_state(
            rulings_path=args.rulings,
            reviews_path=args.reviews,
            project_slug=args.project,
            dataset_key=args.dataset,
            database_url=args.database_url,
            dry_run=args.dry_run,
        )
    except (ValueError, OSError, psycopg.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
