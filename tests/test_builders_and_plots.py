"""Unit tests for dashboard table builders, publication plotters, and causal stress features."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from dashboard.tables import (
    build_assumptions_rows,
    build_failure_breakdown_html,
    build_paired_table_html,
    build_solver_timing_html,
    build_strategy_guide_cards,
    df_to_html_table,
    humanize_key,
    strategy_meta,
)
from gridforge.features.stress import build_stress_dataset
from gridforge.visualization.plots import (
    plot_cost_vs_ens_pareto,
    plot_dispatch_timeline,
    plot_metric_distributions,
    plot_regret_distributions,
    plot_sensitivity_tornado,
)


def test_dashboard_tables_helpers_and_builders() -> None:
    assert humanize_key("crit_ens_kwh") == "Crit ENS kWh"
    assert strategy_meta("P1b_tuned_30")["tag"] == "Practical Default"
    assert "Research Arm" in strategy_meta("P3_stoch_mpc")["tag"]
    assert strategy_meta("P99_custom")["code"] == "P99_custom"

    cfg = {
        "battery": {
            "capacity_kwh": {
                "value": 12.0,
                "unit": "kWh",
                "category": "scenario_parameter",
                "source_or_rationale": "Nominal pack",
            }
        }
    }
    assump_html = build_assumptions_rows(cfg)
    assert "scenario_parameter" in assump_html and "12.0" in assump_html

    summary_df = pd.DataFrame(
        [
            {
                "policy_name": "P1b_tuned_30",
                "mean_total_obj_bdt": 2500.0,
                "mean_crit_ens_kwh": 0.001,
                "crit_ens_pos_scenarios": 1,
                "mean_gen_runtime_hours": 2.0,
                "mean_gen_starts": 0.5,
            },
            {
                "policy_name": "P3_stoch_mpc",
                "mean_total_obj_bdt": 2530.0,
                "mean_crit_ens_kwh": 0.008,
                "crit_ens_pos_scenarios": 3,
                "mean_gen_runtime_hours": 3.0,
                "mean_gen_starts": 1.0,
            },
        ]
    )
    tbl = df_to_html_table(summary_df, map_strategy_cols={"policy_name"}, caption="Test summary")
    assert "style=" not in tbl and "<caption" in tbl and "scope='col'" in tbl
    cards = build_strategy_guide_cards(summary_df, n_sc=10)
    assert "Practical Default" in cards and "Research Arm" in cards

    paired_df = pd.DataFrame(
        [
            {
                "policy_a": "P3_stoch_mpc",
                "policy_b": "P1b_tuned_30",
                "metric": "total_objective_bdt",
                "mean_diff": 30.0,
                "ci_low_95": 10.0,
                "ci_high_95": 50.0,
                "pct_a_better": 45.0,
                "excludes_zero": True,
            },
            {
                "policy_a": "P3_stoch_mpc",
                "policy_b": "P2_det_mpc",
                "metric": "total_objective_bdt",
                "mean_diff": -150.0,
                "ci_low_95": -190.0,
                "ci_high_95": -110.0,
                "pct_a_better": 70.0,
                "excludes_zero": True,
            },
        ]
    )
    paired_html = build_paired_table_html(paired_df)
    assert "Mean ≥ 25 (CI straddles)" in paired_html
    assert "Full CI ≥ 25 BDT" in paired_html

    res_df = pd.DataFrame(
        [
            {
                "scenario_id": "sc1",
                "policy_name": "P1b_tuned_30",
                "grid_cost_bdt": 100.0,
                "diesel_cost_bdt": 200.0,
                "degradation_cost_bdt": 20.0,
                "gen_start_cost_bdt": 50.0,
                "operating_cost_bdt": 370.0,
                "terminal_soc_adjustment_bdt": 0.0,
                "adjusted_operating_cost_bdt": 370.0,
                "unserved_penalty_bdt": 0.0,
                "total_objective_bdt": 370.0,
                "fuel_litres": 2.0,
                "batt_throughput_kwh": 5.0,
                "gen_starts": 1,
                "gen_runtime_hours": 2,
                "noncritical_ens_kwh": 0.0,
                "mean_solve_ms": 0.0,
                "solver_failures": 0,
                "fallback_steps": 0,
            },
            {
                "scenario_id": "sc1",
                "policy_name": "P3_stoch_mpc",
                "grid_cost_bdt": 80.0,
                "diesel_cost_bdt": 300.0,
                "degradation_cost_bdt": 12.0,
                "gen_start_cost_bdt": 100.0,
                "operating_cost_bdt": 492.0,
                "terminal_soc_adjustment_bdt": 5.0,
                "adjusted_operating_cost_bdt": 497.0,
                "unserved_penalty_bdt": 10.0,
                "total_objective_bdt": 507.0,
                "fuel_litres": 3.0,
                "batt_throughput_kwh": 3.0,
                "gen_starts": 2,
                "gen_runtime_hours": 4,
                "noncritical_ens_kwh": 0.2,
                "mean_solve_ms": 22.5,
                "solver_failures": 0,
                "fallback_steps": 0,
            },
            {
                "scenario_id": "sc1",
                "policy_name": "P4_oracle",
                "grid_cost_bdt": 90.0,
                "diesel_cost_bdt": 150.0,
                "degradation_cost_bdt": 15.0,
                "gen_start_cost_bdt": 50.0,
                "operating_cost_bdt": 305.0,
                "terminal_soc_adjustment_bdt": 0.0,
                "adjusted_operating_cost_bdt": 305.0,
                "unserved_penalty_bdt": 0.0,
                "total_objective_bdt": 305.0,
                "fuel_litres": 1.5,
                "batt_throughput_kwh": 4.0,
                "gen_starts": 1,
                "gen_runtime_hours": 1,
                "noncritical_ens_kwh": 0.0,
                "mean_solve_ms": 80.0,
                "solver_failures": 0,
                "fallback_steps": 0,
            },
        ]
    )
    timing_html = build_solver_timing_html(res_df)
    assert "22.50 ms" in timing_html
    fail_html = build_failure_breakdown_html(res_df, "sc1", "P1b_tuned_30")
    assert "+137.00 BDT" in fail_html


def test_publication_plots_write_nonempty_pngs(tmp_path: Path) -> None:
    timeline = {
        "grid_available": [True, False, False, True],
        "policies": {
            "P1b_tuned_30": {
                "soc_end_pct": [70.0, 50.0, 35.0, 60.0],
                "gen_power_kw": [0.0, 0.0, 2.0, 0.0],
                "grid_import_kw": [3.0, 0.0, 0.0, 4.0],
                "unserved_crit_kwh": [0.0, 0.0, 0.0, 0.0],
                "unserved_nc_kwh": [0.0, 0.1, 0.0, 0.0],
                "total_objective_bdt": 120.0,
                "adjusted_operating_cost_bdt": 115.0,
                "critical_ens_kwh": 0.0,
                "gen_starts": 1,
            }
        },
    }
    p_tl = tmp_path / "tl.png"
    plot_dispatch_timeline(timeline, p_tl, "Smoke Timeline")
    assert p_tl.exists() and p_tl.stat().st_size > 1_000

    summary_df = pd.DataFrame(
        [
            {
                "policy_name": "P1b_tuned_30",
                "mean_crit_ens_kwh": 0.0,
                "mean_adj_op_cost_bdt": 100.0,
            },
            {
                "policy_name": "P3_stoch_mpc",
                "mean_crit_ens_kwh": 0.01,
                "mean_adj_op_cost_bdt": 110.0,
            },
            {"policy_name": "P4_oracle", "mean_crit_ens_kwh": 0.0, "mean_adj_op_cost_bdt": 90.0},
        ]
    )
    p_par = tmp_path / "pareto.png"
    plot_cost_vs_ens_pareto(summary_df, p_par)
    assert p_par.exists() and p_par.stat().st_size > 1_000

    dist_df = pd.DataFrame(
        [
            {
                "scenario_id": "s1",
                "policy_name": "P1b_tuned_30",
                "total_objective_bdt": 100.0,
                "adjusted_operating_cost_bdt": 100.0,
            },
            {
                "scenario_id": "s1",
                "policy_name": "P3_stoch_mpc",
                "total_objective_bdt": 120.0,
                "adjusted_operating_cost_bdt": 115.0,
            },
            {
                "scenario_id": "s1",
                "policy_name": "P4_oracle",
                "total_objective_bdt": 90.0,
                "adjusted_operating_cost_bdt": 90.0,
            },
        ]
    )
    p_dist = tmp_path / "dist.png"
    plot_metric_distributions(dist_df, p_dist)
    assert p_dist.exists() and p_dist.stat().st_size > 1_000

    p_reg = tmp_path / "regret.png"
    plot_regret_distributions(dist_df, p_reg)
    assert p_reg.exists() and p_reg.stat().st_size > 1_000

    sens_df = pd.DataFrame(
        [
            {"case_label": "Case A", "p1b_minus_p3_obj_bdt": -20.0},
            {"case_label": "Case B", "p1b_minus_p3_obj_bdt": 10.0},
        ]
    )
    p_tor = tmp_path / "tornado.png"
    plot_sensitivity_tornado(sens_df, p_tor)
    assert p_tor.exists() and p_tor.stat().st_size > 1_000


def test_build_stress_dataset_chronological_and_causal(tmp_path: Path) -> None:
    dts = pd.date_range("2022-01-01", periods=24 * 6, freq="h")
    rng = np.random.default_rng(7)
    df = pd.DataFrame(
        {
            "datetime": dts,
            "is_exact_hour": True,
            "flag_implausible_outlier": False,
            "demand_mw": np.full(len(dts), 12000.0),
            "generation_mw": 11500.0 - rng.integers(0, 600, size=len(dts)),
            "load_shedding": np.where(dts.hour % 4 == 0, 500.0, 0.0),
        }
    )
    csv_path = tmp_path / "pgcb.csv"
    df.to_csv(csv_path, index=False)

    out, params = build_stress_dataset(
        csv_path,
        train_start="2022-01-01",
        val_start="2022-01-03",
        test_start="2022-01-05",
    )
    assert set(out["split"].unique()) == {"train", "val", "test"}
    assert params.high_threshold >= params.moderate_threshold
    assert set(out["stress_regime"].unique()).issubset({0, 1, 2})
    assert (out.loc[out["split"] == "train", "datetime"] < pd.Timestamp("2022-01-03")).all()
    assert (out.loc[out["split"] == "test", "datetime"] >= pd.Timestamp("2022-01-05")).all()
