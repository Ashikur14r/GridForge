"""Configuration loading and deterministic hashing utilities."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

REQUIRED_PARAM_KEYS = {
    "value",
    "unit",
    "category",
    "source_or_rationale",
    "sensitivity_range",
}

VALID_EVIDENCE_CATEGORIES = {
    "observed_source_data",
    "derived_feature",
    "engineering_assumption",
    "scenario_parameter",
    "simulation_result",
}


def load_yaml_config(path: str | Path) -> dict[str, Any]:
    """Load a YAML configuration file and return it as a dictionary."""
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"Config file must contain a YAML mapping: {config_path}")
    return data


def config_sha256(config: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest of a configuration dictionary."""
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_parameter_metadata(config: dict[str, Any]) -> list[str]:
    """Validate that every parameter entry declares required metadata and a valid evidence label.

    Returns a list of validation error messages (empty list means valid).
    """
    errors: list[str] = []
    for section_name, section_val in config.items():
        if not isinstance(section_val, dict):
            continue
        for param_name, param_val in section_val.items():
            if not isinstance(param_val, dict):
                errors.append(f"{section_name}.{param_name}: expected metadata mapping")
                continue
            missing = REQUIRED_PARAM_KEYS - set(param_val.keys())
            if missing:
                errors.append(
                    f"{section_name}.{param_name}: missing keys {sorted(missing)}"
                )
            category = param_val.get("category")
            if category not in VALID_EVIDENCE_CATEGORIES:
                errors.append(
                    f"{section_name}.{param_name}: invalid category {category!r}"
                )
    return errors
