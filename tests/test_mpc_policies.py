"""Phase 5 & 6 tests: P2 & P3 causality/zero-leakage, determinism, CVaR, and non-negative regret."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from gridforge.config import load_yaml_config
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import (
    MPCConfig,
    run_p2_deterministic_mpc,
    run_p3_stochastic_mpc,
)
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import Scenario
from gridforge.simulation.simulator import SimParams

REPO_ROOT = Path(__file__).resolve().parents[1]


def _setup() -> tuple[SimParams, ForecastModel]:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    params = SimParams.from_configs(base_cfg, exp_cfg)
    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    return params, fmodel


def _make_sc(
    grid: list[bool],
    crit: list[float],
    nc: list[float],
    scenario_id: str,
) -> Scenario:
    n = len(grid)
    c_arr = np.array(crit, dtype=np.float64)
    n_arr = np.array(nc, dtype=np.float64)
    return Scenario(
        scenario_id=scenario_id,
        family="mpc_test",
        split="val",
        mapping_level="medium",
        seed=7,
        source_block_ids=("unit",),
        hours=n,
        hour_of_day=np.array([(10 + t) % 24 for t in range(n)], dtype=np.int8),
        total_load_kw=c_arr + n_arr,
        critical_load_kw=c_arr,
        noncritical_load_kw=n_arr,
        grid_available=np.array(grid, dtype=bool),
        stress_regime=np.array([0 if g else 2 for g in grid], dtype=np.int8),
        stress_score=np.array([0.0 if g else 1.0 for g in grid], dtype=np.float64),
    )


def test_p2_and_p3_zero_future_leakage_and_determinism() -> None:
    """Mutating future steps t >= 4 MUST NOT change P2 or P3 decisions at t < 4."""
    params, fmodel = _setup()
    # Two scenarios identical for t=0..3, radically different for t=4..11
    sc_a = _make_sc(
        grid=[True, False, False, True, True, True, True, True, True, True, True, True],
        crit=[1.2] * 12,
        nc=[1.8] * 12,
        scenario_id="mpc_leak_a",
    )
    sc_b = _make_sc(
        grid=[True, False, False, True, False, False, False, False, False, False, False, False],
        crit=[1.2, 1.2, 1.2, 1.2, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5, 2.5],
        nc=[1.8, 1.8, 1.8, 1.8, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5, 3.5],
        scenario_id="mpc_leak_b",
    )

    p2_cfg = MPCConfig(name="P2_mpc", horizon_hours=8)
    ep2_a1, diag2_a = run_p2_deterministic_mpc(sc_a, fmodel, params, p2_cfg)
    ep2_a2, _ = run_p2_deterministic_mpc(sc_a, fmodel, params, p2_cfg)
    ep2_b, _ = run_p2_deterministic_mpc(sc_b, fmodel, params, p2_cfg)

    assert diag2_a.solver_failures == 0
    assert ep2_a1.total_objective_bdt == ep2_a2.total_objective_bdt
    for t in range(4):
        assert ep2_a1.records[t] == ep2_b.records[t]

    p3_cfg = MPCConfig(name="P3_stoch", horizon_hours=8, n_scenarios=6, policy_seed=42)
    ep3_a1, diag3_a = run_p3_stochastic_mpc(sc_a, fmodel, params, p3_cfg)
    ep3_a2, _ = run_p3_stochastic_mpc(sc_a, fmodel, params, p3_cfg)
    ep3_b, _ = run_p3_stochastic_mpc(sc_b, fmodel, params, p3_cfg)

    assert diag3_a.solver_failures == 0
    assert ep3_a1.total_objective_bdt == ep3_a2.total_objective_bdt
    for t in range(4):
        assert ep3_a1.records[t] == ep3_b.records[t]


def test_p2_p3_and_p3_cvar_non_negative_regret_vs_oracle() -> None:
    """P2, P3, and P3+CVaR must all execute feasibly with non-negative regret vs P4."""
    params, fmodel = _setup()
    sc = _make_sc(
        grid=[True, True, False, False, False, False, True, True, False, False, True, True],
        crit=[1.2] * 12,
        nc=[2.2] * 12,
        scenario_id="mpc_regret_check",
    )

    ep_oracle, _ = run_p4_oracle(sc, params)
    ep_p2, d2 = run_p2_deterministic_mpc(sc, fmodel, params, MPCConfig(name="P2", horizon_hours=8))
    ep_p3, d3 = run_p3_stochastic_mpc(
        sc, fmodel, params, MPCConfig(name="P3", horizon_hours=8, n_scenarios=6, cvar_weight=0.0)
    )
    ep_p3c, d3c = run_p3_stochastic_mpc(
        sc,
        fmodel,
        params,
        MPCConfig(name="P3_cvar", horizon_hours=8, n_scenarios=6, cvar_weight=0.3),
    )

    for ep, diag in ((ep_p2, d2), (ep_p3, d3), (ep_p3c, d3c)):
        assert diag.solver_failures == 0
        assert ep.total_objective_bdt - ep_oracle.total_objective_bdt >= -1e-4
        assert all(abs(r.energy_balance_residual_kw) < 1e-9 for r in ep.records)
