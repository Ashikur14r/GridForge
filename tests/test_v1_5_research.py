"""Tests for v1.5 causal hybrid MPC policy and pre-registered research artifacts."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from gridforge.config import load_yaml_config
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import MPCConfig, run_p3_hybrid_mpc
from gridforge.scenarios.generator import Scenario
from gridforge.simulation.simulator import SimParams

REPO_ROOT = Path(__file__).resolve().parents[1]
V15_DIR = REPO_ROOT / "reports" / "experiment_results" / "v1_5_research"


def _make_scenario(grid: list[bool], regimes: list[int]) -> Scenario:
    n = len(grid)
    crit = np.full(n, 1.0, dtype=np.float64)
    nc = np.full(n, 1.5, dtype=np.float64)
    return Scenario(
        scenario_id="hyb_causality_test",
        family="test",
        split="val",
        mapping_level="medium",
        seed=42,
        source_block_ids=("blk_0",),
        hours=n,
        hour_of_day=np.array([(9 + t) % 24 for t in range(n)], dtype=np.int8),
        total_load_kw=crit + nc,
        critical_load_kw=crit,
        noncritical_load_kw=nc,
        grid_available=np.array(grid, dtype=bool),
        stress_regime=np.array(regimes, dtype=np.int8),
        stress_score=np.array([0.1 if r == 0 else 0.9 for r in regimes], dtype=np.float64),
    )


def test_p3_hybrid_mpc_is_strictly_causal() -> None:
    """Perturbing future grid availability/regimes (t > 5) must not alter steps 0..5."""
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    params = SimParams.from_configs(base_cfg, exp_cfg)
    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    cfg = MPCConfig(name="P3_hybrid", horizon_hours=6, n_scenarios=4, policy_seed=77)

    sc_a = _make_scenario(
        [True, True, False, False, True, True, True, True, True, True, True, True],
        [0, 0, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0],
    )
    sc_b = _make_scenario(
        [True, True, False, False, True, True, False, False, False, False, False, False],
        [0, 0, 2, 2, 0, 0, 2, 2, 2, 2, 2, 2],
    )

    ep_a, d_a = run_p3_hybrid_mpc(sc_a, fmodel, params, cfg, soc_guard_fraction=0.35)
    ep_b, d_b = run_p3_hybrid_mpc(sc_b, fmodel, params, cfg, soc_guard_fraction=0.35)
    assert d_a.solver_failures == 0 and d_b.solver_failures == 0
    assert d_a.fallback_steps >= 2  # stress_regime == 2 steps triggered causal guard

    for t in range(6):
        ra = ep_a.records[t]
        rb = ep_b.records[t]
        assert np.isclose(ra.grid_import_kw, rb.grid_import_kw)
        assert ra.gen_on == rb.gen_on
        assert np.isclose(ra.gen_power_kw, rb.gen_power_kw)
        assert np.isclose(ra.soc_end_kwh, rb.soc_end_kwh)


def test_v1_5_research_artifacts_and_report_parity() -> None:
    """Verify v1.5 fresh-seed isolation, CSV completeness, and report presence."""
    meta = json.loads((V15_DIR / "metadata.json").read_text(encoding="utf-8"))
    assert meta["core_solver_failures"] == 0
    assert meta["separate_from_frozen_runs"] == ["run_b160db1a", "v1_3_exploratory"]
    seeds = meta["seeds"]
    all_seeds = [
        seeds["val_seed"],
        seeds["diag_seed"],
        seeds["hybrid_test_seed"],
        seeds["sweep_n54_seed"],
        seeds["arch_test_seed"],
        *seeds["p1b_val_seeds"],
    ]
    assert 202699 not in all_seeds
    assert all(s not in {202701, 202703, 202704} for s in all_seeds)

    for fname in (
        "study1_terminal_soc.csv",
        "study2_integrality_gap.csv",
        "study3_ensemble_k_seed.csv",
        "study4_p1b_validation_stability.csv",
        "study5_hybrid_val.csv",
        "study5_hybrid_test_summary.csv",
        "study5_hybrid_paired_cis.csv",
        "study6_n54_sensitivities.csv",
        "study7_archetypes_horizons.csv",
        "study8_capex_payback.csv",
    ):
        df = pd.read_csv(V15_DIR / fname)
        assert not df.empty, f"Empty v1.5 CSV: {fname}"

    report = (REPO_ROOT / "reports" / "V1_5_RESEARCH_REPORT.md").read_text(encoding="utf-8")
    assert "Study 8" in report and "engineering_assumption" in report
    assert (REPO_ROOT / "reports" / "figures" / "12_v1_5_research_summary.png").exists()
