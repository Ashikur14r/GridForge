"""Scaffold and configuration integrity tests (Phase 0 / Level 0 gate)."""

import importlib
from pathlib import Path

import gridforge
from gridforge.config import config_sha256, load_yaml_config, validate_parameter_metadata

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILES = [
    REPO_ROOT / "configs" / "base_case.yaml",
    REPO_ROOT / "configs" / "stress_scenarios.yaml",
    REPO_ROOT / "configs" / "experiment.yaml",
    REPO_ROOT / "configs" / "v1_5_research.yaml",
]


def test_package_importable() -> None:
    """Core package and all architectural layers must be importable."""
    pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{gridforge.__version__}"' in pyproject_text
    for layer in (
        "data",
        "features",
        "scenarios",
        "simulation",
        "policies",
        "evaluation",
        "visualization",
    ):
        mod = importlib.import_module(f"gridforge.{layer}")
        assert mod is not None


def test_configs_valid_and_labeled() -> None:
    """Every config file must load cleanly and declare metadata + evidence labels."""
    for cfg_path in CONFIG_FILES:
        cfg = load_yaml_config(cfg_path)
        errors = validate_parameter_metadata(cfg)
        assert not errors, f"Config validation errors in {cfg_path.name}: {errors}"


def test_config_hash_is_deterministic() -> None:
    """Identical configs must produce identical SHA-256 hashes regardless of key order."""
    cfg_a = {"b": 1, "a": {"y": 2, "x": 3}}
    cfg_b = {"a": {"x": 3, "y": 2}, "b": 1}
    assert config_sha256(cfg_a) == config_sha256(cfg_b)
    assert len(config_sha256(cfg_a)) == 64
