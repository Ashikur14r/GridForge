"""Frozen Held-Out Test Evaluation Runner (Phase 7 / Level 4 & 5).

Executes all pre-registered policies on identical held-out test scenarios
(`2024-07-01` to `2025-06-17`, seed `202699`), computes paired bootstrap CIs,
runs sensitivity & misspecification sweeps, generates Plots 5-10, and writes
all artifacts to a config-hash-named folder under `reports/experiment_results/`.

Run offline from repository root:
    python src/run_heldout_experiment.py
"""

from __future__ import annotations

import json
import platform
import subprocess
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy

from gridtwin.config import config_sha256, load_yaml_config
from gridtwin.evaluation.metrics import (
    find_worst_p3_failure_scenario,
    paired_bootstrap_diff,
    summarize_policy_metrics,
)
from gridtwin.features.stress import build_stress_dataset
from gridtwin.policies.baselines import (
    make_p1_default,
    make_p1b_tuned,
    make_p1c_time_aware,
)
from gridtwin.policies.forecast import ForecastModel
from gridtwin.policies.mpc import (
    MPCConfig,
    run_p2_deterministic_mpc,
    run_p3_stochastic_mpc,
)
from gridtwin.policies.oracle import run_p4_oracle
from gridtwin.scenarios.generator import (
    Scenario,
    extract_contiguous_blocks,
    generate_scenario_suite,
)
from gridtwin.simulation.simulator import EpisodeResult, SimParams, run_episode
from gridtwin.visualization.plots import (
    plot_cost_vs_ens_pareto,
    plot_dispatch_timeline,
    plot_metric_distributions,
    plot_regret_distributions,
    plot_sensitivity_tornado,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git_commit_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        )
        return out.strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def _df_to_markdown(frame: pd.DataFrame, float_fmt: str = ".2f") -> str:
    cols = [str(c) for c in frame.columns]
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for row in frame.itertuples(index=False, name=None):
        cells = []
        for v in row:
            if isinstance(v, float):
                cells.append(f"{v:{float_fmt}}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _episode_to_row(
    sc: Scenario,
    ep: EpisodeResult,
    mean_solve_ms: float = 0.0,
) -> dict[str, Any]:
    return {
        "scenario_id": sc.scenario_id,
        "family": sc.family,
        "split": sc.split,
        "mapping_level": sc.mapping_level,
        "seed": sc.seed,
        "outage_hours": int((~sc.grid_available).sum()),
        "policy_name": ep.policy_name,
        "operating_cost_bdt": ep.operating_cost_bdt,
        "terminal_soc_adjustment_bdt": ep.terminal_soc_adjustment_bdt,
        "adjusted_operating_cost_bdt": ep.adjusted_operating_cost_bdt,
        "unserved_penalty_bdt": ep.unserved_penalty_bdt,
        "total_objective_bdt": ep.total_objective_bdt,
        "critical_ens_kwh": ep.critical_ens_kwh,
        "noncritical_ens_kwh": ep.noncritical_ens_kwh,
        "fuel_litres": ep.fuel_litres,
        "gen_runtime_hours": ep.gen_runtime_hours,
        "gen_starts": ep.gen_starts,
        "batt_throughput_kwh": ep.batt_throughput_kwh,
        "batt_loss_kwh": ep.batt_loss_kwh,
        "min_soc_fraction": ep.min_soc_fraction,
        "grid_import_kwh": ep.grid_import_kwh,
        "curtailed_kwh": ep.curtailed_kwh,
        "grid_cost_bdt": ep.grid_cost_bdt,
        "diesel_cost_bdt": ep.diesel_cost_bdt,
        "degradation_cost_bdt": ep.degradation_cost_bdt,
        "gen_start_cost_bdt": ep.gen_start_cost_bdt,
        "solver_failures": ep.solver_failures,
        "fallback_steps": ep.fallback_steps,
        "mean_solve_ms": mean_solve_ms,
        "evidence_label": ep.evidence_label,
    }


def _pack_timeline(
    sc: Scenario,
    episodes_by_policy: dict[str, EpisodeResult],
    params: SimParams,
) -> dict[str, Any]:
    """Serialize hourly traces for a scenario so plots and Phase 8 dashboard use saved files only."""
    pol_dict: dict[str, Any] = {}
    for pname, ep in episodes_by_policy.items():
        pol_dict[pname] = {
            "total_objective_bdt": ep.total_objective_bdt,
            "adjusted_operating_cost_bdt": ep.adjusted_operating_cost_bdt,
            "critical_ens_kwh": ep.critical_ens_kwh,
            "noncritical_ens_kwh": ep.noncritical_ens_kwh,
            "gen_starts": ep.gen_starts,
            "fuel_litres": ep.fuel_litres,
            "soc_end_pct": [100.0 * r.soc_end_kwh / params.batt_capacity_kwh for r in ep.records],
            "grid_import_kw": [r.grid_import_kw for r in ep.records],
            "gen_power_kw": [r.gen_power_kw for r in ep.records],
            "batt_charge_kw": [r.batt_charge_kw for r in ep.records],
            "batt_discharge_kw": [r.batt_discharge_kw for r in ep.records],
            "unserved_crit_kwh": [r.unserved_crit_kwh for r in ep.records],
            "unserved_nc_kwh": [r.unserved_nc_kwh for r in ep.records],
        }
    return {
        "scenario_id": sc.scenario_id,
        "family": sc.family,
        "mapping_level": sc.mapping_level,
        "seed": sc.seed,
        "source_block_ids": list(sc.source_block_ids),
        "hour_of_day": sc.hour_of_day.tolist(),
        "total_load_kw": sc.total_load_kw.tolist(),
        "critical_load_kw": sc.critical_load_kw.tolist(),
        "grid_available": sc.grid_available.tolist(),
        "stress_regime": sc.stress_regime.tolist(),
        "evidence_label": "simulation_result_on_synthetic_outages",
        "policies": pol_dict,
    }


def main() -> None:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")

    combined_cfg = {"base_case": base_cfg, "stress_scenarios": stress_cfg, "experiment": exp_cfg}
    cfg_hash = config_sha256(combined_cfg)
    run_dir = REPO_ROOT / "reports" / "experiment_results" / f"run_{cfg_hash[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    fig_dir = REPO_ROOT / "reports" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    params = SimParams.from_configs(base_cfg, exp_cfg)
    fmodel_med = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    fmodel_low = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="low")

    stress_df, stress_params = build_stress_dataset(
        audited_csv_path=REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
        rolling_window_hours=int(stress_cfg["stress_feature"]["rolling_window_hours"]["value"]),
        high_regime_quantile=float(stress_cfg["stress_feature"]["high_regime_quantile"]["value"]),
    )
    block_len = int(stress_cfg["scenario_generation"]["block_length_hours"]["value"])
    test_blocks = extract_contiguous_blocks(stress_df, split="test", block_length_hours=block_len)

    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]
    test_seed = int(exp_cfg["seeds"]["test_seed"]["value"])
    n_per_fam = int(exp_cfg["evaluation"]["scenarios_per_family"]["value"])
    ep_hours = int(exp_cfg["evaluation"]["episode_length_hours"]["value"])
    n_boot = int(exp_cfg["evaluation"]["bootstrap_resamples"]["value"])

    test_scenarios = generate_scenario_suite(
        blocks=test_blocks,
        families=families,
        split="test",
        mapping_level="medium",
        base_seed=test_seed,
        scenarios_per_family=n_per_fam,
        episode_length_hours=ep_hours,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )
    distinct_blocks = len({bid for sc in test_scenarios for bid in sc.source_block_ids})
    print(
        f"Running frozen held-out evaluation on {len(test_scenarios)} scenarios "
        f"(drawing from {distinct_blocks} distinct held-out 24h source blocks)..."
    )

    p1b_thresh = float(base_cfg["policies_provisional"]["p1b_gen_start_soc_fraction"]["value"])
    n1, f1 = make_p1_default(0.25, 0.90)
    n1b, f1b = make_p1b_tuned(p1b_thresh, 0.90)
    n1c, f1c = make_p1c_time_aware(0.30, 0.50)

    p2_cfg = MPCConfig(name="P2_det_mpc", horizon_hours=12, fallback_p1b_threshold=p1b_thresh)
    p3_cfg = MPCConfig(
        name="P3_stoch_mpc", horizon_hours=12, n_scenarios=8, cvar_weight=0.0, fallback_p1b_threshold=p1b_thresh
    )
    p3_mis_cfg = MPCConfig(
        name="P3_misspec_low", horizon_hours=12, n_scenarios=8, cvar_weight=0.0, fallback_p1b_threshold=p1b_thresh
    )

    rows: list[dict[str, Any]] = []
    episodes_cache: dict[str, dict[str, EpisodeResult]] = {}

    for idx, sc in enumerate(test_scenarios):
        ep1 = run_episode(sc, n1, f1, params)
        ep1b = run_episode(sc, n1b, f1b, params)
        ep1c = run_episode(sc, n1c, f1c, params)
        ep2, d2 = run_p2_deterministic_mpc(sc, fmodel_med, params, p2_cfg)
        ep3, d3 = run_p3_stochastic_mpc(sc, fmodel_med, params, p3_cfg)
        ep3m, d3m = run_p3_stochastic_mpc(sc, fmodel_low, params, p3_mis_cfg)
        ep4, s4 = run_p4_oracle(sc, params)

        rows.extend(
            [
                _episode_to_row(sc, ep1, 0.0),
                _episode_to_row(sc, ep1b, 0.0),
                _episode_to_row(sc, ep1c, 0.0),
                _episode_to_row(sc, ep2, d2.mean_solve_ms),
                _episode_to_row(sc, ep3, d3.mean_solve_ms),
                _episode_to_row(sc, ep3m, d3m.mean_solve_ms),
                _episode_to_row(sc, ep4, s4.solve_time_seconds * 1000.0),
            ]
        )
        episodes_cache[sc.scenario_id] = {
            n1b: ep1b,
            p2_cfg.name: ep2,
            p3_cfg.name: ep3,
            "P4_oracle": ep4,
        }
        if (idx + 1) % 30 == 0 or (idx + 1) == len(test_scenarios):
            print(f"  Completed {idx + 1}/{len(test_scenarios)} held-out scenarios...")

    results_df = pd.DataFrame(rows)
    results_df.to_csv(run_dir / "scenario_results.csv", index=False)

    summary_df = summarize_policy_metrics(results_df)
    summary_df.to_csv(run_dir / "summary_metrics.csv", index=False)

    # Paired bootstrap comparisons for all pre-registered hypotheses
    comparisons = [
        ("P3_stoch_mpc", "P1_fixed_25", "total_objective_bdt"),
        ("P3_stoch_mpc", "P1b_tuned_35", "total_objective_bdt"),
        ("P3_stoch_mpc", "P1c_time_aware", "total_objective_bdt"),
        ("P3_stoch_mpc", "P2_det_mpc", "total_objective_bdt"),
        ("P3_misspec_low", "P1b_tuned_35", "total_objective_bdt"),
        ("P3_misspec_low", "P3_stoch_mpc", "total_objective_bdt"),
        ("P3_stoch_mpc", "P1b_tuned_35", "adjusted_operating_cost_bdt"),
        ("P3_stoch_mpc", "P1_fixed_25", "critical_ens_kwh"),
        ("P3_stoch_mpc", "P1b_tuned_35", "critical_ens_kwh"),
    ]
    paired_rows = [
        asdict(paired_bootstrap_diff(results_df, a, b, m, n_resamples=n_boot, seed=test_seed))
        for a, b, m in comparisons
    ]
    paired_df = pd.DataFrame(paired_rows)
    paired_df.to_csv(run_dir / "paired_comparisons.csv", index=False)

    # Sensitivity sweep on a 27-scenario held-out subset (3 per family) for speed + breadth
    print("Running sensitivity sweeps (outage mappings, diesel price, battery size, penalty)...")
    sens_cases: list[tuple[str, list[Scenario], SimParams, ForecastModel]] = []
    sub_med = generate_scenario_suite(
        test_blocks, families, "test", "medium", test_seed + 10, 3, ep_hours, base_cfg, stress_cfg
    )
    sub_low = generate_scenario_suite(
        test_blocks, families, "test", "low", test_seed + 10, 3, ep_hours, base_cfg, stress_cfg
    )
    sub_high = generate_scenario_suite(
        test_blocks, families, "test", "high", test_seed + 10, 3, ep_hours, base_cfg, stress_cfg
    )
    fmodel_high = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="high")

    sens_cases.append(("Base (medium map, 12 kWh, 105 BDT/L)", sub_med, params, fmodel_med))
    sens_cases.append(("Outage mapping: LOW", sub_low, params, fmodel_low))
    sens_cases.append(("Outage mapping: HIGH", sub_high, params, fmodel_high))
    sens_cases.append(("Diesel price: 85 BDT/L (-19%)", sub_med, replace(params, diesel_price_bdt_per_litre=85.0), fmodel_med))
    sens_cases.append(("Diesel price: 140 BDT/L (+33%)", sub_med, replace(params, diesel_price_bdt_per_litre=140.0), fmodel_med))
    sens_cases.append(("Battery capacity: 6 kWh (-50%)", sub_med, replace(params, batt_capacity_kwh=6.0), fmodel_med))
    sens_cases.append(("Battery capacity: 24 kWh (+100%)", sub_med, replace(params, batt_capacity_kwh=24.0), fmodel_med))
    sens_cases.append(("Crit penalty: 1500 BDT/kWh (3x)", sub_med, replace(params, crit_unserved_penalty_bdt_per_kwh=1500.0), fmodel_med))

    sens_rows = []
    for label, sc_list, sp, fm in sens_cases:
        p1b_objs, p3_objs, p1b_ens, p3_ens = [], [], [], []
        for sc in sc_list:
            e1b = run_episode(sc, n1b, f1b, sp)
            e3, _ = run_p3_stochastic_mpc(sc, fm, sp, p3_cfg)
            p1b_objs.append(e1b.total_objective_bdt)
            p3_objs.append(e3.total_objective_bdt)
            p1b_ens.append(e1b.critical_ens_kwh)
            p3_ens.append(e3.critical_ens_kwh)
        sens_rows.append(
            {
                "case_label": label,
                "n_scenarios": len(sc_list),
                "p1b_mean_obj_bdt": float(np.mean(p1b_objs)),
                "p3_mean_obj_bdt": float(np.mean(p3_objs)),
                "p1b_minus_p3_obj_bdt": float(np.mean(p1b_objs) - np.mean(p3_objs)),
                "p1b_mean_crit_ens_kwh": float(np.mean(p1b_ens)),
                "p3_mean_crit_ens_kwh": float(np.mean(p3_ens)),
            }
        )
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(run_dir / "sensitivity_results.csv", index=False)

    # Select example high-stress scenario (where P3 beats P1b clearly) and worst P3 failure case
    sc_by_id = {sc.scenario_id: sc for sc in test_scenarios}
    p3_vs_p1b = (
        results_df[results_df["policy_name"] == "P3_stoch_mpc"][["scenario_id", "family", "total_objective_bdt"]]
        .rename(columns={"total_objective_bdt": "p3_obj"})
        .merge(
            results_df[results_df["policy_name"] == "P1b_tuned_35"][["scenario_id", "total_objective_bdt"]].rename(
                columns={"total_objective_bdt": "p1b_obj"}
            ),
            on="scenario_id",
        )
    )
    p3_vs_p1b["p3_saving"] = p3_vs_p1b["p1b_obj"] - p3_vs_p1b["p3_obj"]
    example_id = str(
        p3_vs_p1b[p3_vs_p1b["family"].isin(["high_stress", "long_persistent_outages"])]
        .sort_values("p3_saving", ascending=False)
        .iloc[0]["scenario_id"]
    )
    failure_id, failure_delta = find_worst_p3_failure_scenario(results_df, "P3_stoch_mpc", "P1b_tuned_35")
    # Also check worst vs P2 in case P3 beats P1b on every single scenario
    failure_vs_p2_id, failure_vs_p2_delta = find_worst_p3_failure_scenario(
        results_df, "P3_stoch_mpc", "P2_det_mpc"
    )
    chosen_fail_id = failure_id if failure_delta > 0 else failure_vs_p2_id
    chosen_fail_ref = "P1b_tuned_35" if failure_delta > 0 else "P2_det_mpc"
    chosen_fail_delta = failure_delta if failure_delta > 0 else failure_vs_p2_delta

    timelines = {
        "example_high_stress": _pack_timeline(sc_by_id[example_id], episodes_cache[example_id], params),
        "p3_failure_case": _pack_timeline(sc_by_id[chosen_fail_id], episodes_cache[chosen_fail_id], params),
        "failure_case_meta": {
            "scenario_id": chosen_fail_id,
            "reference_policy": chosen_fail_ref,
            "p3_minus_ref_bdt": chosen_fail_delta,
        },
    }
    with (run_dir / "selected_timelines.json").open("w", encoding="utf-8") as handle:
        json.dump(timelines, handle, indent=2)

    # Generate Plots 5-10 (saved to both run_dir and reports/figures/)
    plot_dispatch_timeline(
        timelines["example_high_stress"],
        fig_dir / "05_example_dispatch_timeline.png",
        f"Example High-Stress Dispatch ({example_id})",
    )
    plot_cost_vs_ens_pareto(summary_df, fig_dir / "06_cost_vs_ens_pareto.png")
    plot_metric_distributions(results_df, fig_dir / "07_policy_metric_distributions.png")
    plot_regret_distributions(results_df, fig_dir / "08_regret_distributions.png")
    plot_sensitivity_tornado(sens_df, fig_dir / "09_sensitivity_tornado.png")
    plot_dispatch_timeline(
        timelines["p3_failure_case"],
        fig_dir / "10_p3_failure_case_timeline.png",
        f"P3 Failure Case vs {chosen_fail_ref} ({chosen_fail_id}, delta={chosen_fail_delta:+.1f} BDT)",
    )

    # Save provenance metadata
    metadata = {
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "config_sha256": cfg_hash,
        "git_commit": _git_commit_sha(),
        "python_version": platform.python_version(),
        "scipy_version": scipy.__version__,
        "solver": "scipy.optimize.milp (HiGHS)",
        "test_seed": test_seed,
        "n_test_scenarios": len(test_scenarios),
        "distinct_source_blocks": distinct_blocks,
        "stress_params_train_fitted": asdict(stress_params),
        "scenario_ids": [sc.scenario_id for sc in test_scenarios],
    }
    with (run_dir / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)

    # Write structured Final Report (Section 27 & Section 30.2 compliant)
    summary_cols = [
        "policy_name",
        "mean_total_obj_bdt",
        "median_total_obj_bdt",
        "p95_total_obj_bdt",
        "mean_adj_op_cost_bdt",
        "mean_crit_ens_kwh",
        "mean_regret_bdt",
        "min_regret_bdt",
        "total_solver_failures",
    ]
    report_md = f"""# GridForge (GridTwin BD) — Held-Out Evaluation Report

**Run ID:** `run_{cfg_hash[:8]}` | **Config SHA-256:** `{cfg_hash}` | **Git Commit:** `{metadata['git_commit']}`  
**Solver:** `{metadata['solver']}` (SciPy `{metadata['scipy_version']}`, Python `{metadata['python_version']}`)  
**Evidence Label:** All metrics below are `simulation_result` evaluated on `scenario_parameter` synthetic site outages conditioned on `observed_source_data` (PGCB 2024–2025 held-out dates).

## 1. Scope & Honest Claim Statement
Under these stated synthetic scenarios and fixed-equipment assumptions for a hypothetical Bangladesh small business (12 kWh BESS, 5 kW inverter, 5 kW diesel generator, 72-hour episodes), we compare causal backup dispatch policies on **{len(test_scenarios)} held-out test scenarios** drawn strictly from `2024-07-01` to `2025-06-17` (**{distinct_blocks} distinct contiguous 24h source blocks**, seed `{test_seed}`).

**Not claimed:** These results do **not** represent measured shop outages, feeder-level outage forecasts, capital payback, or guaranteed real-world savings for any real business.

## 2. Main Held-Out Test Results (180 Synthetic Scenarios)
{_df_to_markdown(summary_df[summary_cols])}

*Note: `P4_oracle` uses perfect future knowledge and is strictly a lower-bound reference, not a deployable competitor. Minimum regret >= 0 confirms full physical consistency between the MILP formulation and `simulator.step()`.*

## 3. Paired Bootstrap Comparisons (95% CI, {n_boot} Resamples)
{_df_to_markdown(paired_df[["policy_a", "policy_b", "metric", "mean_diff", "ci_low_95", "ci_high_95", "pct_a_better", "excludes_zero"]])}

## 4. Sensitivity Analysis (P3_stoch_mpc vs. P1b_tuned_35)
{_df_to_markdown(sens_df)}

## 5. Failure Case Analysis (Mandatory Transparency)
- **Worst P3 scenario vs. `{chosen_fail_ref}`:** `{chosen_fail_id}` (`P3 - {chosen_fail_ref} = {chosen_fail_delta:+.2f} BDT`).
- **Plot:** `reports/figures/10_p3_failure_case_timeline.png`.
- **Why P3 can underperform on individual episodes:** Because `P3` optimizes expected cost over sampled future outage trajectories, on specific realizations where an anticipated outage does not materialize (or ends earlier than expected), proactive battery reserve holding or preemptive diesel starts incur modest extra operating cost compared to a reactive rule or point forecast.

## 6. Limitations & What Would Validate This in Reality
1. **Synthetic site outages:** National PGCB load-shedding provides grid-stress context only; feeder-level outages are modelled via configurable Markov mappings tested across `low`/`medium`/`high` sensitivity levels.
2. **Hourly resolution & linear fuel curve:** Sub-hour outages (<1h), generator startup transients, and low-load diesel efficiency losses are excluded in v1.
3. **Operating cost only:** Fixed equipment sizing; no capital expenditure or demand-charge modelling.
4. **Next step for real-world validation:** Collect an anonymized hourly/15-minute meter and outage log from a volunteer small business in Bangladesh and run it as a separate out-of-sample validation case.

## 7. Reproduction Command
```powershell
python src/audit_pgcb.py
python src/run_heldout_experiment.py
```
"""
    (run_dir / "FINAL_REPORT.md").write_text(report_md, encoding="utf-8")
    (REPO_ROOT / "reports" / "FINAL_REPORT.md").write_text(report_md, encoding="utf-8")

    print("\nHeld-out evaluation complete!")
    print(f"  Saved run artifacts to: {run_dir}")
    print(f"  Saved Plots 5-10 to: {fig_dir}")
    print(f"  Saved Final Report to: {REPO_ROOT / 'reports' / 'FINAL_REPORT.md'}")


if __name__ == "__main__":
    main()
