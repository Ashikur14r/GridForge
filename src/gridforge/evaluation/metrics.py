"""Evaluation metrics, regret accounting, and paired bootstrap statistics (Phase 7)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PairedBootstrapResult:
    """Paired difference (policy_a - policy_b) with 95% bootstrap confidence interval."""

    policy_a: str
    policy_b: str
    metric: str
    n_scenarios: int
    mean_diff: float
    median_diff: float
    ci_low_95: float
    ci_high_95: float
    pct_a_better: float  # fraction of scenarios where policy_a < policy_b (lower is better)
    excludes_zero: bool


def paired_bootstrap_diff(
    df: pd.DataFrame,
    policy_a: str,
    policy_b: str,
    metric: str,
    n_resamples: int = 2000,
    seed: int = 202699,
) -> PairedBootstrapResult:
    """Compute paired bootstrap 95% CI for `metric(policy_a) - metric(policy_b)`.

    Pairs strictly by `scenario_id` so policies are always compared on identical scenarios.
    """
    a_df = df[df["policy_name"] == policy_a][["scenario_id", metric]].rename(
        columns={metric: "val_a"}
    )
    b_df = df[df["policy_name"] == policy_b][["scenario_id", metric]].rename(
        columns={metric: "val_b"}
    )
    merged = a_df.merge(b_df, on="scenario_id", how="inner")
    if merged.empty:
        raise ValueError(f"No paired scenarios found for {policy_a} vs {policy_b}.")

    diffs = (merged["val_a"] - merged["val_b"]).to_numpy(dtype=np.float64)
    n = len(diffs)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    boot_means = diffs[idx].mean(axis=1)

    ci_low = float(np.quantile(boot_means, 0.025))
    ci_high = float(np.quantile(boot_means, 0.975))
    excludes_zero = bool((ci_low > 0.0) or (ci_high < 0.0))

    return PairedBootstrapResult(
        policy_a=policy_a,
        policy_b=policy_b,
        metric=metric,
        n_scenarios=n,
        mean_diff=float(np.mean(diffs)),
        median_diff=float(np.median(diffs)),
        ci_low_95=ci_low,
        ci_high_95=ci_high,
        pct_a_better=float(100.0 * np.mean(diffs < -1e-6)),
        excludes_zero=excludes_zero,
    )


def summarize_policy_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute full distribution summaries (mean, median, std, p90, p95, worst) per policy."""
    oracle = df[df["policy_name"] == "P4_oracle"][
        ["scenario_id", "total_objective_bdt", "critical_ens_kwh"]
    ].rename(
        columns={
            "total_objective_bdt": "oracle_obj_bdt",
            "critical_ens_kwh": "oracle_crit_ens_kwh",
        }
    )
    joined = df.merge(oracle, on="scenario_id", how="left")
    joined["obj_regret_bdt"] = joined["total_objective_bdt"] - joined["oracle_obj_bdt"]
    joined["crit_ens_regret_kwh"] = joined["critical_ens_kwh"] - joined["oracle_crit_ens_kwh"]

    rows = []
    for pname, grp in joined.groupby("policy_name", sort=False):
        rows.append(
            {
                "policy_name": pname,
                "n_scenarios": len(grp),
                "mean_total_obj_bdt": float(grp["total_objective_bdt"].mean()),
                "median_total_obj_bdt": float(grp["total_objective_bdt"].median()),
                "std_total_obj_bdt": float(grp["total_objective_bdt"].std()),
                "p90_total_obj_bdt": float(grp["total_objective_bdt"].quantile(0.90)),
                "p95_total_obj_bdt": float(grp["total_objective_bdt"].quantile(0.95)),
                "worst_total_obj_bdt": float(grp["total_objective_bdt"].max()),
                "mean_adj_op_cost_bdt": float(grp["adjusted_operating_cost_bdt"].mean()),
                "mean_crit_ens_kwh": float(grp["critical_ens_kwh"].mean()),
                "p95_crit_ens_kwh": float(grp["critical_ens_kwh"].quantile(0.95)),
                "worst_crit_ens_kwh": float(grp["critical_ens_kwh"].max()),
                "crit_ens_pos_scenarios": int((grp["critical_ens_kwh"] > 1e-6).sum()),
                "mean_noncrit_ens_kwh": float(grp["noncritical_ens_kwh"].mean()),
                "mean_gen_runtime_hours": float(grp["gen_runtime_hours"].mean()),
                "mean_fuel_litres": float(grp["fuel_litres"].mean()),
                "mean_gen_starts": float(grp["gen_starts"].mean()),
                "mean_batt_throughput_kwh": float(grp["batt_throughput_kwh"].mean()),
                "mean_regret_bdt": float(grp["obj_regret_bdt"].mean()),
                "p95_regret_bdt": float(grp["obj_regret_bdt"].quantile(0.95)),
                "min_regret_bdt": float(grp["obj_regret_bdt"].min()),
                "total_solver_failures": int(grp["solver_failures"].sum()),
                "mean_solve_ms": float(grp["mean_solve_ms"].mean()),
            }
        )
    return pd.DataFrame(rows)


def find_worst_p3_failure_scenario(
    df: pd.DataFrame,
    p3_name: str = "P3_stoch_mpc",
    reference_name: str = "P1b_tuned_30",
) -> tuple[str, float]:
    """Identify the scenario where `p3_name` performs worst relative to `reference_name`."""
    p3 = df[df["policy_name"] == p3_name][["scenario_id", "total_objective_bdt"]].rename(
        columns={"total_objective_bdt": "p3_obj"}
    )
    ref = df[df["policy_name"] == reference_name][["scenario_id", "total_objective_bdt"]].rename(
        columns={"total_objective_bdt": "ref_obj"}
    )
    merged = p3.merge(ref, on="scenario_id", how="inner")
    merged["p3_minus_ref"] = merged["p3_obj"] - merged["ref_obj"]
    worst_row = merged.sort_values("p3_minus_ref", ascending=False).iloc[0]
    return str(worst_row["scenario_id"]), float(worst_row["p3_minus_ref"])
