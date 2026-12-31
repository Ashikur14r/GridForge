"""v1.3 Exploratory Addendum Runner (Pre-Registered at commit c52e236).

Executes `docs/PREREGISTRATION_V1_3_ADDENDUM.md` strictly separate from frozen
primary run `reports/experiment_results/run_b160db1a/`:
  - Stage 1: Val-only selection of (horizon_hours, cvar_weight) on val_seed=202701 (N=27).
  - Stage 2 (Exp A): Fresh-seed test (seed=202703, N=54) under v1.1 prices (13 BDT/kWh, 105 BDT/L).
  - Stage 3 (Exp B): Same fresh scenarios (seed=202703, N=54) under cited Dec 2026
                     Bangladesh prices (16.13 BDT/kWh incl. 5% VAT, 135.00 BDT/L diesel).
  - Stage 4 (Exp C): Larger-sample 24 kWh battery sweep (seed=202704, N=54) with 95% CIs.

Writes strictly to `reports/experiment_results/v1_3_exploratory/`,
`reports/V1_3_ADDENDUM_REPORT.md`, and `reports/figures/11_v1_3_exploratory_summary.png`.

Run offline from repository root:
    python src/run_v1_3_exploratory.py
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy

from gridforge.config import load_yaml_config
from gridforge.evaluation.metrics import paired_bootstrap_diff
from gridforge.features.stress import build_stress_dataset
from gridforge.policies.baselines import make_p1b_tuned
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import MPCConfig, run_p3_stochastic_mpc
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import (
    Scenario,
    extract_contiguous_blocks,
    generate_scenario_suite,
)
from gridforge.simulation.simulator import EpisodeResult, SimParams, run_episode

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "reports" / "experiment_results" / "v1_3_exploratory"
FIG_PATH = REPO_ROOT / "reports" / "figures" / "11_v1_3_exploratory_summary.png"

VAL_SEED = 202701
EXP_AB_SEED = 202703
EXP_C_SEED = 202704
VAL_PER_FAMILY = 3  # 9 * 3 = 27
TEST_PER_FAMILY = 6  # 9 * 6 = 54
N_BOOT = 2000
PRACTICAL_THRESHOLD_BDT = 25.0

CITED_GRID_TARIFF_BDT = 16.13  # BERC mid-2026 LT-E flat 15.36 + 5% VAT
CITED_DIESEL_PRICE_BDT = 135.00  # BPC Sept-Dec 2026 extraordinary gazette

CANDIDATES: list[dict[str, Any]] = [
    {"name": "P3_base", "horizon_hours": 12, "cvar_weight": 0.0},
    {"name": "P3_cvar25", "horizon_hours": 12, "cvar_weight": 0.25},
    {"name": "P3_cvar50", "horizon_hours": 12, "cvar_weight": 0.50},
    {"name": "P3_h24", "horizon_hours": 24, "cvar_weight": 0.0},
    {"name": "P3_h24_cvar25", "horizon_hours": 24, "cvar_weight": 0.25},
]


def _git_commit_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def _ep_row(sc: Scenario, ep: EpisodeResult, mean_solve_ms: float) -> dict[str, Any]:
    return {
        "scenario_id": sc.scenario_id,
        "family": sc.family,
        "split": sc.split,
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
        "solver_failures": ep.solver_failures,
        "fallback_steps": ep.fallback_steps,
        "mean_solve_ms": mean_solve_ms,
    }


def _eval_scenario_task(args: tuple[Any, ...]) -> list[dict[str, Any]]:
    """Top-level picklable worker evaluating a single scenario across requested policies."""
    sc, params, fmodel, p1b_thresh, mpc_cfgs, include_oracle = args
    rows: list[dict[str, Any]] = []

    n1b, f1b = make_p1b_tuned(p1b_thresh, 0.90)
    ep1b = run_episode(sc, n1b, f1b, params)
    rows.append(_ep_row(sc, ep1b, 0.0))

    for cfg in mpc_cfgs:
        ep, diag = run_p3_stochastic_mpc(sc, fmodel, params, cfg)
        rows.append(_ep_row(sc, ep, diag.mean_solve_ms))

    if include_oracle:
        t0 = time.perf_counter()
        ep_or, _ = run_p4_oracle(sc, params)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        rows.append(_ep_row(sc, ep_or, dt_ms))

    return rows


def _run_suite_tasks(tasks: list[tuple[Any, ...]], max_workers: int = 6) -> pd.DataFrame:
    """Execute scenario tasks in parallel, falling back cleanly to sequential if needed."""
    all_rows: list[dict[str, Any]] = []
    if max_workers > 1:
        try:
            with ProcessPoolExecutor(max_workers=max_workers) as pool:
                for chunk in pool.map(_eval_scenario_task, tasks):
                    all_rows.extend(chunk)
            return pd.DataFrame(all_rows)
        except (PermissionError, OSError):
            print("ProcessPoolExecutor unavailable in sandbox; falling back to sequential.")
    for t in tasks:
        all_rows.extend(_eval_scenario_task(t))
    return pd.DataFrame(all_rows)


def _summarize_df(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for pname, grp in df.groupby("policy_name", sort=False):
        n = len(grp)
        crit_pos = int((grp["critical_ens_kwh"] > 1e-6).sum())
        rows.append(
            {
                "policy_name": str(pname),
                "n_scenarios": n,
                "mean_total_obj_bdt": float(grp["total_objective_bdt"].mean()),
                "median_total_obj_bdt": float(grp["total_objective_bdt"].median()),
                "p95_total_obj_bdt": float(grp["total_objective_bdt"].quantile(0.95)),
                "mean_adj_op_cost_bdt": float(grp["adjusted_operating_cost_bdt"].mean()),
                "mean_crit_ens_kwh": float(grp["critical_ens_kwh"].mean()),
                "crit_ens_pos_scenarios": crit_pos,
                "pct_all_crit_served": 100.0 * (1.0 - crit_pos / n),
                "mean_noncrit_ens_kwh": float(grp["noncritical_ens_kwh"].mean()),
                "mean_gen_starts": float(grp["gen_starts"].mean()),
                "mean_gen_runtime_hours": float(grp["gen_runtime_hours"].mean()),
                "mean_fuel_litres": float(grp["fuel_litres"].mean()),
                "mean_batt_throughput_kwh": float(grp["batt_throughput_kwh"].mean()),
                "total_solver_failures": int(grp["solver_failures"].sum()),
                "total_fallback_steps": int(grp["fallback_steps"].sum()),
                "mean_solve_ms": float(grp["mean_solve_ms"].mean()),
            }
        )
    return pd.DataFrame(rows)


def _threshold_label(metric: str, mean_diff: float, ci_low: float, ci_high: float) -> str:
    if not metric.endswith("_bdt"):
        return "— (kWh)"
    same_sign = (ci_low * ci_high) > 0.0
    lo_abs = min(abs(ci_low), abs(ci_high))
    if same_sign and lo_abs >= PRACTICAL_THRESHOLD_BDT:
        return "Full CI ≥ 25 BDT"
    if abs(mean_diff) >= PRACTICAL_THRESHOLD_BDT:
        return "Mean ≥ 25 (CI straddles)"
    return "Below 25 BDT"


def _paired_table(df: pd.DataFrame, pairs: list[tuple[str, str]], seed: int) -> pd.DataFrame:
    rows = []
    for pa, pb in pairs:
        if pa == pb:
            continue
        for metric in ("total_objective_bdt", "adjusted_operating_cost_bdt", "critical_ens_kwh"):
            res = paired_bootstrap_diff(df, pa, pb, metric, n_resamples=N_BOOT, seed=seed)
            d = asdict(res)
            d["practical_label"] = _threshold_label(
                metric, res.mean_diff, res.ci_low_95, res.ci_high_95
            )
            rows.append(d)
    return pd.DataFrame(rows)


def _df_to_md(df: pd.DataFrame, float_cols_4: set[str] | None = None) -> str:
    f4 = float_cols_4 or {"mean_crit_ens_kwh"}
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for row in df.itertuples(index=False, name=None):
        cells = []
        for col, v in zip(cols, row, strict=True):
            if isinstance(v, float):
                fmt = ".4f" if col in f4 else ".2f"
                cells.append(f"{v:{fmt}}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _plot_summary(
    val_sum: pd.DataFrame,
    exp_a_pairs: pd.DataFrame,
    exp_b_pairs: pd.DataFrame,
    exp_c_pairs: pd.DataFrame,
    selected_name: str,
    out_path: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25})
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4), dpi=130)

    # Panel A: Validation Tuning (N=27)
    ax = axes[0]
    cand_df = val_sum[val_sum["policy_name"].isin([c["name"] for c in CANDIDATES])].copy()
    p1b_val_row = val_sum[val_sum["policy_name"].str.startswith("P1b_")]
    p1b_val_obj = float(p1b_val_row.iloc[0]["mean_total_obj_bdt"]) if not p1b_val_row.empty else 0.0
    colors = ["#059669" if n == selected_name else "#0284c7" for n in cand_df["policy_name"]]
    y_pos = np.arange(len(cand_df))
    ax.barh(y_pos, cand_df["mean_total_obj_bdt"], color=colors, edgecolor="#0f172a", linewidth=0.5)
    ax.axvline(
        p1b_val_obj,
        color="#d97706",
        linestyle="--",
        linewidth=1.8,
        label=f"P1b ({p1b_val_obj:.0f})",
    )
    ax.set_yticks(y_pos, cand_df["policy_name"])
    ax.invert_yaxis()
    min_x = float(min(cand_df["mean_total_obj_bdt"].min(), p1b_val_obj)) - 35
    max_x = float(max(cand_df["mean_total_obj_bdt"].max(), p1b_val_obj)) + 35
    ax.set_xlim(min_x, max_x)
    ax.set_xlabel("Mean Total Objective (BDT)")
    ax.set_title("A. Val Tuning (N=27, seed 202701)")
    ax.legend(loc="lower right", fontsize=8)

    # Panel B: Exp A (v1.1 Prices) vs Exp B (Cited Dec 2026 Prices)
    ax = axes[1]
    a_obj = exp_a_pairs[exp_a_pairs["metric"] == "total_objective_bdt"].copy()
    b_obj = exp_b_pairs[exp_b_pairs["metric"] == "total_objective_bdt"].copy()
    a_obj["label"] = "Exp A (v1.1): " + a_obj["policy_a"] + "−" + a_obj["policy_b"]
    b_obj["label"] = "Exp B (Dec26): " + b_obj["policy_a"] + "−" + b_obj["policy_b"]
    comb = pd.concat([a_obj, b_obj], ignore_index=True)
    yc = np.arange(len(comb))
    ax.axvline(0, color="#0f172a", linewidth=1.0)
    ax.axvspan(-25, 25, color="#e2e8f0", alpha=0.6, label="±25 BDT bar")
    for idx, row in comb.iterrows():
        col = "#047857" if row["mean_diff"] < 0 else "#b45309"
        ax.errorbar(
            row["mean_diff"],
            idx,
            xerr=[[row["mean_diff"] - row["ci_low_95"]], [row["ci_high_95"] - row["mean_diff"]]],
            fmt="o",
            color=col,
            capsize=3,
            markersize=5,
        )
    ax.set_yticks(
        yc,
        [
            lbl.replace("_tuned_30", "").replace("P3_v1_3_selected", selected_name)
            for lbl in comb["label"]
        ],
        fontsize=7.5,
    )
    ax.invert_yaxis()
    ax.set_xlabel("Mean Diff (BDT, <0 favors A)")
    ax.set_title("B. Fresh Test N=54 (95% CI)")
    ax.legend(loc="best", fontsize=7.5)

    # Panel C: Exp C (24 kWh, N=54)
    ax = axes[2]
    c_obj = exp_c_pairs[exp_c_pairs["metric"] == "total_objective_bdt"].copy()
    c_obj["label"] = c_obj["policy_a"] + " − " + c_obj["policy_b"]
    yc2 = np.arange(len(c_obj))
    ax.axvline(0, color="#0f172a", linewidth=1.0)
    ax.axvspan(-25, 25, color="#e2e8f0", alpha=0.6, label="±25 BDT bar")
    for idx, row in c_obj.iterrows():
        col = "#047857" if row["mean_diff"] < 0 else "#b45309"
        ax.errorbar(
            row["mean_diff"],
            idx,
            xerr=[[row["mean_diff"] - row["ci_low_95"]], [row["ci_high_95"] - row["mean_diff"]]],
            fmt="s",
            color=col,
            capsize=4,
            markersize=6,
        )
    ax.set_yticks(yc2, [lbl.replace("_tuned_30", "") for lbl in c_obj["label"]], fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("Mean Diff at 24 kWh (BDT, <0 favors A)")
    ax.set_title("C. 24 kWh Sweep (N=54, 95% CI)")
    ax.legend(loc="best", fontsize=7.5)

    fig.suptitle(
        "GridForge v1.3 Exploratory Addendum (Fresh Seeds — Separate from Frozen run_b160db1a)",
        fontweight="bold",
        y=1.01,
    )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=130, bbox_inches="tight", facecolor="#ffffff")
    plt.close(fig)


def main() -> None:
    t_start = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")

    params_v11 = SimParams.from_configs(base_cfg, exp_cfg)
    params_cited = replace(
        params_v11,
        grid_tariff_bdt_per_kwh=CITED_GRID_TARIFF_BDT,
        diesel_price_bdt_per_litre=CITED_DIESEL_PRICE_BDT,
    )
    params_24kwh = replace(params_v11, batt_capacity_kwh=24.0)

    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    p1b_thresh = float(base_cfg["policies_provisional"]["p1b_gen_start_soc_fraction"]["value"])

    stress_df, _ = build_stress_dataset(
        audited_csv_path=REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
        rolling_window_hours=int(stress_cfg["stress_feature"]["rolling_window_hours"]["value"]),
        high_regime_quantile=float(stress_cfg["stress_feature"]["high_regime_quantile"]["value"]),
    )
    block_len = int(stress_cfg["scenario_generation"]["block_length_hours"]["value"])
    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]
    ep_hours = int(exp_cfg["evaluation"]["episode_length_hours"]["value"])

    val_blocks = extract_contiguous_blocks(stress_df, split="val", block_length_hours=block_len)
    test_blocks = extract_contiguous_blocks(stress_df, split="test", block_length_hours=block_len)

    # --- Stage 1: Validation-Only Candidate Selection (reuse saved CSV if present) ---
    val_csv_path = OUT_DIR / "val_tuning_summary.csv"
    val_fails = 0
    if val_csv_path.exists():
        print("Stage 1: Reusing saved val_tuning_summary.csv...")
        val_sum = pd.read_csv(val_csv_path)
        val_fails = int(val_sum["total_solver_failures"].sum())
        n_val_sc = int(val_sum["n_scenarios"].iloc[0])
    else:
        print("Stage 1: Validation tuning (N=27, val_seed=202701)...")
        val_scenarios = generate_scenario_suite(
            val_blocks,
            families,
            "val",
            "medium",
            VAL_SEED,
            VAL_PER_FAMILY,
            ep_hours,
            base_cfg,
            stress_cfg,
        )
        n_val_sc = len(val_scenarios)
        val_cfgs = [
            MPCConfig(
                name=c["name"],
                horizon_hours=c["horizon_hours"],
                n_scenarios=6,
                cvar_weight=c["cvar_weight"],
                cvar_alpha=0.80,
                terminal_soc_value_bdt_per_kwh=24.0,
                fallback_p1b_threshold=p1b_thresh,
            )
            for c in CANDIDATES
        ]
        val_tasks = [(sc, params_v11, fmodel, p1b_thresh, val_cfgs, False) for sc in val_scenarios]
        val_df = _run_suite_tasks(val_tasks, max_workers=min(6, os.cpu_count() or 1))
        val_sum = _summarize_df(val_df)
        val_fails = int(val_df["solver_failures"].sum())
        val_sum.to_csv(val_csv_path, index=False)

    base_val_ens = float(
        val_sum.loc[val_sum["policy_name"] == "P3_base", "mean_crit_ens_kwh"].iloc[0]
    )
    cand_val = val_sum[val_sum["policy_name"].isin([c["name"] for c in CANDIDATES])].copy()
    eligible = cand_val[cand_val["mean_crit_ens_kwh"] <= base_val_ens + 0.005].copy()
    cand_order = {c["name"]: i for i, c in enumerate(CANDIDATES)}
    eligible["order"] = eligible["policy_name"].map(cand_order)
    winner_row = eligible.sort_values(
        ["mean_total_obj_bdt", "mean_gen_starts", "order"], ascending=[True, True, True]
    ).iloc[0]
    selected_name = str(winner_row["policy_name"])
    selected_spec = next(c for c in CANDIDATES if c["name"] == selected_name)
    print(f"Selected on val: {selected_name} ({selected_spec})")

    eval_cfgs = [
        MPCConfig(
            name="P3_base",
            horizon_hours=12,
            n_scenarios=6,
            cvar_weight=0.0,
            cvar_alpha=0.80,
            terminal_soc_value_bdt_per_kwh=24.0,
            fallback_p1b_threshold=p1b_thresh,
        )
    ]
    # Always include lowest-objective validation variant (P3_h24_cvar25) as a labeled
    # secondary exploratory arm if different from the pre-registered guardrail winner.
    secondary_name = str(cand_val.sort_values("mean_total_obj_bdt").iloc[0]["policy_name"])
    extra_names = [n for n in (selected_name, secondary_name) if n != "P3_base"]
    seen: set[str] = set()
    for nm in extra_names:
        if nm in seen:
            continue
        seen.add(nm)
        spec = next(c for c in CANDIDATES if c["name"] == nm)
        eval_cfgs.append(
            MPCConfig(
                name=nm,
                horizon_hours=spec["horizon_hours"],
                n_scenarios=6,
                cvar_weight=spec["cvar_weight"],
                cvar_alpha=0.80,
                terminal_soc_value_bdt_per_kwh=24.0,
                fallback_p1b_threshold=p1b_thresh,
            )
        )

    p1b_name = "P1b_tuned_30"
    raw_pairs = [
        (selected_name, "P3_base"),
        (selected_name, p1b_name),
        ("P3_base", p1b_name),
    ]
    if secondary_name not in {selected_name, "P3_base"}:
        raw_pairs.extend([(secondary_name, "P3_base"), (secondary_name, p1b_name)])
    test_pairs = list(dict.fromkeys((a, b) for a, b in raw_pairs if a != b))

    # --- Stage 2: Exp A (Fresh Seed, v1.1 Prices, N=54) ---
    print("Stage 2 (Exp A): Fresh-seed test N=54 under v1.1 prices (seed=202703)...")
    sc_ab = generate_scenario_suite(
        test_blocks,
        families,
        "test",
        "medium",
        EXP_AB_SEED,
        TEST_PER_FAMILY,
        ep_hours,
        base_cfg,
        stress_cfg,
    )
    tasks_a = [(sc, params_v11, fmodel, p1b_thresh, eval_cfgs, True) for sc in sc_ab]
    df_a = _run_suite_tasks(tasks_a, max_workers=min(6, os.cpu_count() or 1))
    sum_a = _summarize_df(df_a)
    pairs_a = _paired_table(df_a, test_pairs, EXP_AB_SEED)
    df_a.to_csv(OUT_DIR / "exp_a_fresh_seed_results.csv", index=False)
    sum_a.to_csv(OUT_DIR / "exp_a_summary.csv", index=False)
    pairs_a.to_csv(OUT_DIR / "exp_a_paired_cis.csv", index=False)

    # --- Stage 3: Exp B (Cited Dec 2026 Bangladesh Prices, N=54) ---
    print("Stage 3 (Exp B): Fresh-seed test N=54 under cited Dec 2026 prices...")
    tasks_b = [(sc, params_cited, fmodel, p1b_thresh, eval_cfgs, False) for sc in sc_ab]
    df_b = _run_suite_tasks(tasks_b, max_workers=min(6, os.cpu_count() or 1))
    sum_b = _summarize_df(df_b)
    pairs_b = _paired_table(df_b, test_pairs, EXP_AB_SEED)
    df_b.to_csv(OUT_DIR / "exp_b_cited_prices_results.csv", index=False)
    sum_b.to_csv(OUT_DIR / "exp_b_summary.csv", index=False)
    pairs_b.to_csv(OUT_DIR / "exp_b_paired_cis.csv", index=False)

    # --- Stage 4: Exp C (Larger 24 kWh Sweep, Fresh Seed 202704, N=54) ---
    print("Stage 4 (Exp C): Larger 24 kWh sweep N=54 (seed=202704)...")
    sc_c = generate_scenario_suite(
        test_blocks,
        families,
        "test",
        "medium",
        EXP_C_SEED,
        TEST_PER_FAMILY,
        ep_hours,
        base_cfg,
        stress_cfg,
    )
    tasks_c = [(sc, params_24kwh, fmodel, p1b_thresh, eval_cfgs, False) for sc in sc_c]
    df_c = _run_suite_tasks(tasks_c, max_workers=min(6, os.cpu_count() or 1))
    sum_c = _summarize_df(df_c)
    pairs_c = _paired_table(df_c, test_pairs, EXP_C_SEED)
    df_c.to_csv(OUT_DIR / "exp_c_24kwh_54_results.csv", index=False)
    sum_c.to_csv(OUT_DIR / "exp_c_24kwh_54_summary.csv", index=False)
    pairs_c.to_csv(OUT_DIR / "exp_c_24kwh_54_paired_cis.csv", index=False)

    # Check zero solver failures across all stages
    total_fails = int(
        val_fails
        + df_a["solver_failures"].sum()
        + df_b["solver_failures"].sum()
        + df_c["solver_failures"].sum()
    )
    total_wall = time.perf_counter() - t_start

    meta = {
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "prereg_git_commit": _git_commit_sha(),
        "python_version": platform.python_version(),
        "scipy_version": scipy.__version__,
        "platform": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "val_seed": VAL_SEED,
        "exp_ab_seed": EXP_AB_SEED,
        "exp_c_seed": EXP_C_SEED,
        "n_val_scenarios": n_val_sc,
        "n_test_scenarios_per_exp": len(sc_ab),
        "selected_variant": selected_spec,
        "secondary_exploratory_variant": next(c for c in CANDIDATES if c["name"] == secondary_name),
        "cited_prices_dec_2026": {
            "grid_tariff_bdt_per_kwh": CITED_GRID_TARIFF_BDT,
            "grid_tariff_note": "BERC mid-2026 LT-E Commercial 15.36 BDT/kWh + 5% VAT",
            "diesel_price_bdt_per_litre": CITED_DIESEL_PRICE_BDT,
            "diesel_price_note": "BPC / MPEMR Sept 20, 2026 extraordinary gazette (extended through Dec 2026)",
        },
        "total_solver_failures": total_fails,
        "wall_seconds": round(total_wall, 1),
        "separate_from_frozen_run": "run_b160db1a",
    }
    (OUT_DIR / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    _plot_summary(val_sum, pairs_a, pairs_b, pairs_c, selected_name, FIG_PATH)

    # Write Addendum Report
    report_md = f"""# GridForge — v1.3 Exploratory Addendum Report

**Pre-Registration Commit:** `{meta["prereg_git_commit"]}` (`docs/PREREGISTRATION_V1_3_ADDENDUM.md`)
**Frozen Primary Benchmark:** `run_b160db1a` (`seed = 202699`, `135` scenarios) remains **100% untouched**.
**Total Solver Failures (All 4 Stages):** `{total_fails}` | **Wall Time:** `{total_wall:.1f} s` (`{meta["platform"]}`, Python `{meta["python_version"]}`, SciPy `{meta["scipy_version"]}`)

## 1. Stage 1 — Validation-Only Candidate Selection (`val` split, `N = 27`, `val_seed = 202701`)
Selected candidate under frozen rule: **`{selected_name}`** (`horizon_hours = {selected_spec["horizon_hours"]}`, `cvar_weight = {selected_spec["cvar_weight"]}`).

{_df_to_md(val_sum)}

## 2. Stage 2 — Exp A: Fresh-Seed Algorithmic Evaluation (`v1.1` Prices, `N = 54`, `seed = 202703`)
{_df_to_md(sum_a)}

### Exp A Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
{_df_to_md(pairs_a)}

## 3. Stage 3 — Exp B: Cited Dec 2026 Bangladesh Prices (`16.13 BDT/kWh`, `135.00 BDT/L`, `N = 54`, `seed = 202703`)
See `docs/PRICE_AND_EQUIPMENT_SOURCES.md` for dated BERC mid-2026 `LT-E` (`15.36` + 5% VAT = `16.13 BDT/kWh`) and BPC Sept–Dec 2026 gazette diesel (`135.00 BDT/L`).

{_df_to_md(sum_b)}

### Exp B Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
{_df_to_md(pairs_b)}

## 4. Stage 4 — Exp C: Larger-Sample `24 kWh` Battery Sweep (`N = 54`, `seed = 202704`, `v1.1` Prices)
{_df_to_md(sum_c)}

### Exp C Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
{_df_to_md(pairs_c)}

## 5. Summary Figure
`reports/figures/11_v1_3_exploratory_summary.png`

## 6. Reproduction Command
```powershell
python src/run_v1_3_exploratory.py
```
"""
    # Write canonical Addendum Report (single location: reports/V1_3_ADDENDUM_REPORT.md)
    (REPO_ROOT / "reports" / "V1_3_ADDENDUM_REPORT.md").write_text(report_md, encoding="utf-8")
    print(f"\nDONE in {total_wall:.1f}s! Total solver failures: {total_fails}")
    print(f"Selected variant: {selected_name}")
    print("\n--- Exp A (v1.1 prices, N=54) ---")
    print(pairs_a[pairs_a["metric"] == "total_objective_bdt"].to_string(index=False))
    print("\n--- Exp B (Dec 2026 cited prices, N=54) ---")
    print(pairs_b[pairs_b["metric"] == "total_objective_bdt"].to_string(index=False))
    print("\n--- Exp C (24 kWh, N=54) ---")
    print(pairs_c[pairs_c["metric"] == "total_objective_bdt"].to_string(index=False))


if __name__ == "__main__":
    main()
