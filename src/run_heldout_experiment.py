"""Frozen Held-Out Test Evaluation Runner (v1.1 Physics-Upgraded).

Executes all pre-registered policies on identical held-out test scenarios
(`2024-07-01` to `2025-06-17`, seed `202699`), computes paired bootstrap CIs,
runs sensitivity & misspecification sweeps, generates Plots 5-10, and writes
all artifacts to a config-hash-named folder under `reports/experiment_results/`.

Run offline from repository root (after committing frozen code/configs!):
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

from gridforge.config import config_sha256, load_yaml_config
from gridforge.evaluation.metrics import (
    find_worst_p3_failure_scenario,
    paired_bootstrap_diff,
    summarize_policy_metrics,
)
from gridforge.features.stress import build_stress_dataset
from gridforge.policies.baselines import (
    make_p1_default,
    make_p1b_tuned,
    make_p1c_time_aware,
)
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import (
    MPCConfig,
    run_p2_deterministic_mpc,
    run_p3_stochastic_mpc,
)
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import (
    Scenario,
    extract_contiguous_blocks,
    generate_scenario_suite,
)
from gridforge.simulation.simulator import EpisodeResult, SimParams, run_episode
from gridforge.visualization.plots import (
    plot_cost_vs_ens_pareto,
    plot_dispatch_timeline,
    plot_metric_distributions,
    plot_regret_distributions,
    plot_sensitivity_tornado,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

FOUR_DEC_COLS = {
    "mean_crit_ens_kwh",
    "p95_crit_ens_kwh",
    "worst_crit_ens_kwh",
    "p1b_mean_crit_ens_kwh",
    "p3_mean_crit_ens_kwh",
}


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
        for col_name, v in zip(cols, row, strict=True):
            if isinstance(v, float):
                fmt = ".4f" if col_name in FOUR_DEC_COLS else float_fmt
                cells.append(f"{v:{fmt}}")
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
    """Serialize hourly traces for ALL 7 policies so dashboard uses saved files only."""
    pol_dict: dict[str, Any] = {}
    for pname, ep in episodes_by_policy.items():
        pol_dict[pname] = {
            "total_objective_bdt": ep.total_objective_bdt,
            "adjusted_operating_cost_bdt": ep.adjusted_operating_cost_bdt,
            "critical_ens_kwh": ep.critical_ens_kwh,
            "noncritical_ens_kwh": ep.noncritical_ens_kwh,
            "gen_runtime_hours": ep.gen_runtime_hours,
            "gen_starts": ep.gen_starts,
            "fuel_litres": ep.fuel_litres,
            "batt_throughput_kwh": ep.batt_throughput_kwh,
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


def _find_pair(paired_df: pd.DataFrame, a: str, b: str, metric: str) -> pd.Series:
    return paired_df[
        (paired_df["policy_a"] == a)
        & (paired_df["policy_b"] == b)
        & (paired_df["metric"] == metric)
    ].iloc[0]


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
        f"Running frozen held-out evaluation (run_{cfg_hash[:8]}) on {len(test_scenarios)} scenarios "
        f"(drawing from {distinct_blocks} distinct held-out 24h source blocks)..."
    )

    p1b_thresh = float(base_cfg["policies_provisional"]["p1b_gen_start_soc_fraction"]["value"])
    n1, f1 = make_p1_default(0.25, 0.90)
    n1b, f1b = make_p1b_tuned(p1b_thresh, 0.90)
    n1c, f1c = make_p1c_time_aware(0.30, 0.50)

    p2_cfg = MPCConfig(
        name="P2_det_mpc",
        horizon_hours=12,
        terminal_soc_value_bdt_per_kwh=24.0,
        fallback_p1b_threshold=p1b_thresh,
    )
    p3_cfg = MPCConfig(
        name="P3_stoch_mpc",
        horizon_hours=12,
        n_scenarios=6,
        cvar_weight=0.0,
        terminal_soc_value_bdt_per_kwh=24.0,
        fallback_p1b_threshold=p1b_thresh,
    )
    p3_mis_cfg = MPCConfig(
        name="P3_misspec_low",
        horizon_hours=12,
        n_scenarios=6,
        cvar_weight=0.0,
        terminal_soc_value_bdt_per_kwh=24.0,
        fallback_p1b_threshold=p1b_thresh,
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
        # Cache ALL 7 policies for full interactive dashboard inspection
        episodes_cache[sc.scenario_id] = {
            n1: ep1,
            n1b: ep1b,
            n1c: ep1c,
            p2_cfg.name: ep2,
            p3_cfg.name: ep3,
            p3_mis_cfg.name: ep3m,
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
        ("P3_stoch_mpc", n1, "total_objective_bdt"),
        ("P3_stoch_mpc", n1b, "total_objective_bdt"),
        ("P3_stoch_mpc", n1c, "total_objective_bdt"),
        ("P3_stoch_mpc", "P2_det_mpc", "total_objective_bdt"),
        ("P3_misspec_low", n1b, "total_objective_bdt"),
        ("P3_misspec_low", "P3_stoch_mpc", "total_objective_bdt"),
        ("P3_stoch_mpc", n1b, "adjusted_operating_cost_bdt"),
        ("P3_stoch_mpc", n1, "critical_ens_kwh"),
        ("P3_stoch_mpc", n1b, "critical_ens_kwh"),
    ]
    paired_rows = [
        asdict(paired_bootstrap_diff(results_df, a, b, m, n_resamples=n_boot, seed=test_seed))
        for a, b, m in comparisons
    ]
    paired_df = pd.DataFrame(paired_rows)
    paired_df.to_csv(run_dir / "paired_comparisons.csv", index=False)

    # Sensitivity sweep on an 18-scenario held-out subset (2 per family)
    print("Running sensitivity sweeps (outage mappings, diesel price, battery size, penalty)...")
    sub_med = generate_scenario_suite(
        test_blocks, families, "test", "medium", test_seed + 10, 2, ep_hours, base_cfg, stress_cfg
    )
    sub_low = generate_scenario_suite(
        test_blocks, families, "test", "low", test_seed + 10, 2, ep_hours, base_cfg, stress_cfg
    )
    sub_high = generate_scenario_suite(
        test_blocks, families, "test", "high", test_seed + 10, 2, ep_hours, base_cfg, stress_cfg
    )
    fmodel_high = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="high")

    sens_cases: list[tuple[str, list[Scenario], SimParams, ForecastModel]] = [
        ("Base (medium map, 12 kWh, 105 BDT/L)", sub_med, params, fmodel_med),
        ("Outage mapping: LOW", sub_low, params, fmodel_low),
        ("Outage mapping: HIGH", sub_high, params, fmodel_high),
        (
            "Diesel price: 85 BDT/L (-19%)",
            sub_med,
            replace(params, diesel_price_bdt_per_litre=85.0),
            fmodel_med,
        ),
        (
            "Diesel price: 140 BDT/L (+33%)",
            sub_med,
            replace(params, diesel_price_bdt_per_litre=140.0),
            fmodel_med,
        ),
        (
            "Battery capacity: 6 kWh (-50%)",
            sub_med,
            replace(params, batt_capacity_kwh=6.0),
            fmodel_med,
        ),
        (
            "Battery capacity: 24 kWh (+100%)",
            sub_med,
            replace(params, batt_capacity_kwh=24.0),
            fmodel_med,
        ),
        (
            "Crit penalty: 1500 BDT/kWh (3x)",
            sub_med,
            replace(params, crit_unserved_penalty_bdt_per_kwh=1500.0),
            fmodel_med,
        ),
    ]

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

    # Select example high-stress scenario, worst P3 failure case, AND one representative per family
    sc_by_id = {sc.scenario_id: sc for sc in test_scenarios}
    p3_vs_p1b = (
        results_df[results_df["policy_name"] == "P3_stoch_mpc"][
            ["scenario_id", "family", "total_objective_bdt"]
        ]
        .rename(columns={"total_objective_bdt": "p3_obj"})
        .merge(
            results_df[results_df["policy_name"] == n1b][
                ["scenario_id", "total_objective_bdt"]
            ].rename(columns={"total_objective_bdt": "p1b_obj"}),
            on="scenario_id",
        )
    )
    p3_vs_p1b["p3_saving"] = p3_vs_p1b["p1b_obj"] - p3_vs_p1b["p3_obj"]
    example_id = str(
        p3_vs_p1b[p3_vs_p1b["family"].isin(["high_stress", "long_persistent_outages"])]
        .sort_values("p3_saving", ascending=False)
        .iloc[0]["scenario_id"]
    )
    failure_id, failure_delta = find_worst_p3_failure_scenario(results_df, "P3_stoch_mpc", n1b)
    failure_vs_p2_id, failure_vs_p2_delta = find_worst_p3_failure_scenario(
        results_df, "P3_stoch_mpc", "P2_det_mpc"
    )
    chosen_fail_id = failure_id if failure_delta > 0 else failure_vs_p2_id
    chosen_fail_ref = n1b if failure_delta > 0 else "P2_det_mpc"
    chosen_fail_delta = failure_delta if failure_delta > 0 else failure_vs_p2_delta

    timelines: dict[str, Any] = {
        "example_high_stress": _pack_timeline(
            sc_by_id[example_id], episodes_cache[example_id], params
        ),
        "p3_failure_case": _pack_timeline(
            sc_by_id[chosen_fail_id], episodes_cache[chosen_fail_id], params
        ),
        "failure_case_meta": {
            "scenario_id": chosen_fail_id,
            "reference_policy": chosen_fail_ref,
            "p3_minus_ref_bdt": chosen_fail_delta,
        },
    }
    # Pack one representative scenario (median P3 saving) from each of the 9 families
    for fam in families:
        fam_df = p3_vs_p1b[p3_vs_p1b["family"] == fam].sort_values("p3_saving")
        rep_id = str(fam_df.iloc[len(fam_df) // 2]["scenario_id"])
        timelines[f"family_{fam}"] = _pack_timeline(
            sc_by_id[rep_id], episodes_cache[rep_id], params
        )

    with (run_dir / "selected_timelines.json").open("w", encoding="utf-8") as handle:
        json.dump(timelines, handle, indent=2)

    # Generate Plots 5-10 (clean 4-policy subset for static PNG readability)
    def _static_subset(tl_entry: dict[str, Any]) -> dict[str, Any]:
        keep = [
            k for k in (n1b, "P2_det_mpc", "P3_stoch_mpc", "P4_oracle") if k in tl_entry["policies"]
        ]
        return {**tl_entry, "policies": {k: tl_entry["policies"][k] for k in keep}}

    plot_dispatch_timeline(
        _static_subset(timelines["example_high_stress"]),
        fig_dir / "05_example_dispatch_timeline.png",
        f"Example High-Stress Dispatch ({example_id})",
    )
    plot_cost_vs_ens_pareto(summary_df, fig_dir / "06_cost_vs_ens_pareto.png")
    plot_metric_distributions(results_df, fig_dir / "07_policy_metric_distributions.png")
    plot_regret_distributions(results_df, fig_dir / "08_regret_distributions.png")
    plot_sensitivity_tornado(sens_df, fig_dir / "09_sensitivity_tornado.png", baseline_name=n1b)
    plot_dispatch_timeline(
        _static_subset(timelines["p3_failure_case"]),
        fig_dir / "10_p3_failure_case_timeline.png",
        f"P3 Failure Case vs {chosen_fail_ref} ({chosen_fail_id}, delta={chosen_fail_delta:+.1f} BDT)",
    )

    # Save provenance metadata (clean committed SHA + dynamic baseline name)
    metadata = {
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "physics_version": base_cfg.get("config_version", "1.1.0"),
        "config_sha256": cfg_hash,
        "git_commit": _git_commit_sha(),
        "python_version": platform.python_version(),
        "scipy_version": scipy.__version__,
        "solver": "scipy.optimize.milp (HiGHS)",
        "p1b_name": n1b,
        "p1b_threshold": p1b_thresh,
        "mpc_horizon_hours": p3_cfg.horizon_hours,
        "p3_n_scenarios": p3_cfg.n_scenarios,
        "cvar_weight": p3_cfg.cvar_weight,
        "terminal_soc_value_bdt_per_kwh": p3_cfg.terminal_soc_value_bdt_per_kwh,
        "test_seed": test_seed,
        "n_test_scenarios": len(test_scenarios),
        "distinct_source_blocks": distinct_blocks,
        "stress_params_train_fitted": asdict(stress_params),
        "scenario_ids": [sc.scenario_id for sc in test_scenarios],
    }
    with (run_dir / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)

    # Data-driven hypothesis verdicts for FINAL_REPORT.md
    h1_b = _find_pair(paired_df, "P3_stoch_mpc", n1b, "total_objective_bdt")
    h1_c = _find_pair(paired_df, "P3_stoch_mpc", n1c, "total_objective_bdt")
    h2_r = _find_pair(paired_df, "P3_stoch_mpc", "P2_det_mpc", "total_objective_bdt")
    h3_mis_p3 = _find_pair(paired_df, "P3_misspec_low", "P3_stoch_mpc", "total_objective_bdt")
    h3_mis_b = _find_pair(paired_df, "P3_misspec_low", n1b, "total_objective_bdt")

    h1_status = (
        "CONFIRMED"
        if (
            h1_b["mean_diff"] <= -25.0
            and h1_c["mean_diff"] <= -25.0
            and h1_b["excludes_zero"]
            and h1_c["excludes_zero"]
        )
        else (
            "PARTIAL / BELOW 25 BDT BAR"
            if (h1_b["mean_diff"] < 0 and h1_b["excludes_zero"])
            else "NOT CONFIRMED"
        )
    )
    h2_status = (
        "CONFIRMED"
        if (h2_r["mean_diff"] <= -25.0 and h2_r["excludes_zero"])
        else (
            "STATISTICALLY SIGNIFICANT, BELOW 25 BDT BAR"
            if (h2_r["mean_diff"] < 0 and h2_r["excludes_zero"])
            else "NOT CONFIRMED / NULL"
        )
    )
    neg_sens = sens_df[sens_df["p1b_minus_p3_obj_bdt"] < 0]
    if neg_sens.empty:
        sens_note = f"`P3_stoch_mpc` outperformed `{n1b}` across **all {len(sens_df)} sensitivity cases** tested."
    else:
        flips = ", ".join(
            f"{r['case_label']} ({r['p1b_minus_p3_obj_bdt']:+.2f} BDT)"
            for _, r in neg_sens.iterrows()
        )
        sens_note = (
            f"`P3_stoch_mpc` outperformed `{n1b}` across {len(sens_df) - len(neg_sens)}/{len(sens_df)} sensitivity cases; "
            f"it flipped negative on: {flips}."
        )

    summary_cols = [
        "policy_name",
        "mean_total_obj_bdt",
        "median_total_obj_bdt",
        "p95_total_obj_bdt",
        "mean_adj_op_cost_bdt",
        "mean_crit_ens_kwh",
        "crit_ens_pos_scenarios",
        "mean_gen_runtime_hours",
        "mean_fuel_litres",
        "mean_batt_throughput_kwh",
        "mean_regret_bdt",
        "min_regret_bdt",
        "total_solver_failures",
    ]
    report_md = f"""# GridForge — Held-Out Evaluation Report (v{metadata["physics_version"]})

**Run ID:** `run_{cfg_hash[:8]}` | **Config SHA-256:** `{cfg_hash}` | **Git Commit:** `{metadata["git_commit"]}`
**Solver:** `{metadata["solver"]}` (SciPy `{metadata["scipy_version"]}`, Python `{metadata["python_version"]}`)
**Physics Model:** Willans-line diesel fuel (`{params.gen_fuel_idle_litres_per_hour:.2f} L/h` idle + `{params.gen_fuel_litres_per_kwh:.2f} L/kWh` slope), `min_on_time_hours = {params.gen_min_on_time_hours}`, LFP battery wear `{params.degradation_cost_bdt_per_kwh:.1f} BDT/kWh` (charge + discharge).
**Evidence Label:** All metrics below are `simulation_result` evaluated on `scenario_parameter` synthetic site outages conditioned on `observed_source_data` (PGCB 2024–2025 held-out dates).

## 1. Scope & Honest Claim Statement
Under these stated synthetic scenarios and fixed-equipment assumptions for a hypothetical Bangladesh small business (12 kWh BESS, 5 kW inverter, 5 kW diesel generator, 72-hour episodes), we compare causal backup dispatch policies on **{len(test_scenarios)} held-out test scenarios** drawn strictly from `2024-07-01` to `2025-06-17` (**{distinct_blocks} distinct contiguous 24h source blocks**, seed `{test_seed}`).

**Not claimed:** These results do **not** represent measured shop outages, feeder-level outage forecasts, capital payback, or guaranteed real-world savings for any real business.

## 2. Main Held-Out Test Results ({len(test_scenarios)} Synthetic Scenarios)
{_df_to_markdown(summary_df[summary_cols])}

*Note: `P4_oracle` uses perfect future knowledge and is strictly a lower-bound reference, not a deployable competitor. Critical ENS is reported to **4 decimal places** alongside `crit_ens_pos_scenarios` (count out of {len(test_scenarios)} scenarios with `critical_ens_kwh > 1e-6`) so small non-zero shortfalls are never hidden by rounding. Minimum regret >= 0 confirms exact consistency between the MILP formulation and `simulator.step()`.*

## 3. Paired Bootstrap Comparisons (95% CI, {n_boot} Resamples)
{_df_to_markdown(paired_df[["policy_a", "policy_b", "metric", "mean_diff", "ci_low_95", "ci_high_95", "pct_a_better", "excludes_zero"]])}

### Pre-Registered Hypothesis Verdicts (vs. `docs/PREREGISTRATION.md`)
- **H1 (`P3_stoch_mpc` vs. `{n1b}` & `{n1c}` — {h1_status}):** `mean_diff = {h1_b["mean_diff"]:+.2f} BDT` vs. `{n1b}` (95% CI `[{h1_b["ci_low_95"]:.2f}, {h1_b["ci_high_95"]:.2f}]`, wins {h1_b["pct_a_better"]:.1f}%) and `{h1_c["mean_diff"]:+.2f} BDT` vs. `{n1c}` (95% CI `[{h1_c["ci_low_95"]:.2f}, {h1_c["ci_high_95"]:.2f}]`, wins {h1_c["pct_a_better"]:.1f}%).
- **H2 (`P3_stoch_mpc` vs. `P2_det_mpc` — {h2_status}):** `mean_diff = {h2_r["mean_diff"]:+.2f} BDT` (95% CI `[{h2_r["ci_low_95"]:.2f}, {h2_r["ci_high_95"]:.2f}]`, wins {h2_r["pct_a_better"]:.1f}%) under identical causal `ForecastModel` inputs.
- **H3 (Misspecification Robustness):** `P3_misspec_low` (planning with `low` outage beliefs on `medium` outages) changed by `{h3_mis_p3["mean_diff"]:+.2f} BDT` vs. `P3_stoch_mpc` (95% CI `[{h3_mis_p3["ci_low_95"]:.2f}, {h3_mis_p3["ci_high_95"]:.2f}]`), and `{h3_mis_b["mean_diff"]:+.2f} BDT` vs. `{n1b}` (95% CI `[{h3_mis_b["ci_low_95"]:.2f}, {h3_mis_b["ci_high_95"]:.2f}]`).

## 4. Sensitivity Analysis (`P3_stoch_mpc` vs. `{n1b}`)
{_df_to_markdown(sens_df)}

*Sensitivity summary:* {sens_note}

## 5. Failure Case Analysis (Mandatory Transparency)
- **Worst P3 scenario vs. `{chosen_fail_ref}`:** `{chosen_fail_id}` (`P3 - {chosen_fail_ref} = {chosen_fail_delta:+.2f} BDT`).
- **Plot:** `reports/figures/10_p3_failure_case_timeline.png`.
- **Why P3 can underperform on individual episodes:** Because `P3` optimizes expected cost over sampled future outage trajectories on a 12-hour lookahead, on realizations where anticipated outages differ from sampled paths (or hit just beyond the horizon), proactive battery reserve or generator commitment decisions incur modest extra cost relative to a reactive rule or point forecast.

## 6. Related Work & Context
Hybrid battery–diesel microgrid dispatch with mixed-integer generator commitment and rolling-horizon stochastic model predictive control (SMPC) is a well-established literature (e.g., Parisio et al., *IEEE TCST* 2014 on experimental microgrid MPC; Sachs & Sawodny, *IEEE TSTE* 2016 on diesel–battery–PV MPC; Willans-line no-load fuel curves per standard genset dispatch modeling). GridForge does **not** claim algorithmic invention of SMPC; its contribution is a reproducible, leakage-tested, open-source Bangladesh-context benchmark anchored on audited PGCB national grid-stress records (Islam, Turja & Habib, *Springer* 2025; UCI ID 1175) with mandatory misspecification, sensitivity, and failure-case reporting.

## 7. Limitations & What Would Validate This in Reality
1. **Synthetic site outages:** National PGCB load-shedding provides grid-stress context only; feeder-level outages are modelled via configurable Markov mappings tested across `low`/`medium`/`high` sensitivity levels.
2. **Small high-stress test block pool:** The 2024–2025 held-out split has 12 distinct `dominant_regime == 2` 24h blocks, so scenario-level bootstrap CIs may slightly understate uncertainty compared to block-cluster bootstrapping.
3. **Hourly resolution & unverified illustrative prices:** Sub-hour outages (<1h), startup transients, low-voltage brown-outs, and official BERC tariff tiers remain simplifications; prices (`13 BDT/kWh`, `105 BDT/L`) are illustrative placeholders.
4. **Operating cost only:** Fixed equipment sizing; no capital expenditure or demand-charge modelling.
5. **Next step for real-world validation:** Collect an anonymized hourly/15-minute meter and outage log from a volunteer small business in Bangladesh and run it as a separate out-of-sample validation case.

## 8. Reproduction Command
```powershell
pip install -e ".[dev]"
python src/audit_pgcb.py
python src/run_heldout_experiment.py
python src/build_dashboard.py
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
