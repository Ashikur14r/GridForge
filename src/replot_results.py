"""Regenerate Plots 5-10 offline from a saved experiment run directory."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from gridforge.visualization.plots import (
    plot_cost_vs_ens_pareto,
    plot_dispatch_timeline,
    plot_metric_distributions,
    plot_regret_distributions,
    plot_sensitivity_tornado,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if len(sys.argv) > 1:
        run_dir = Path(sys.argv[1])
    else:
        runs = sorted((REPO_ROOT / "reports" / "experiment_results").glob("run_*"))
        if not runs:
            raise FileNotFoundError("No saved run_* directories found under reports/experiment_results/")
        run_dir = runs[-1]

    fig_dir = REPO_ROOT / "reports" / "figures"
    results_df = pd.read_csv(run_dir / "scenario_results.csv")
    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    sens_df = pd.read_csv(run_dir / "sensitivity_results.csv")
    tl = json.loads((run_dir / "selected_timelines.json").read_text(encoding="utf-8"))
    fm = tl["failure_case_meta"]

    plot_dispatch_timeline(
        tl["example_high_stress"],
        fig_dir / "05_example_dispatch_timeline.png",
        f"Example High-Stress Dispatch ({tl['example_high_stress']['scenario_id']})",
    )
    plot_cost_vs_ens_pareto(summary_df, fig_dir / "06_cost_vs_ens_pareto.png")
    plot_metric_distributions(results_df, fig_dir / "07_policy_metric_distributions.png")
    plot_regret_distributions(results_df, fig_dir / "08_regret_distributions.png")
    plot_sensitivity_tornado(sens_df, fig_dir / "09_sensitivity_tornado.png")
    plot_dispatch_timeline(
        tl["p3_failure_case"],
        fig_dir / "10_p3_failure_case_timeline.png",
        f"P3 Failure Case vs {fm['reference_policy']} ({fm['scenario_id']}, delta={fm['p3_minus_ref_bdt']:+.1f} BDT)",
    )
    print(f"Re-rendered Plots 5-10 from {run_dir} -> {fig_dir}")


if __name__ == "__main__":
    main()
