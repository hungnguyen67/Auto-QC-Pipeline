from __future__ import annotations

import sys
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.setup_hermes_agent import (  # noqa: E402
    configure_hermes,
    normalize_openai_base_url,
    probe_llm_endpoint,
)


def test_skill_markdown_has_valid_frontmatter_and_all_four_tool_names() -> None:
    skill_path = ROOT / "integrations" / "hermes" / "t022-autoqc" / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    parts = text.split("---\n", 2)
    assert len(parts) == 3
    meta = yaml.safe_load(parts[1])
    assert meta["name"] == "t022-autoqc"
    assert meta["description"]

    for tool_name in (
        "t022_list_profiles",
        "t022_run_qc",
        "t022_inspect_finding",
        "t022_acknowledge_warning",
    ):
        assert tool_name in text
    assert "Quy tắc #6" in text or "Read-Only" in text


def test_configure_hermes_initializes_empty_or_missing_config(tmp_path: Path) -> None:
    hermes_home = tmp_path / ".hermes"
    res = configure_hermes(hermes_home=hermes_home, repo_root=ROOT, python_executable="/usr/bin/python3")

    cfg_path = hermes_home / "config.yaml"
    skill_dst = hermes_home / "skills" / "t022-autoqc" / "SKILL.md"
    assert cfg_path.is_file()
    assert skill_dst.is_file()
    assert res["backup_path"] is None

    loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    t022 = loaded["mcp_servers"]["t022_autoqc"]
    assert t022["command"] == "/usr/bin/python3"
    assert t022["args"] == ["-m", "qc_engine.mcp_server"]
    assert t022["cwd"] == str(ROOT.resolve())
    assert t022["env"]["PYTHONPATH"] == str((ROOT / "src").resolve())


def test_configure_hermes_preserves_existing_keys_and_creates_backup(tmp_path: Path) -> None:
    hermes_home = tmp_path / ".hermes"
    hermes_home.mkdir(parents=True)
    cfg_path = hermes_home / "config.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "model": "nous-hermes-3",
                "mcp_servers": {"other_tool": {"command": "node", "args": ["index.js"]}},
            }
        ),
        encoding="utf-8",
    )

    res1 = configure_hermes(hermes_home=hermes_home, repo_root=ROOT)
    assert res1["backup_path"] == str(hermes_home / "config.yaml.bak")
    assert (hermes_home / "config.yaml.bak").is_file()

    # Run a second time to confirm idempotency
    configure_hermes(hermes_home=hermes_home, repo_root=ROOT)
    loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert loaded["model"] == "nous-hermes-3"
    assert loaded["mcp_servers"]["other_tool"] == {"command": "node", "args": ["index.js"]}
    assert "t022_autoqc" in loaded["mcp_servers"]


def test_configure_hermes_dry_run_writes_nothing(tmp_path: Path) -> None:
    hermes_home = tmp_path / ".hermes"
    res = configure_hermes(hermes_home=hermes_home, repo_root=ROOT, dry_run=True)
    assert res["dry_run"] is True
    assert not hermes_home.exists()
    assert "t022_autoqc" in res["config"]["mcp_servers"]


def test_configure_hermes_supports_remote_lan_localai_and_api_key(tmp_path: Path) -> None:
    hermes_home = tmp_path / ".hermes"
    res = configure_hermes(
        hermes_home=hermes_home,
        repo_root=ROOT,
        provider_url="http://192.168.1.50:8080",
        model="qwen2.5-14b-instruct",
        api_key="sk-localai-secret",
        context_length=65536,
    )
    cfg = res["config"]
    assert cfg["model"]["provider"] == "custom"
    assert cfg["model"]["base_url"] == "http://192.168.1.50:8080/v1"
    assert cfg["model"]["default"] == "qwen2.5-14b-instruct"
    assert cfg["model"]["api_key"] == "sk-localai-secret"
    assert cfg["model"]["context_length"] == 65536
    assert cfg["providers"]["custom"]["base_url"] == "http://192.168.1.50:8080/v1"
    assert cfg["providers"]["custom"]["discover_models"] is True
    assert normalize_openai_base_url("http://192.168.1.50:8080/v1/") == "http://192.168.1.50:8080/v1"


def test_llm_endpoint_probe_reads_models_list() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == httpx.URL("http://192.168.1.50:8080/v1/models")
        assert request.headers.get("Authorization") == "Bearer test-key"
        return httpx.Response(200, json={"data": [{"id": "qwen2.5-14b-instruct"}, {"id": "llama-3.1-8b"}]})

    probe = probe_llm_endpoint(
        "http://192.168.1.50:8080",
        api_key="test-key",
        transport=httpx.MockTransport(handler),
    )
    assert probe["ok"] is True
    assert probe["models_count"] == 2
    assert "qwen2.5-14b-instruct" in probe["models"]
