"""Read-only stdio MCP server exposing deterministic T022 Auto-QC tools for Hermes Agent."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, TextIO

from qc_engine.config import QCConfig, load_config
from qc_engine.engine import QCRunResult, load_reviewed_warnings, run_qc
from qc_engine.models import ErrorRecord, FrameRecord
from qc_engine.parsers import BDD100KParser, CVATXMLParser, normalize_frames
from qc_engine.reporter import _error_to_json_dict

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "t022-autoqc"
SERVER_VERSION = "1.0.0"
MAX_SESSIONS = 16
DEFAULT_MAX_FINDINGS = 50
MAX_FINDINGS_LIMIT = 200


@dataclass
class _MCPSession:
    session_id: str
    profile: str
    dataset_format: str
    config: QCConfig
    frames: list[FrameRecord]
    result: QCRunResult
    reviewed_path: Path


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _resolve_allowed_roots(repo_root: Path, extra_roots: Optional[list[Path]] = None) -> tuple[Path, ...]:
    roots: list[Path] = [
        (repo_root / "tests" / "fixtures").resolve(),
        (repo_root / "private").resolve(),
    ]
    if extra_roots:
        roots.extend(p.expanduser().resolve() for p in extra_roots)
    env_extra = os.environ.get("T022_EXTRA_DATA_ROOTS", "").strip()
    if env_extra:
        for chunk in env_extra.split(os.pathsep):
            cleaned = chunk.strip()
            if cleaned:
                roots.append(Path(cleaned).expanduser().resolve())
    return tuple(roots)


def _discover_presets(repo_root: Path) -> dict[str, dict[str, Any]]:
    demo_dir = repo_root / "tests" / "fixtures" / "demo_sample"
    mentor_root = repo_root / "private" / "mentor_test"
    candidates = [
        {
            "id": "demo_a_sample",
            "label": "Profile A · Built-in Demo Sample",
            "profile": "cvat_bbox_polygon_polyline",
            "dataset_format": "cvat_xml",
            "ann_path": demo_dir / "annotations.xml",
            "images_dir": demo_dir / "images",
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
            "id": "mentor_profile_c",
            "label": "Profile C · Mentor Test (BDD100K + ins_seg)",
            "profile": "bdd100k",
            "dataset_format": "bdd100k",
            "ann_path": mentor_root / "03_profile_c_bdd100k" / "annotations.json",
            "images_dir": mentor_root / "03_profile_c_bdd100k" / "images",
            "ins_seg_dir": mentor_root / "03_profile_c_bdd100k" / "ins_seg",
        },
    ]
    return {c["id"]: c for c in candidates if c["ann_path"].is_file()}


def _tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "t022_list_profiles",
            "description": (
                "List configured Auto-QC profiles, supported dataset formats, default thresholds, "
                "and available local/mentor demo presets."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
        {
            "name": "t022_run_qc",
            "description": (
                "Run deterministic read-only T022 Auto-QC on a preset or sandboxed annotation file. "
                "Returns session_id, gate_decision (REWORK/HOLD/RELEASE), summary, and bounded findings."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "preset_id": {"type": "string", "default": ""},
                    "input_path": {"type": "string", "default": ""},
                    "images_dir": {"type": "string", "default": ""},
                    "ins_seg_dir": {"type": "string", "default": ""},
                    "profile": {"type": "string", "default": "cvat_bbox_polygon_polyline"},
                    "dataset_format": {"type": "string", "default": "cvat_xml"},
                    "max_findings": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAX_FINDINGS_LIMIT,
                        "default": DEFAULT_MAX_FINDINGS,
                    },
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "t022_inspect_finding",
            "description": (
                "Inspect a single finding by session_id and 0-based error_index, returning full "
                "ErrorRecord metrics, guideline_ref, cvat_issue_type, and a ready-to-paste CVAT Issue draft."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "session_id": {"type": "string"},
                    "error_index": {"type": "integer", "minimum": 0},
                    "output_mode": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown",
                    },
                },
                "required": ["session_id", "error_index"],
                "additionalProperties": False,
            },
        },
        {
            "name": "t022_acknowledge_warning",
            "description": (
                "Acknowledge or unacknowledge a WARNING finding in reports/reviewed_warnings.json "
                "without modifying source files, then recompute the gate_decision (rejects ERROR severity)."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "session_id": {"type": "string"},
                    "error_index": {"type": "integer", "minimum": 0},
                    "acknowledged": {"type": "boolean", "default": True},
                    "reason": {"type": "string", "default": ""},
                },
                "required": ["session_id", "error_index"],
                "additionalProperties": False,
            },
        },
    ]


def _format_issue_markdown(err: ErrorRecord) -> str:
    issue_type = err.cvat_issue_type or "NONE_HARD_ERROR"
    guideline = err.guideline_ref or "N/A"
    lines = [
        f"[Auto-QC] {err.severity} · {err.error_type}",
        f"- Frame: `{err.frame_id}`",
        f"- Annotation ID: `{err.annotation_id}`",
        f"- Class: `{err.class_name}`",
        f"- QC Category: `{err.qc_category}`",
        f"- CVAT Issue Type: `{issue_type}`",
        f"- Guideline Ref: `{guideline}`",
        f"- Message: {err.message}",
    ]
    if err.related_annotation_id:
        lines.append(f"- Related Annotation ID: `{err.related_annotation_id}`")
    if err.metrics:
        lines.append(f"- Metrics: `{json.dumps(err.metrics, sort_keys=True, ensure_ascii=False)}`")
    return "\n".join(lines)


def _read_reviewed_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return [dict(item) for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict) and isinstance(raw.get("reviewed"), list):
        return [dict(item) for item in raw["reviewed"] if isinstance(item, dict)]
    return []


def _write_reviewed_records_atomic(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + f".{uuid.uuid4().hex[:8]}.tmp")
    payload = {"reviewed": records}
    tmp_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    os.replace(tmp_path, path)


class T022MCPServer:
    """Deterministic JSON-RPC 2.0 MCP server for T022 Auto-QC."""

    def __init__(
        self,
        repo_root: Optional[Path] = None,
        config_path: Optional[Path] = None,
        reviewed_warnings_path: Optional[Path] = None,
        extra_allowed_roots: Optional[list[Path]] = None,
    ) -> None:
        self.repo_root = (repo_root or _default_repo_root()).resolve()
        self.config_path = (config_path or (self.repo_root / "configs" / "qc_config.yaml")).resolve()
        self.reviewed_warnings_path = (
            reviewed_warnings_path or (self.repo_root / "reports" / "reviewed_warnings.json")
        ).resolve()
        self._extra_allowed_roots = extra_allowed_roots
        self._sessions: OrderedDict[str, _MCPSession] = OrderedDict()

    def _allowed_roots(self) -> tuple[Path, ...]:
        return _resolve_allowed_roots(self.repo_root, self._extra_allowed_roots)

    def _validate_sandboxed_path(self, raw_path: str, *, expect_dir: bool = False) -> Path:
        cleaned = (raw_path or "").strip()
        if not cleaned:
            raise ValueError("Path must not be empty.")
        candidate = Path(cleaned)
        if not candidate.is_absolute():
            candidate = self.repo_root / candidate
        try:
            resolved = candidate.expanduser().resolve()
        except (OSError, ValueError) as exc:
            raise PermissionError(f"Path rejected by sandbox: {raw_path}") from exc

        allowed = self._allowed_roots()
        if not any(resolved.is_relative_to(root) for root in allowed):
            raise PermissionError(
                f"Access denied by T022 sandbox: '{raw_path}' is outside ALLOWED_DATA_ROOTS."
            )
        if expect_dir:
            if not resolved.is_dir():
                raise FileNotFoundError(f"Directory not found: {raw_path}")
        else:
            if not resolved.is_file():
                raise FileNotFoundError(f"File not found: {raw_path}")
        return resolved

    def _store_session(self, session: _MCPSession) -> None:
        self._sessions[session.session_id] = session
        self._sessions.move_to_end(session.session_id)
        while len(self._sessions) > MAX_SESSIONS:
            self._sessions.popitem(last=False)

    def _get_session(self, session_id: str) -> _MCPSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Unknown session_id: '{session_id}'. Run t022_run_qc first.")
        self._sessions.move_to_end(session_id)
        return session

    def _tool_list_profiles(self) -> dict[str, Any]:
        cfg = load_config(self.config_path)
        presets = _discover_presets(self.repo_root)
        return {
            "profiles": sorted(cfg.profiles.keys()),
            "formats": ["cvat_xml", "bdd100k"],
            "default_profile": cfg.dataset.get("profile", "cvat_bbox_polygon_polyline"),
            "default_format": cfg.dataset.get("format", "cvat_xml"),
            "gate": dict(cfg.gate),
            "presets": [
                {
                    "id": p["id"],
                    "label": p["label"],
                    "profile": p["profile"],
                    "dataset_format": p["dataset_format"],
                    "has_ins_seg": p["ins_seg_dir"] is not None,
                }
                for p in presets.values()
            ],
        }

    def _tool_run_qc(self, args: dict[str, Any]) -> dict[str, Any]:
        preset_id = str(args.get("preset_id") or "").strip()
        input_path_str = str(args.get("input_path") or "").strip()
        images_dir_str = str(args.get("images_dir") or "").strip()
        ins_seg_dir_str = str(args.get("ins_seg_dir") or "").strip()
        profile = str(args.get("profile") or "cvat_bbox_polygon_polyline").strip()
        dataset_format = str(args.get("dataset_format") or "cvat_xml").strip()
        max_findings_raw = int(args.get("max_findings", DEFAULT_MAX_FINDINGS))
        max_findings = max(1, min(max_findings_raw, MAX_FINDINGS_LIMIT))

        if preset_id:
            presets = _discover_presets(self.repo_root)
            if preset_id not in presets:
                raise ValueError(
                    f"Unknown preset_id '{preset_id}'. Available: {sorted(presets.keys())}"
                )
            preset = presets[preset_id]
            ann_path: Path = preset["ann_path"]
            images_dir: Optional[Path] = preset["images_dir"]
            ins_seg_dir: Optional[Path] = preset["ins_seg_dir"]
            profile = str(preset["profile"])
            dataset_format = str(preset["dataset_format"])
        else:
            if not input_path_str:
                raise ValueError("Provide either 'preset_id' or 'input_path'.")
            ann_path = self._validate_sandboxed_path(input_path_str, expect_dir=False)
            images_dir = (
                self._validate_sandboxed_path(images_dir_str, expect_dir=True)
                if images_dir_str
                else None
            )
            ins_seg_dir = (
                self._validate_sandboxed_path(ins_seg_dir_str, expect_dir=True)
                if ins_seg_dir_str
                else None
            )

        if dataset_format not in {"cvat_xml", "bdd100k"}:
            raise ValueError(f"Unsupported dataset_format '{dataset_format}'.")

        cfg = load_config(self.config_path)
        cfg.get_profile(profile)

        if dataset_format == "bdd100k":
            bezier_samples = int(
                cfg.get_rule("polygon_validity").get("bezier_samples_per_segment", 8)
            )
            ins_seg_category_map = cfg.get_profile(profile).get("ins_seg_category_map")
            raw_frames = BDD100KParser(
                bezier_samples=bezier_samples,
                ins_seg_dir=ins_seg_dir,
                ins_seg_category_map=ins_seg_category_map,
            ).parse(ann_path, images_dir=images_dir)
        else:
            raw_frames = CVATXMLParser().parse(ann_path, images_dir=images_dir)

        frames = normalize_frames(raw_frames, cfg)
        result = run_qc(
            frames=frames,
            config=cfg,
            profile_name=profile,
            dataset_format=dataset_format,
            reviewed_warnings_path=self.reviewed_warnings_path,
        )

        session_id = uuid.uuid4().hex[:12]
        self._store_session(
            _MCPSession(
                session_id=session_id,
                profile=profile,
                dataset_format=dataset_format,
                config=cfg,
                frames=frames,
                result=result,
                reviewed_path=self.reviewed_warnings_path,
            )
        )

        returned_errors = [
            {"error_index": idx, **_error_to_json_dict(err)}
            for idx, err in enumerate(result.errors[:max_findings])
        ]
        return {
            "session_id": session_id,
            "profile": profile,
            "dataset_format": dataset_format,
            "config_sha256": result.config_sha256,
            "gate_decision": result.gate_decision,
            "exit_code": result.exit_code,
            "summary": result.summary,
            "total_errors_returned": len(returned_errors),
            "truncated": len(result.errors) > len(returned_errors),
            "errors": returned_errors,
        }

    def _tool_inspect_finding(self, args: dict[str, Any]) -> dict[str, Any]:
        session_id = str(args.get("session_id") or "").strip()
        error_index = int(args.get("error_index", -1))
        output_mode = str(args.get("output_mode") or "markdown").strip().lower()
        if output_mode not in {"markdown", "json"}:
            raise ValueError("output_mode must be 'markdown' or 'json'.")

        session = self._get_session(session_id)
        if error_index < 0 or error_index >= len(session.result.errors):
            raise IndexError(
                f"error_index {error_index} out of range (0..{max(0, len(session.result.errors) - 1)})."
            )

        err = session.result.errors[error_index]
        finding = _error_to_json_dict(err)
        payload: dict[str, Any] = {
            "session_id": session_id,
            "error_index": error_index,
            "finding": finding,
            "cvat_issue_type": err.cvat_issue_type,
            "guideline_ref": err.guideline_ref,
        }
        if output_mode == "markdown":
            payload["issue_markdown"] = _format_issue_markdown(err)
        else:
            payload["issue_json"] = finding
        return payload

    def _tool_acknowledge_warning(self, args: dict[str, Any]) -> dict[str, Any]:
        session_id = str(args.get("session_id") or "").strip()
        error_index = int(args.get("error_index", -1))
        acknowledged = bool(args.get("acknowledged", True))
        reason = str(args.get("reason") or "").strip()

        session = self._get_session(session_id)
        if error_index < 0 or error_index >= len(session.result.errors):
            raise IndexError(
                f"error_index {error_index} out of range (0..{max(0, len(session.result.errors) - 1)})."
            )

        err = session.result.errors[error_index]
        if err.severity != "WARNING":
            raise ValueError(
                f"Cannot acknowledge severity '{err.severity}' ({err.error_type}). "
                "Only WARNING findings can be acknowledged; ERROR findings must be fixed in CVAT."
            )

        key = (err.frame_id, err.annotation_id, err.error_type)
        records = _read_reviewed_records(session.reviewed_path)
        filtered = [
            rec
            for rec in records
            if (
                str(rec.get("frame_id", "")),
                str(rec.get("annotation_id", "")),
                str(rec.get("error_type", "")),
            )
            != key
        ]
        if acknowledged:
            filtered.append(
                {
                    "frame_id": err.frame_id,
                    "annotation_id": err.annotation_id,
                    "error_type": err.error_type,
                    "reason": reason or "Reviewed via Hermes Agent MCP",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        _write_reviewed_records_atomic(session.reviewed_path, filtered)

        # Recompute gate decision cleanly without modifying source data
        updated = run_qc(
            frames=session.frames,
            config=session.config,
            profile_name=session.profile,
            dataset_format=session.dataset_format,
            reviewed_warnings_path=session.reviewed_path,
        )
        session.result = updated
        reviewed_keys = load_reviewed_warnings(session.reviewed_path)

        return {
            "session_id": session_id,
            "error_index": error_index,
            "acknowledged": key in reviewed_keys,
            "gate_decision": updated.gate_decision,
            "exit_code": updated.exit_code,
            "summary": updated.summary,
            "reviewed_warnings_path": str(session.reviewed_path),
        }

    def _dispatch_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        with contextlib.redirect_stdout(sys.stderr):
            if name == "t022_list_profiles":
                return self._tool_list_profiles()
            if name == "t022_run_qc":
                return self._tool_run_qc(arguments)
            if name == "t022_inspect_finding":
                return self._tool_inspect_finding(arguments)
            if name == "t022_acknowledge_warning":
                return self._tool_acknowledge_warning(arguments)
            raise KeyError(f"Unknown tool: '{name}'")

    def handle_request(self, message: dict[str, Any]) -> Optional[dict[str, Any]]:
        """Handle a single JSON-RPC 2.0 MCP message; return None for notifications."""
        msg_id = message.get("id")
        method = message.get("method")
        params = message.get("params") or {}

        if method == "notifications/initialized":
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": SERVER_VERSION,
                    },
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"tools": _tool_definitions()},
            }

        if method == "tools/call":
            tool_name = str(params.get("name") or "")
            tool_args = params.get("arguments") or {}
            if not isinstance(tool_args, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": "Tool arguments must be a JSON object."}],
                    },
                }
            try:
                payload = self._dispatch_tool(tool_name, tool_args)
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "isError": False,
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(payload, ensure_ascii=False),
                            }
                        ],
                        "structuredContent": payload,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                    },
                }

        if msg_id is None:
            return None

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {
                "code": -32601,
                "message": f"Method not found: {method}",
            },
        }


def serve_stdio(
    stdin: TextIO = sys.stdin,
    stdout: TextIO = sys.stdout,
    server: Optional[T022MCPServer] = None,
) -> int:
    """Run the JSON-RPC 2.0 MCP loop over newline-delimited stdio."""
    active_server = server or T022MCPServer()
    try:
        for raw_line in stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError as exc:
                err_frame = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                stdout.write(json.dumps(err_frame, ensure_ascii=False) + "\n")
                stdout.flush()
                continue

            if not isinstance(message, dict):
                continue

            response = active_server.handle_request(message)
            if response is not None:
                stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                stdout.flush()
    except KeyboardInterrupt:
        return 0
    return 0


def main() -> int:
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
