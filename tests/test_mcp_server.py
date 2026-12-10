from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from qc_engine.mcp_server import T022MCPServer, serve_stdio


def _call_tool(server: T022MCPServer, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    resp = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    )
    assert resp is not None
    return resp["result"]


def test_mcp_initialize_and_tools_list() -> None:
    server = T022MCPServer()
    init_resp = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "t022-autoqc"
    assert "protocolVersion" in init_resp["result"]

    list_resp = server.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert list_resp is not None
    tools = list_resp["result"]["tools"]
    names = [t["name"] for t in tools]
    assert names == [
        "t022_list_profiles",
        "t022_run_qc",
        "t022_inspect_finding",
        "t022_acknowledge_warning",
    ]
    for tool in tools:
        assert "inputSchema" in tool


def test_mcp_run_qc_with_demo_preset_and_inspect_finding(tmp_path: Path) -> None:
    server = T022MCPServer(reviewed_warnings_path=tmp_path / "reviewed.json")
    run_res = _call_tool(server, "t022_run_qc", {"preset_id": "demo_a_sample"})
    assert run_res["isError"] is False
    payload = json.loads(run_res["content"][0]["text"])
    assert payload["gate_decision"] == "REWORK"
    assert payload["session_id"]

    inspect_res = _call_tool(
        server,
        "t022_inspect_finding",
        {"session_id": payload["session_id"], "error_index": 0, "output_mode": "markdown"},
    )
    assert inspect_res["isError"] is False
    inspected = json.loads(inspect_res["content"][0]["text"])
    assert "[Auto-QC]" in inspected["issue_markdown"]
    assert "CVAT Issue Type:" in inspected["issue_markdown"]


def test_mcp_run_qc_truncates_findings_to_max_findings(tmp_path: Path) -> None:
    server = T022MCPServer(reviewed_warnings_path=tmp_path / "reviewed.json")
    run_res = _call_tool(
        server,
        "t022_run_qc",
        {"preset_id": "demo_a_sample", "max_findings": 2},
    )
    assert run_res["isError"] is False
    payload = json.loads(run_res["content"][0]["text"])
    assert len(payload["errors"]) <= 2
    assert payload["total_errors_returned"] == len(payload["errors"])
    assert payload["summary"]["total_findings"] >= len(payload["errors"])


def test_mcp_blocks_path_outside_allowed_roots(tmp_path: Path) -> None:
    server = T022MCPServer(reviewed_warnings_path=tmp_path / "reviewed.json")
    for bad_path in ["C:/Windows/system.ini", "../../etc/passwd", "/etc/hosts"]:
        res = _call_tool(server, "t022_run_qc", {"input_path": bad_path})
        assert res["isError"] is True
        assert "sandbox" in res["content"][0]["text"].lower()


def test_mcp_acknowledge_warning_rejects_error_severity_and_updates_warning(tmp_path: Path) -> None:
    server = T022MCPServer(reviewed_warnings_path=tmp_path / "reviewed.json")
    run_res = _call_tool(server, "t022_run_qc", {"preset_id": "demo_a_sample", "max_findings": 200})
    payload = json.loads(run_res["content"][0]["text"])
    errors = payload["errors"]

    error_idx = next(e["error_index"] for e in errors if e["severity"] == "ERROR")
    warn_idx = next(e["error_index"] for e in errors if e["severity"] == "WARNING")

    err_ack = _call_tool(
        server,
        "t022_acknowledge_warning",
        {"session_id": payload["session_id"], "error_index": error_idx, "acknowledged": True},
    )
    assert err_ack["isError"] is True

    warn_ack = _call_tool(
        server,
        "t022_acknowledge_warning",
        {
            "session_id": payload["session_id"],
            "error_index": warn_idx,
            "acknowledged": True,
            "reason": "Verified visually",
        },
    )
    assert warn_ack["isError"] is False
    ack_payload = json.loads(warn_ack["content"][0]["text"])
    assert ack_payload["acknowledged"] is True
    assert (tmp_path / "reviewed.json").is_file()


def test_serve_stdio_redirects_stray_prints_away_from_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    server = T022MCPServer()
    orig = server._tool_list_profiles

    def noisy_list_profiles() -> dict[str, Any]:
        print("debug noise that must not hit stdout")
        return orig()

    monkeypatch.setattr(server, "_tool_list_profiles", noisy_list_profiles)

    stdin = io.StringIO(
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "t022_list_profiles", "arguments": {}}}) + "\n"
    )
    stdout = io.StringIO()
    code = serve_stdio(stdin=stdin, stdout=stdout, server=server)
    assert code == 0

    lines = [ln for ln in stdout.getvalue().splitlines() if ln.strip()]
    assert len(lines) == 2
    for ln in lines:
        parsed = json.loads(ln)
        assert parsed["jsonrpc"] == "2.0"
        assert "debug noise" not in ln
