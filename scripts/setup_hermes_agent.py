"""Safe, idempotent installer registering T022 Auto-QC MCP, Skill, and LLM/LocalAI config into Hermes Agent."""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Optional

import httpx
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_SOURCE_PATH = REPO_ROOT / "integrations" / "hermes" / "t022-autoqc" / "SKILL.md"


def normalize_openai_base_url(url: str) -> str:
    """Normalize an OpenAI-compatible base URL (LocalAI / Ollama / vLLM / OpenRouter) to end with /v1."""
    cleaned = (url or "").strip().rstrip("/")
    if not cleaned:
        raise ValueError("Provider base URL must not be empty.")
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError("Provider base URL must start with http:// or https://")
    if not cleaned.endswith("/v1"):
        cleaned = f"{cleaned}/v1"
    return cleaned


def probe_llm_endpoint(
    base_url: str,
    api_key: str = "local",
    timeout_s: float = 10.0,
    transport: Optional[httpx.BaseTransport] = None,
) -> dict[str, Any]:
    """Verify reachability of a LocalAI / OpenAI-compatible /v1/models endpoint."""
    normalized = normalize_openai_base_url(base_url)
    headers: dict[str, str] = {}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    with httpx.Client(timeout=timeout_s, transport=transport) as client:
        resp = client.get(f"{normalized}/models", headers=headers)
        resp.raise_for_status()
        data = resp.json()
    raw_models = data.get("data", []) if isinstance(data, dict) else []
    model_ids = [str(m.get("id")) for m in raw_models if isinstance(m, dict) and m.get("id")]
    return {
        "ok": True,
        "base_url": normalized,
        "models_count": len(model_ids),
        "models": model_ids[:20],
    }


def _resolve_api_key(api_key: Optional[str], provider_url: Optional[str]) -> str:
    if api_key is not None and api_key.strip():
        return api_key.strip()
    for env_name in ("HERMES_API_KEY", "LOCALAI_API_KEY", "OPENAI_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    return "local" if provider_url else ""


def configure_hermes(
    hermes_home: Path,
    repo_root: Path = REPO_ROOT,
    python_executable: str = sys.executable,
    dry_run: bool = False,
    *,
    provider_url: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    provider_name: str = "LocalAI / Custom OpenAI",
    context_length: int = 32768,
    extra_data_roots: Optional[str] = None,
) -> dict[str, Any]:
    """Merge T022 Auto-QC MCP server, skill, and optional LocalAI/API-key provider into Hermes config."""
    hermes_home = hermes_home.expanduser().resolve()
    repo_root = repo_root.expanduser().resolve()
    config_path = hermes_home / "config.yaml"
    backup_path = hermes_home / "config.yaml.bak"
    skill_src = repo_root / "integrations" / "hermes" / "t022-autoqc" / "SKILL.md"
    skill_dst = hermes_home / "skills" / "t022-autoqc" / "SKILL.md"

    if not skill_src.is_file():
        raise FileNotFoundError(f"Skill source not found: {skill_src}")

    if config_path.is_file():
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        cfg: dict[str, Any] = dict(loaded) if isinstance(loaded, dict) else {}
    else:
        cfg = {}

    mcp_servers = cfg.get("mcp_servers")
    if not isinstance(mcp_servers, dict):
        mcp_servers = {}
        cfg["mcp_servers"] = mcp_servers

    mcp_env: dict[str, str] = {"PYTHONPATH": str(repo_root / "src")}
    if extra_data_roots and extra_data_roots.strip():
        mcp_env["T022_EXTRA_DATA_ROOTS"] = extra_data_roots.strip()

    mcp_servers["t022_autoqc"] = {
        "command": python_executable,
        "args": ["-m", "qc_engine.mcp_server"],
        "cwd": str(repo_root),
        "env": mcp_env,
    }

    # Optional LLM provider configuration (LocalAI localhost/LAN or API-key OpenAI-compatible endpoint)
    if provider_url or model or api_key:
        resolved_key = _resolve_api_key(api_key, provider_url)
        normalized_url = normalize_openai_base_url(provider_url) if provider_url else None
        model_id = (model or "").strip() or (
            cfg.get("model", {}).get("default")
            if isinstance(cfg.get("model"), dict)
            else None
        ) or "gpt-4o-mini"

        model_block = cfg.get("model")
        if not isinstance(model_block, dict):
            model_block = {}
            cfg["model"] = model_block

        if normalized_url:
            model_block["provider"] = "custom"
            model_block["base_url"] = normalized_url
        model_block["default"] = model_id
        if resolved_key:
            model_block["api_key"] = resolved_key
        model_block["context_length"] = int(context_length)

        if normalized_url:
            providers_block = cfg.get("providers")
            if not isinstance(providers_block, dict):
                providers_block = {}
                cfg["providers"] = providers_block
            custom_block = providers_block.get("custom")
            if not isinstance(custom_block, dict):
                custom_block = {}
            custom_models = custom_block.get("models")
            if not isinstance(custom_models, dict):
                custom_models = {}
            custom_models[model_id] = {
                "display_name": model_id,
                "context_length": int(context_length),
                "vision": False,
            }
            custom_block.update(
                {
                    "name": provider_name,
                    "base_url": normalized_url,
                    "api_key": resolved_key or "local",
                    "transport": "openai_chat",
                    "api_mode": "chat_completions",
                    "discover_models": True,
                    "default_model": model_id,
                    "context_length": int(context_length),
                    "models": custom_models,
                }
            )
            providers_block["custom"] = custom_block

    backup_created = False
    if not dry_run:
        hermes_home.mkdir(parents=True, exist_ok=True)
        if config_path.is_file():
            shutil.copy2(config_path, backup_path)
            backup_created = True
        config_path.write_text(
            yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        skill_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(skill_src, skill_dst)

    return {
        "dry_run": dry_run,
        "config_path": str(config_path),
        "backup_path": str(backup_path) if backup_created else None,
        "skill_path": str(skill_dst),
        "config": cfg,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Configure NousResearch Hermes Agent for T022 Auto-QC (MCP + Skill + API key / LocalAI).",
    )
    parser.add_argument(
        "--hermes-home",
        type=Path,
        default=Path.home() / ".hermes",
        help="Path to Hermes Agent home directory (default: ~/.hermes).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview resulting config without writing any files.",
    )
    parser.add_argument(
        "--provider-url",
        default=None,
        help="OpenAI-compatible base URL (e.g., http://127.0.0.1:8081/v1 or http://192.168.1.50:8080/v1 for LAN LocalAI).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model ID served by LocalAI or API provider (e.g., qwen2.5-14b-instruct, gpt-4o-mini).",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key (or set HERMES_API_KEY / LOCALAI_API_KEY / OPENAI_API_KEY; defaults to 'local' for LocalAI).",
    )
    parser.add_argument(
        "--provider-name",
        default="LocalAI / Custom OpenAI",
        help="Display name for the custom provider in Hermes.",
    )
    parser.add_argument(
        "--context-length",
        type=int,
        default=32768,
        help="Context window length for the configured model (default: 32768).",
    )
    parser.add_argument(
        "--extra-data-roots",
        default=None,
        help="Optional extra allowed data directories (pathsep-separated) for T022 MCP sandbox.",
    )
    parser.add_argument(
        "--test-llm",
        action="store_true",
        help="Ping GET <provider-url>/models to verify LocalAI / API connectivity before saving.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if args.test_llm:
        if not args.provider_url:
            print("Error: --test-llm requires --provider-url", file=sys.stderr)
            return 1
        resolved_key = _resolve_api_key(args.api_key, args.provider_url)
        try:
            probe = probe_llm_endpoint(args.provider_url, api_key=resolved_key)
            print(
                f"LLM endpoint OK: {probe['base_url']} "
                f"(models_count={probe['models_count']}, sample={probe['models'][:5]})"
            )
        except Exception as exc:
            print(f"Error: Failed to reach LLM endpoint: {exc}", file=sys.stderr)
            return 1

    result = configure_hermes(
        hermes_home=args.hermes_home,
        repo_root=REPO_ROOT,
        python_executable=sys.executable,
        dry_run=args.dry_run,
        provider_url=args.provider_url,
        model=args.model,
        api_key=args.api_key,
        provider_name=args.provider_name,
        context_length=args.context_length,
        extra_data_roots=args.extra_data_roots,
    )

    if args.dry_run:
        print("# DRY-RUN PREVIEW (no files written)")
        print(yaml.safe_dump(result["config"], sort_keys=False, allow_unicode=True))
    else:
        print(f"Updated Hermes config: {result['config_path']}")
        if result["backup_path"]:
            print(f"Backup created: {result['backup_path']}")
        print(f"Installed skill: {result['skill_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
