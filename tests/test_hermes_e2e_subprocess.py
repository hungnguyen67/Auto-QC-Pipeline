from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mcp_server_subprocess_e2e_initialize_list_and_run_qc() -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")

    proc = subprocess.Popen(
        [sys.executable, "-m", "qc_engine.mcp_server"],
        cwd=str(ROOT),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )

    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "t022_run_qc",
                "arguments": {"preset_id": "demo_a_sample", "max_findings": 10},
            },
        },
    ]

    t0 = time.monotonic()
    stdout_text, stderr_text = proc.communicate(
        input="\n".join(json.dumps(r) for r in requests) + "\n",
        timeout=10,
    )
    elapsed = time.monotonic() - t0

    assert proc.returncode == 0, f"stderr={stderr_text}"
    assert elapsed < 5.0

    lines = [ln for ln in stdout_text.splitlines() if ln.strip()]
    assert len(lines) == 3

    init_msg = json.loads(lines[0])
    assert init_msg["id"] == 1
    assert init_msg["result"]["serverInfo"]["name"] == "t022-autoqc"

    list_msg = json.loads(lines[1])
    assert list_msg["id"] == 2
    assert len(list_msg["result"]["tools"]) == 4

    run_msg = json.loads(lines[2])
    assert run_msg["id"] == 3
    assert run_msg["result"]["isError"] is False
    run_payload = json.loads(run_msg["result"]["content"][0]["text"])
    assert run_payload["gate_decision"] == "REWORK"
    assert run_payload["summary"]["error_count"] >= 1
