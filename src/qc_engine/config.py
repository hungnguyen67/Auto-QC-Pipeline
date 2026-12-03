from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import yaml

REQUIRED_TOP_LEVEL_KEYS: tuple[str, ...] = ("dataset", "gate", "profiles", "rules")


@dataclass
class QCConfig:
    """Parsed AutoQC YAML configuration and integrity metadata."""

    raw: dict[str, Any]
    config_sha256: str
    dataset: dict[str, Any]
    gate: dict[str, Any]
    class_alias_map: dict[str, str]
    profiles: dict[str, Any]
    rules: dict[str, Any]

    def get_profile(self, profile_name: Optional[str] = None) -> dict[str, Any]:
        """Return configuration dictionary for the requested or default dataset profile."""
        name = profile_name if profile_name is not None else self.dataset.get("profile")
        if not isinstance(name, str) or not name:
            raise ValueError("Dataset profile name is missing or invalid")
        if name not in self.profiles:
            raise KeyError(f"Unknown QC profile: {name!r}")
        profile = self.profiles[name]
        if not isinstance(profile, dict):
            raise ValueError(f"Profile {name!r} must be a mapping")
        return profile

    def get_rule(self, rule_name: str) -> dict[str, Any]:
        """Return rule configuration dictionary, or empty dict if not configured."""
        rule = self.rules.get(rule_name)
        if rule is None:
            return {}
        if not isinstance(rule, dict):
            raise ValueError(f"Rule {rule_name!r} must be a mapping")
        return rule


def _require_mapping(data: dict[str, Any], key: str) -> dict[str, Any]:
    if key not in data:
        raise ValueError(f"Missing required top-level config key: {key!r}")
    value = data[key]
    if not isinstance(value, dict):
        raise ValueError(f"Top-level config key {key!r} must be a mapping")
    return value


def load_config(config_path: str | Path) -> QCConfig:
    """Load and validate a UTF-8 YAML AutoQC configuration file."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    if not path.is_file():
        raise FileNotFoundError(f"Config path is not a file: {path}")

    raw_bytes = path.read_bytes()
    config_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        raw_text = raw_bytes.decode("utf-8")
        parsed = yaml.safe_load(raw_text)
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"Invalid YAML configuration in {path}: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ValueError(f"Config root in {path} must be a YAML mapping")

    sections = {key: _require_mapping(parsed, key) for key in REQUIRED_TOP_LEVEL_KEYS}

    raw_aliases = parsed.get("class_alias_map")
    if raw_aliases is None:
        class_alias_map: dict[str, str] = {}
    elif isinstance(raw_aliases, dict):
        class_alias_map = {str(k): str(v) for k, v in raw_aliases.items()}
    else:
        raise ValueError("Top-level config key 'class_alias_map' must be a mapping")

    return QCConfig(
        raw=parsed,
        config_sha256=config_sha256,
        dataset=sections["dataset"],
        gate=sections["gate"],
        class_alias_map=class_alias_map,
        profiles=sections["profiles"],
        rules=sections["rules"],
    )
