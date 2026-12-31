"""Phase 7 tests: paired bootstrap statistics, regret summary, and failure-case selection."""

from __future__ import annotations

import pandas as pd

from gridforge.evaluation.metrics import (
    block_aware_paired_bootstrap_diff,
    find_worst_p3_failure_scenario,
    paired_bootstrap_diff,
    summarize_policy_metrics,
)


def _sample_results_df() -> pd.DataFrame:
    rows = []
    for i in range(20):
        sc_id = f"sc_{i:02d}"
        oracle_obj = 2000.0 + i * 10.0
        p1b_obj = oracle_obj + 100.0
        # P3 beats P1b on 19 scenarios, loses on scenario 19 by +45 BDT
        p3_obj = (oracle_obj + 25.0) if i < 19 else (p1b_obj + 45.0)
        for pname, obj in (
            ("P4_oracle", oracle_obj),
            ("P1b_tuned_35", p1b_obj),
            ("P3_stoch_mpc", p3_obj),
        ):
            rows.append(
                {
                    "scenario_id": sc_id,
                    "policy_name": pname,
                    "total_objective_bdt": obj,
                    "adjusted_operating_cost_bdt": obj,
                    "critical_ens_kwh": 0.0,
                    "noncritical_ens_kwh": 0.0,
                    "gen_runtime_hours": 2,
                    "fuel_litres": 5.0,
                    "gen_starts": 1,
                    "batt_throughput_kwh": 10.0,
                    "solver_failures": 0,
                    "mean_solve_ms": 10.0,
                }
            )
    return pd.DataFrame(rows)


def test_paired_bootstrap_and_failure_case_detection() -> None:
    """Verify paired bootstrap CI excludes zero and worst P3 failure case is detected."""
    df = _sample_results_df()
    res = paired_bootstrap_diff(
        df, "P3_stoch_mpc", "P1b_tuned_35", "total_objective_bdt", n_resamples=1000, seed=42
    )
    assert res.n_scenarios == 20
    assert res.mean_diff < 0.0
    assert res.ci_high_95 < 0.0
    assert res.excludes_zero is True
    assert res.pct_a_better == 95.0

    worst_id, worst_delta = find_worst_p3_failure_scenario(df, "P3_stoch_mpc", "P1b_tuned_35")
    assert worst_id == "sc_19"
    assert worst_delta == 45.0

    summary = summarize_policy_metrics(df)
    assert set(summary["policy_name"]) == {"P4_oracle", "P1b_tuned_35", "P3_stoch_mpc"}
    p3_row = summary[summary["policy_name"] == "P3_stoch_mpc"].iloc[0]
    assert p3_row["min_regret_bdt"] >= 0.0


def test_block_aware_paired_bootstrap_widens_for_shared_blocks() -> None:
    """Block-cluster bootstrap accounts for shared 24h source blocks across scenarios."""
    rows = []
    scenario_blocks: dict[str, list[str]] = {}
    # 20 scenarios built from only 2 strongly correlated block clusters (+100 vs -10)
    for i in range(20):
        sc_id = f"sc_{i:02d}"
        is_cluster_a = i < 10
        diff = 100.0 if is_cluster_a else -10.0
        scenario_blocks[sc_id] = ["blk_A"] if is_cluster_a else ["blk_B"]
        for pname, obj in (("P1b_tuned_30", 2000.0), ("P3_stoch_mpc", 2000.0 + diff)):
            rows.append(
                {
                    "scenario_id": sc_id,
                    "policy_name": pname,
                    "total_objective_bdt": obj,
                }
            )
    df = pd.DataFrame(rows)
    res = block_aware_paired_bootstrap_diff(
        df=df,
        scenario_blocks=scenario_blocks,
        policy_a="P3_stoch_mpc",
        policy_b="P1b_tuned_30",
        metric="total_objective_bdt",
        n_resamples=2000,
        seed=7,
        practical_threshold=25.0,
    )
    assert res.n_scenarios == 20
    assert res.n_distinct_blocks == 2
    assert res.block_ci_low_95 <= res.mean_diff <= res.block_ci_high_95
    assert res.exceeds_practical_threshold is True
    # Shared-block CI must be substantially wider than naive i.i.d. scenario CI
    block_width = res.block_ci_high_95 - res.block_ci_low_95
    scen_width = res.scenario_ci_high_95 - res.scenario_ci_low_95
    assert block_width > scen_width
