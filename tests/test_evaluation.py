"""Phase 7 tests: paired bootstrap statistics, regret summary, and failure-case selection."""

from __future__ import annotations

import pandas as pd

from gridforge.evaluation.metrics import (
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
        for pname, obj in (("P4_oracle", oracle_obj), ("P1b_tuned_35", p1b_obj), ("P3_stoch_mpc", p3_obj)):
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
