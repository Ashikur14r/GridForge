"""Integrity checks for the pre-registered v1.3 exploratory addendum artifacts."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
V13_DIR = REPO_ROOT / "reports" / "experiment_results" / "v1_3_exploratory"


def test_v1_3_exploratory_artifacts_clean_and_separate() -> None:
    """v1.3 must use fresh seeds distinct from 202699, have 0 solver failures, and valid CSVs."""
    meta = json.loads((V13_DIR / "metadata.json").read_text(encoding="utf-8"))
    assert meta["total_solver_failures"] == 0
    assert meta["val_seed"] != 202699
    assert meta["exp_ab_seed"] != 202699
    assert meta["exp_c_seed"] != 202699
    assert meta["separate_from_frozen_run"] == "run_b160db1a"
    assert meta["cited_prices_dec_2026"]["grid_tariff_bdt_per_kwh"] == 16.13
    assert meta["cited_prices_dec_2026"]["diesel_price_bdt_per_litre"] == 135.0

    for fname in (
        "val_tuning_summary.csv",
        "exp_a_summary.csv",
        "exp_a_paired_cis.csv",
        "exp_b_summary.csv",
        "exp_b_paired_cis.csv",
        "exp_c_24kwh_54_summary.csv",
        "exp_c_24kwh_54_paired_cis.csv",
    ):
        df = pd.read_csv(V13_DIR / fname)
        assert not df.empty, f"Empty v1.3 artifact: {fname}"
        if "paired_cis" in fname:
            assert len(df) == len(df.drop_duplicates(subset=["policy_a", "policy_b", "metric"]))
