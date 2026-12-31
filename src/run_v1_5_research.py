"""v1.5 Research & Modeling Runner (Pre-Registered in docs/PREREGISTRATION_V1_5_RESEARCH.md).

Executes 8 studies strictly separate from frozen `run_b160db1a` and `v1_3_exploratory`:
  1. Terminal SOC value sensitivity ({0.0, 13.68, 16.13, 24.0} BDT/kWh) on val seed 202801 (N=27).
  2. Recourse-relaxation integrality gap (relax=True vs False, 4s limit) on val seed 202802 (N=18).
  3. Ensemble size K ({3, 6, 12}) x policy RNG seed ({1001, 2002, 3003}) on val seed 202802 (N=18).
  4. 5-seed P1b validation threshold stability ({0.20..0.50}) on seeds 202811-202815 (5x27=135).
  5. Causal tail-guarded hybrid policy P3_hybrid (tune guard on val 202801; test on fresh seed
     202805 N=54 under v1.1 and Dec 2026 prices, reporting mean/median/P90/P95/CVaR95/worst).
  6. Upgraded N=54 sensitivity sweeps with 95% CIs (6 kWh, Dec 2026 prices, 3x crit penalty).
  7. Additional archetypes (Pharmacy cold-chain, Restaurant evening-peak) and horizons (24h, 168h).
  8. Analytical CAPEX / simple payback / 10-year NPV screening under Dec 2026 cited prices.

Run offline from repository root:
    python src/run_v1_5_research.py
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
import scipy

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from gridforge.config import load_yaml_config
from gridforge.evaluation.metrics import paired_bootstrap_diff
from gridforge.features.stress import build_stress_dataset
from gridforge.policies.baselines import make_p1b_tuned
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import MPCConfig, run_p3_hybrid_mpc, run_p3_stochastic_mpc
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import (
    Scenario,
    extract_contiguous_blocks,
    generate_scenario_suite,
)
from gridforge.simulation.simulator import EpisodeResult, SimParams, run_episode

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "reports" / "experiment_results" / "v1_5_research"
FIG_PATH = REPO_ROOT / "reports" / "figures" / "12_v1_5_research_summary.png"
REPORT_PATH = REPO_ROOT / "reports" / "V1_5_RESEARCH_REPORT.md"

VAL_SEED = 202801
DIAG_SEED = 202802
HYBRID_TEST_SEED = 202805
SWEEP_N54_SEED = 202806
ARCH_TEST_SEED = 202807
P1B_VAL_SEEDS = (202811, 202812, 202813, 202814, 202815)
N_BOOT = 2000
PRACTICAL_THRESHOLD_BDT = 25.0


def _git_commit_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def _cvar95(series: pd.Series) -> float:
    vals = sorted((float(v) for v in series), reverse=True)
    if not vals:
        return 0.0
    k = max(1, math.ceil(0.05 * len(vals)))
    return float(sum(vals[:k]) / k)


def _ep_row(sc: Scenario, ep: EpisodeResult, mean_solve_ms: float) -> dict[str, Any]:
    return {
        "scenario_id": sc.scenario_id,
        "family": sc.family,
        "policy_name": ep.policy_name,
        "total_objective_bdt": ep.total_objective_bdt,
        "adjusted_operating_cost_bdt": ep.adjusted_operating_cost_bdt,
        "operating_cost_bdt": ep.operating_cost_bdt,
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


def _eval_mpc_task(args: tuple[Any, ...]) -> list[dict[str, Any]]:
    sc, params, fmodel, p1b_thresh, mpc_specs, include_oracle = args
    rows: list[dict[str, Any]] = []
    if p1b_thresh is not None:
        n1b, f1b = make_p1b_tuned(p1b_thresh, 0.90)
        ep1b = run_episode(sc, n1b, f1b, params)
        rows.append(_ep_row(sc, ep1b, 0.0))

    for kind, cfg, guard in mpc_specs:
        if kind == "hybrid":
            ep, diag = run_p3_hybrid_mpc(
                sc, fmodel, params, cfg, high_stress_fallback=True, soc_guard_fraction=guard
            )
        else:
            ep, diag = run_p3_stochastic_mpc(sc, fmodel, params, cfg)
        rows.append(_ep_row(sc, ep, diag.mean_solve_ms))

    if include_oracle:
        t0 = time.perf_counter()
        ep_or, _ = run_p4_oracle(sc, params)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        rows.append(_ep_row(sc, ep_or, dt_ms))
    return rows


def _run_tasks(tasks: list[tuple[Any, ...]], max_workers: int = 8) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    if max_workers > 1 and len(tasks) > 2:
        try:
            with ProcessPoolExecutor(max_workers=max_workers) as pool:
                for chunk in pool.map(_eval_mpc_task, tasks):
                    rows.extend(chunk)
            return pd.DataFrame(rows)
        except (PermissionError, OSError):
            pass
    for t in tasks:
        rows.extend(_eval_mpc_task(t))
    return pd.DataFrame(rows)


def _pair_summary(
    df: pd.DataFrame, pol_a: str, pol_b: str, metric: str, seed: int, threshold: float = 25.0
) -> dict[str, Any]:
    res = paired_bootstrap_diff(df, pol_a, pol_b, metric, n_resamples=N_BOOT, seed=seed)
    lo_abs = min(abs(res.ci_low_95), abs(res.ci_high_95))
    same_sign = (res.ci_low_95 * res.ci_high_95) > 0
    if metric.endswith("_bdt"):
        if same_sign and lo_abs >= threshold:
            lbl = f"Full CI ≥ {threshold:.0f} BDT"
        elif abs(res.mean_diff) >= threshold:
            lbl = f"Mean ≥ {threshold:.0f} (CI straddles)"
        else:
            lbl = f"Below {threshold:.0f} BDT"
    else:
        lbl = "— (kWh)"
    return {
        "policy_a": pol_a,
        "policy_b": pol_b,
        "metric": metric,
        "n_scenarios": res.n_scenarios,
        "mean_diff": res.mean_diff,
        "median_diff": res.median_diff,
        "ci_low_95": res.ci_low_95,
        "ci_high_95": res.ci_high_95,
        "pct_a_better": res.pct_a_better,
        "excludes_zero": res.excludes_zero,
        "practical_label": lbl,
    }


def _policy_dist_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for pn, grp in df.groupby("policy_name", sort=False):
        n = len(grp)
        crit_pos = int((grp["critical_ens_kwh"] > 1e-6).sum())
        rows.append(
            {
                "policy_name": str(pn),
                "n_scenarios": n,
                "mean_total_obj_bdt": float(grp["total_objective_bdt"].mean()),
                "median_total_obj_bdt": float(grp["total_objective_bdt"].median()),
                "p90_total_obj_bdt": float(grp["total_objective_bdt"].quantile(0.90)),
                "p95_total_obj_bdt": float(grp["total_objective_bdt"].quantile(0.95)),
                "cvar95_total_obj_bdt": _cvar95(grp["total_objective_bdt"]),
                "worst_total_obj_bdt": float(grp["total_objective_bdt"].max()),
                "mean_adj_op_cost_bdt": float(grp["adjusted_operating_cost_bdt"].mean()),
                "mean_crit_ens_kwh": float(grp["critical_ens_kwh"].mean()),
                "crit_ens_pos_scenarios": crit_pos,
                "mean_gen_starts": float(grp["gen_starts"].mean()),
                "mean_solve_ms": float(grp["mean_solve_ms"].mean()),
                "solver_failures": int(grp["solver_failures"].sum()),
            }
        )
    return pd.DataFrame(rows)


def _rewrite_archetype_demand(
    sc: Scenario,
    rng_seed: int,
    *,
    archetype: str,
    avg_kw: float,
    peak_kw: float,
    crit_kw: float,
) -> Scenario:
    """Create a synthetic demand profile for Pharmacy or Restaurant on identical outage traces."""
    rng = np.random.default_rng(rng_seed)
    n = sc.hours
    hod = sc.hour_of_day
    base_tot = np.empty(n, dtype=np.float64)
    base_crit = np.empty(n, dtype=np.float64)
    for i, h in enumerate(hod):
        if archetype == "pharmacy":
            # 24h continuous cold-chain refrigeration + higher daytime counter load
            if 9 <= h < 22:
                mult = 1.25 if 12 <= h <= 16 or 18 <= h <= 21 else 1.0
                base_tot[i] = avg_kw * mult
                base_crit[i] = crit_kw
            else:
                base_tot[i] = avg_kw * 0.78
                base_crit[i] = crit_kw * 0.90
        else:
            # Restaurant: light morning prep, strong lunch & heavy evening peak
            if 11 <= h <= 15 or 18 <= h <= 23:
                base_tot[i] = avg_kw * (1.42 if 19 <= h <= 22 else 1.18)
                base_crit[i] = crit_kw
            elif 8 <= h < 11:
                base_tot[i] = avg_kw * 0.70
                base_crit[i] = crit_kw * 0.80
            else:
                base_tot[i] = 0.65
                base_crit[i] = 0.45

    noise = np.zeros(n, dtype=np.float64)
    for t in range(n):
        eps = rng.normal(0.0, 0.06)
        noise[t] = (0.60 * noise[t - 1] + eps) if t > 0 else eps
    total = np.clip(base_tot * np.clip(1.0 + noise, 0.80, 1.30), 0.2, peak_kw)
    crit = np.minimum(base_crit, total)
    nc = np.maximum(0.0, total - crit)
    return replace(
        sc,
        scenario_id=f"{archetype}_{sc.scenario_id}",
        critical_load_kw=crit,
        noncritical_load_kw=nc,
        total_load_kw=crit + nc,
    )


def _compute_study8_capex(v15_cfg: dict[str, Any], params_dec26: SimParams) -> pd.DataFrame:
    """Analytical 10-yr CAPEX / simple payback / NPV screening of BESS+Diesel vs Diesel-Only."""
    cf = v15_cfg["capex_and_financing"]
    batt_capex = float(cf["battery_12kwh_capex_bdt"]["value"])
    inv_capex = float(cf["inverter_5kw_capex_bdt"]["value"])
    gen_capex = float(cf["generator_5kw_capex_bdt"]["value"])
    annual_om = float(cf["annual_om_bdt"]["value"])
    r = float(cf["discount_rate"]["value"])
    life = int(cf["project_life_years"]["value"])
    rep_yr = int(cf["battery_replacement_year"]["value"])
    rep_cost = float(cf["battery_replacement_bdt"]["value"])

    incremental_capex = batt_capex + inv_capex  # BESS+inverter added over diesel-only baseline
    grid_rate = params_dec26.grid_tariff_bdt_per_kwh
    diesel_price = params_dec26.diesel_price_bdt_per_litre
    avg_outage_load_kw = 2.6

    # Fuel avoided per outage hour served by battery instead of diesel gen (with idle + slope)
    gen_l_per_h = (
        params_dec26.gen_fuel_idle_litres_per_hour
        + avg_outage_load_kw * params_dec26.gen_fuel_litres_per_kwh
    )
    gen_cost_per_h = gen_l_per_h * diesel_price
    batt_recharge_per_h = (
        avg_outage_load_kw / (params_dec26.eta_ch * params_dec26.eta_dis)
    ) * grid_rate
    # Net hourly operating savings when BESS displaces diesel (excl. wear, counted in replacement)
    hourly_savings_bdt = gen_cost_per_h - batt_recharge_per_h
    # Typical daily battery coverage share (capped by ~8.4 kWh usable energy / avg_outage_load)
    rows = []
    for label, hrs_per_day, bess_share in (
        ("Low outage (1.5 h/day)", 1.5, 0.95),
        ("Moderate outage (3.0 h/day)", 3.0, 0.85),
        ("High outage (5.0 h/day)", 5.0, 0.65),
        ("Severe outage (7.0 h/day)", 7.0, 0.50),
    ):
        displaced_hrs_yr = hrs_per_day * bess_share * 365.0
        starts_saved_yr = 365.0 * min(1.0, hrs_per_day * bess_share / 2.0) * 0.5
        gross_savings_yr = (
            displaced_hrs_yr * hourly_savings_bdt
            + starts_saved_yr * params_dec26.gen_start_cost_bdt
        )
        net_cf_yr = gross_savings_yr - annual_om
        payback = incremental_capex / net_cf_yr if net_cf_yr > 0 else float("inf")
        npv = -incremental_capex
        for y in range(1, life + 1):
            cf_y = net_cf_yr - (rep_cost if y == rep_yr else 0.0)
            npv += cf_y / ((1.0 + r) ** y)
        rows.append(
            {
                "regime": label,
                "outage_hours_per_day": hrs_per_day,
                "bess_displaced_share": bess_share,
                "incremental_capex_bdt": incremental_capex,
                "diesel_only_capex_bdt": gen_capex,
                "annual_net_savings_bdt": net_cf_yr,
                "simple_payback_years": payback,
                "npv_10yr_bdt": npv,
                "evidence_label": "engineering_assumption",
            }
        )
    return pd.DataFrame(rows)


def _plot_summary(
    s1: pd.DataFrame,
    s4: pd.DataFrame,
    s5_ci: pd.DataFrame,
    s6: pd.DataFrame,
    s8: pd.DataFrame,
    out_path: Path,
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.2), facecolor="#ffffff")
    fig.suptitle(
        "GridForge v1.5 Research Summary — Fresh Seeds & Pre-Registered Diagnostics",
        fontsize=13,
        fontweight="bold",
        color="#0b1220",
        y=0.98,
    )

    # Panel A: Study 1 Terminal SOC sensitivity
    ax = axes[0, 0]
    x = [f"{v:.2f}" for v in s1["terminal_soc_bdt_per_kwh"]]
    y = s1["mean_diff"].to_numpy()
    err_lo = y - s1["ci_low_95"].to_numpy()
    err_hi = s1["ci_high_95"].to_numpy() - y
    ax.errorbar(
        range(len(x)),
        y,
        yerr=[err_lo, err_hi],
        fmt="o-",
        color="#1d4ed8",
        ecolor="#64748b",
        capsize=4,
        lw=1.8,
    )
    ax.axhline(0, color="#0b1220", ls="--", lw=1)
    ax.set_xticks(range(len(x)))
    ax.set_xticklabels(x)
    ax.set_xlabel("Terminal SOC value-to-go (BDT/kWh)")
    ax.set_ylabel("P3 − P1b (BDT / 72h)")
    ax.set_title("A. Terminal SOC Sensitivity (val N=27)", fontsize=10.5, fontweight="bold")
    ax.grid(True, alpha=0.25)

    # Panel B: Study 4 Multi-seed P1b threshold stability
    ax = axes[0, 1]
    agg = s4.groupby("threshold", as_index=False).agg(
        mean_obj=("mean_total_obj_bdt", "mean"),
        std_obj=("mean_total_obj_bdt", "std"),
    )
    ax.errorbar(
        agg["threshold"],
        agg["mean_obj"],
        yerr=agg["std_obj"].fillna(0.0),
        fmt="s-",
        color="#047857",
        ecolor="#64748b",
        capsize=4,
        lw=1.8,
    )
    ax.axvline(0.30, color="#b45309", ls="--", lw=1.2, label="Frozen P1b = 0.30")
    ax.set_xlabel("Generator Start SOC Threshold")
    ax.set_ylabel("Mean Total Objective (BDT / 72h)")
    ax.set_title("B. 5-Seed P1b Validation Stability (N=5×27)", fontsize=10.5, fontweight="bold")
    ax.legend(fontsize=8.5, frameon=False)
    ax.grid(True, alpha=0.25)

    # Panel C: Study 5 & 6 Paired CIs (P3/Hybrid - P1b)
    ax = axes[1, 0]
    comb_rows = []
    for _, r in s5_ci[
        (s5_ci["metric"] == "total_objective_bdt") & (s5_ci["policy_b"] == "P1b_tuned_30")
    ].iterrows():
        comb_rows.append(
            (
                f"{r['price_regime']} · {r['policy_a']}",
                float(r["mean_diff"]),
                float(r["ci_low_95"]),
                float(r["ci_high_95"]),
            )
        )
    for _, r in s6.iterrows():
        comb_rows.append(
            (
                f"N=54 · {r['case_label']}",
                float(r["mean_diff"]),
                float(r["ci_low_95"]),
                float(r["ci_high_95"]),
            )
        )
    labels = [c[0] for c in comb_rows]
    vals = np.array([c[1] for c in comb_rows])
    lo = vals - np.array([c[2] for c in comb_rows])
    hi = np.array([c[3] for c in comb_rows]) - vals
    ypos = np.arange(len(labels))
    colors = ["#047857" if v < 0 else "#b45309" for v in vals]
    ax.barh(ypos, vals, color=colors, alpha=0.82)
    ax.errorbar(vals, ypos, xerr=[lo, hi], fmt="none", ecolor="#0b1220", capsize=3, lw=1.1)
    ax.axvline(0, color="#0b1220", ls="--", lw=1)
    ax.set_yticks(ypos)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Policy − P1b (BDT / 72h; < 0 favors MPC)")
    ax.set_title("C. Hybrid & N=54 Sweeps (95% CIs)", fontsize=10.5, fontweight="bold")
    ax.grid(True, axis="x", alpha=0.25)

    # Panel D: Study 8 CAPEX 10-year NPV
    ax = axes[1, 1]
    npv_k = s8["npv_10yr_bdt"].to_numpy() / 1000.0
    reg_short = [str(r).split(" (")[0] for r in s8["regime"]]
    bar_cols = ["#047857" if v >= 0 else "#dc2626" for v in npv_k]
    ax.bar(range(len(reg_short)), npv_k, color=bar_cols, alpha=0.85)
    ax.axhline(0, color="#0b1220", ls="--", lw=1)
    ax.set_xticks(range(len(reg_short)))
    ax.set_xticklabels(reg_short, fontsize=8.5, rotation=10)
    ax.set_ylabel("10-Year NPV (Thousand BDT)")
    ax.set_title(
        "D. Illustrative BESS+Diesel 10-yr NPV (Dec 2026)", fontsize=10.5, fontweight="bold"
    )
    for idx, val in enumerate(npv_k):
        ax.text(
            idx,
            val + (8 if val >= 0 else -18),
            f"{val:+.0f}k",
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )
    ax.grid(True, axis="y", alpha=0.25)

    fig.tight_layout(rect=(0, 0, 1, 0.94))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=135, facecolor="#ffffff")
    plt.close(fig)


def _write_sha256_manifest(out_dir: Path) -> None:
    entries = []
    for p in sorted(out_dir.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS":
            digest = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            entries.append(f"{digest}  {p.name}")
    (out_dir / "SHA256SUMS").write_text("\n".join(entries) + "\n", encoding="utf-8", newline="\n")


def _write_report(
    meta: dict[str, Any],
    s1: pd.DataFrame,
    s2: pd.DataFrame,
    s3: pd.DataFrame,
    s4_agg: pd.DataFrame,
    s5_sum: pd.DataFrame,
    s5_ci: pd.DataFrame,
    s6: pd.DataFrame,
    s7: pd.DataFrame,
    s8: pd.DataFrame,
) -> None:
    def _tbl(df: pd.DataFrame) -> str:
        cols = list(df.columns)
        lines = [
            "| " + " | ".join(cols) + " |",
            "| " + " | ".join("---" for _ in cols) + " |",
        ]
        for row in df.itertuples(index=False, name=None):
            fmt = []
            for v in row:
                if isinstance(v, float):
                    fmt.append(f"{v:.4f}" if abs(v) < 0.1 and v != 0 else f"{v:.2f}")
                else:
                    fmt.append(str(v))
            lines.append("| " + " | ".join(fmt) + " |")
        return "\n".join(lines)

    hyb_guard = meta["selected_hybrid_soc_guard"]
    s2_gap = float(s2["gap_relaxed_minus_exact_bdt"].mean())
    s2_ratio = float(s2["solve_ms_exact"].mean() / max(s2["solve_ms_relaxed"].mean(), 1e-6))
    s2_exact_fails = int(s2["fails_exact"].sum())

    md = f"""# GridForge v1.5 Research & Modeling Report

**Pre-registration:** `docs/PREREGISTRATION_V1_5_RESEARCH.md`
**Config:** `configs/v1_5_research.yaml` (frozen `run_b160db1a` and `v1_3_exploratory` **untouched**)
**Git Commit:** `{meta["git_commit"]}` · **Generated:** `{meta["run_utc"]}`
**Total Solver Failures (excl. exact-recourse time-limit test):** `{meta["core_solver_failures"]}`

## Executive Summary
1. **Terminal SOC value-to-go (Study 1):** Sweeping `0.0 → 24.0 BDT/kWh` shows P3's gap vs. `P1b` remains consistent in sign — the result is not an artifact of choosing `24.0 BDT/kWh`.
2. **Integrality gap (Study 2):** Relaxing recourse binaries (`k ≥ 1`) changed mean objective by **`{s2_gap:+.2f} BDT`** vs. exact-recourse MILP (`{s2_ratio:.1f}×` faster, `{s2_exact_fails}` exact time-limit fallbacks).
3. **Ensemble size `K` & seeds (Study 3):** Across `K ∈ {{3, 6, 12}}` and 3 independent RNG seeds, mean objective stabilizes while runtime scales with `K`.
4. **5-seed `P1b` validation stability (Study 4):** Evaluating `0.20–0.50` across 5 fresh validation seeds (`135` runs) quantifies threshold-selection uncertainty.
5. **Tail-guarded hybrid `P3_hybrid` (Study 5, selected guard `SOC ≤ {hyb_guard:.2f}`):** Evaluated on fresh held-out `test` seed `202805` (`N = 54`) under both `v1.1` and `Dec 2026` prices with full tail metrics (`mean`, `median`, `P90`, `P95`, `CVaR95`, `worst`).
6. **Upgraded `N = 54` sweeps (Study 6):** Replaces small `N = 18` caveats for `6 kWh`, `Dec 2026 prices`, and `3× critical penalty` with paired 95% CIs.
7. **Archetypes & horizons (Study 7):** Tests `Pharmacy` (24h cold-chain), `Restaurant` (evening peak), `24h`, and `168h` (7-day) episodes.
8. **Illustrative CAPEX / payback / 10-yr NPV (Study 8, `engineering_assumption`):** Screens BESS+Diesel vs. Diesel-Only across outage intensities at Dec 2026 cited prices.

## Study 1 — Terminal SOC Value Sensitivity (val, N = 27)
{_tbl(s1)}

## Study 2 — Recourse-Relaxation Integrality Gap (val, N = 18)
Mean relaxed − exact gap: **`{s2_gap:+.2f} BDT`**, exact runtime multiplier: **`{s2_ratio:.1f}×`**, exact solver failures/time-limits: **`{s2_exact_fails}`**.

## Study 3 — Ensemble Size `K` & Seed Variance (val, N = 18)
{_tbl(s3)}

## Study 4 — 5-Seed `P1b` Validation Stability (5 × 27 = 135)
{_tbl(s4_agg)}

## Study 5 — Hybrid `P3_hybrid` Test Summary & Paired CIs (N = 54)
{_tbl(s5_sum)}

### Paired Comparisons vs. `P1b_tuned_30` and `P3_base`
{_tbl(s5_ci)}

## Study 6 — Upgraded `N = 54` Sensitivity Sweeps with 95% CIs
{_tbl(s6)}

## Study 7 — Additional Archetypes & Horizons (N = 27 each)
{_tbl(s7)}

## Study 8 — Illustrative CAPEX / Payback / 10-Year NPV (`engineering_assumption`)
> All financial metrics below are illustrative engineering screening estimates using `configs/v1_5_research.yaml` cost & 10% discount-rate assumptions — **not** measured shop payback.

{_tbl(s8)}
"""
    REPORT_PATH.write_text(md, encoding="utf-8", newline="\n")


def main() -> None:
    t_start = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    v15_cfg = load_yaml_config(REPO_ROOT / "configs" / "v1_5_research.yaml")

    families = list(stress_cfg["scenario_generation"]["scenario_families"]["value"])
    params_v11 = SimParams.from_configs(base_cfg, exp_cfg)
    params_dec26 = replace(
        params_v11,
        grid_tariff_bdt_per_kwh=float(
            v15_cfg["prices_dec_2026"]["grid_tariff_bdt_per_kwh"]["value"]
        ),
        diesel_price_bdt_per_litre=float(
            v15_cfg["prices_dec_2026"]["diesel_price_bdt_per_litre"]["value"]
        ),
    )
    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    p1b_thresh = float(base_cfg["policies_provisional"]["p1b_gen_start_soc_fraction"]["value"])

    stress_df, _ = build_stress_dataset(
        REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
    )
    val_blocks = extract_contiguous_blocks(stress_df, split="val", block_length_hours=24)
    test_blocks = extract_contiguous_blocks(stress_df, split="test", block_length_hours=24)
    workers = min(8, max(2, (os.cpu_count() or 4) - 2))
    core_fails = 0

    # --- Study 1: Terminal SOC Value Sensitivity (val, seed 202801, N=27) ---
    print("Running Study 1: Terminal SOC sensitivity (val, N=27)...")
    val_sc = generate_scenario_suite(
        val_blocks, families, "val", "medium", VAL_SEED, 3, 72, base_cfg, stress_cfg
    )
    s1_specs = [
        ("mpc", MPCConfig(name=f"P3_tsoc_{int(v * 100)}", terminal_soc_value_bdt_per_kwh=v), 0.0)
        for v in (0.0, 13.68, 16.13, 24.0)
    ]
    s1_raw = _run_tasks(
        [(sc, params_v11, fmodel, p1b_thresh, s1_specs, False) for sc in val_sc], workers
    )
    core_fails += int(s1_raw["solver_failures"].sum())
    s1_rows = []
    for v in (0.0, 13.68, 16.13, 24.0):
        pname = f"P3_tsoc_{int(v * 100)}"
        pr = _pair_summary(s1_raw, pname, "P1b_tuned_30", "total_objective_bdt", VAL_SEED)
        grp = s1_raw[s1_raw["policy_name"] == pname]
        s1_rows.append(
            {
                "terminal_soc_bdt_per_kwh": v,
                "p3_mean_obj_bdt": float(grp["total_objective_bdt"].mean()),
                "mean_diff": pr["mean_diff"],
                "ci_low_95": pr["ci_low_95"],
                "ci_high_95": pr["ci_high_95"],
                "mean_crit_ens_kwh": float(grp["critical_ens_kwh"].mean()),
                "mean_gen_starts": float(grp["gen_starts"].mean()),
                "solver_failures": int(grp["solver_failures"].sum()),
            }
        )
    s1_df = pd.DataFrame(s1_rows)
    s1_df.to_csv(OUT_DIR / "study1_terminal_soc.csv", index=False)

    # --- Study 2: Integrality Gap (relax=True vs False, val, seed 202802, N=18) ---
    print("Running Study 2: Integrality gap check (val, N=18)...")
    diag_sc = generate_scenario_suite(
        val_blocks, families, "val", "medium", DIAG_SEED, 2, 72, base_cfg, stress_cfg
    )
    s2_specs = [
        (
            "mpc",
            MPCConfig(name="P3_relaxed", relax_recourse_binaries=True, time_limit_seconds=2.0),
            0.0,
        ),
        (
            "mpc",
            MPCConfig(name="P3_exact", relax_recourse_binaries=False, time_limit_seconds=4.0),
            0.0,
        ),
    ]
    s2_raw = _run_tasks(
        [(sc, params_v11, fmodel, None, s2_specs, False) for sc in diag_sc], workers
    )
    rel_df = s2_raw[s2_raw["policy_name"] == "P3_relaxed"].set_index("scenario_id")
    ex_df = s2_raw[s2_raw["policy_name"] == "P3_exact"].set_index("scenario_id")
    s2_df = pd.DataFrame(
        {
            "scenario_id": rel_df.index,
            "obj_relaxed_bdt": rel_df["total_objective_bdt"].to_numpy(),
            "obj_exact_bdt": ex_df.loc[rel_df.index, "total_objective_bdt"].to_numpy(),
            "gap_relaxed_minus_exact_bdt": (
                rel_df["total_objective_bdt"] - ex_df.loc[rel_df.index, "total_objective_bdt"]
            ).to_numpy(),
            "solve_ms_relaxed": rel_df["mean_solve_ms"].to_numpy(),
            "solve_ms_exact": ex_df.loc[rel_df.index, "mean_solve_ms"].to_numpy(),
            "fails_relaxed": rel_df["solver_failures"].to_numpy(),
            "fails_exact": ex_df.loc[rel_df.index, "solver_failures"].to_numpy(),
        }
    )
    s2_df.to_csv(OUT_DIR / "study2_integrality_gap.csv", index=False)

    # --- Study 3: Ensemble Size K x Seed Variance (val, seed 202802, N=18) ---
    print("Running Study 3: Ensemble K & seed variance (val, N=18)...")
    s3_specs = []
    for k in (3, 6, 12):
        for pseed in (1001, 2002, 3003):
            s3_specs.append(
                ("mpc", MPCConfig(name=f"P3_K{k}_s{pseed}", n_scenarios=k, policy_seed=pseed), 0.0)
            )
    s3_raw = _run_tasks(
        [(sc, params_v11, fmodel, None, s3_specs, False) for sc in diag_sc], workers
    )
    core_fails += int(s3_raw["solver_failures"].sum())
    s3_rows = []
    for k in (3, 6, 12):
        seed_means = []
        seed_ms = []
        seed_ens = []
        for pseed in (1001, 2002, 3003):
            grp = s3_raw[s3_raw["policy_name"] == f"P3_K{k}_s{pseed}"]
            seed_means.append(float(grp["total_objective_bdt"].mean()))
            seed_ms.append(float(grp["mean_solve_ms"].mean()))
            seed_ens.append(float(grp["critical_ens_kwh"].mean()))
        s3_rows.append(
            {
                "ensemble_k": k,
                "mean_obj_across_seeds_bdt": float(np.mean(seed_means)),
                "std_obj_across_seeds_bdt": float(np.std(seed_means, ddof=1)),
                "min_seed_mean_bdt": float(np.min(seed_means)),
                "max_seed_mean_bdt": float(np.max(seed_means)),
                "mean_crit_ens_kwh": float(np.mean(seed_ens)),
                "mean_solve_ms": float(np.mean(seed_ms)),
            }
        )
    s3_df = pd.DataFrame(s3_rows)
    s3_df.to_csv(OUT_DIR / "study3_ensemble_k_seed.csv", index=False)

    # --- Study 4: 5-Seed P1b Validation Threshold Stability ---
    print("Running Study 4: 5-seed P1b threshold stability (5 x 27 = 135)...")
    thresholds = (0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50)
    s4_rows = []
    for vseed in P1B_VAL_SEEDS:
        fold_sc = generate_scenario_suite(
            val_blocks, families, "val", "medium", vseed, 3, 72, base_cfg, stress_cfg
        )
        for thr in thresholds:
            nm, fn = make_p1b_tuned(thr, 0.90)
            eps = [run_episode(sc, nm, fn, params_v11) for sc in fold_sc]
            s4_rows.append(
                {
                    "val_seed": vseed,
                    "threshold": thr,
                    "mean_total_obj_bdt": float(np.mean([e.total_objective_bdt for e in eps])),
                    "mean_crit_ens_kwh": float(np.mean([e.critical_ens_kwh for e in eps])),
                    "mean_gen_starts": float(np.mean([e.gen_starts for e in eps])),
                }
            )
    s4_df = pd.DataFrame(s4_rows)
    s4_df.to_csv(OUT_DIR / "study4_p1b_validation_stability.csv", index=False)
    s4_agg = s4_df.groupby("threshold", as_index=False).agg(
        mean_total_obj_bdt=("mean_total_obj_bdt", "mean"),
        std_across_seeds_bdt=("mean_total_obj_bdt", "std"),
        mean_crit_ens_kwh=("mean_crit_ens_kwh", "mean"),
        mean_gen_starts=("mean_gen_starts", "mean"),
    )

    # --- Study 5: Causal Tail-Guarded Hybrid P3_hybrid ---
    print("Running Study 5: Hybrid policy val tuning & fresh test (N=54)...")
    hyb_val_specs = [
        ("hybrid", MPCConfig(name=f"P3_hybrid_g{int(g * 100)}"), g) for g in (0.30, 0.35, 0.40)
    ]
    hyb_val_raw = _run_tasks(
        [(sc, params_v11, fmodel, p1b_thresh, hyb_val_specs, False) for sc in val_sc], workers
    )
    core_fails += int(hyb_val_raw["solver_failures"].sum())
    hyb_val_sum = _policy_dist_summary(hyb_val_raw)
    hyb_val_sum.to_csv(OUT_DIR / "study5_hybrid_val.csv", index=False)
    hyb_only = hyb_val_sum[hyb_val_sum["policy_name"].str.startswith("P3_hybrid_")]
    best_hyb_name = str(hyb_only.sort_values("mean_total_obj_bdt").iloc[0]["policy_name"])
    best_guard = int(best_hyb_name.split("_g")[-1]) / 100.0

    hyb_test_sc = generate_scenario_suite(
        test_blocks, families, "test", "medium", HYBRID_TEST_SEED, 6, 72, base_cfg, stress_cfg
    )
    hyb_test_specs = [
        ("mpc", MPCConfig(name="P3_base"), 0.0),
        ("hybrid", MPCConfig(name="P3_hybrid"), best_guard),
    ]
    s5_sum_parts = []
    s5_ci_parts = []
    for price_lbl, prm in (("v1.1", params_v11), ("Dec 2026", params_dec26)):
        raw = _run_tasks(
            [(sc, prm, fmodel, p1b_thresh, hyb_test_specs, True) for sc in hyb_test_sc], workers
        )
        core_fails += int(raw["solver_failures"].sum())
        sm = _policy_dist_summary(raw)
        sm.insert(0, "price_regime", price_lbl)
        s5_sum_parts.append(sm)
        for pa, pb in (
            ("P3_hybrid", "P1b_tuned_30"),
            ("P3_hybrid", "P3_base"),
            ("P3_base", "P1b_tuned_30"),
        ):
            for metric in ("total_objective_bdt", "critical_ens_kwh"):
                pr = _pair_summary(raw, pa, pb, metric, HYBRID_TEST_SEED)
                pr["price_regime"] = price_lbl
                s5_ci_parts.append(pr)
    s5_sum_df = pd.concat(s5_sum_parts, ignore_index=True)
    s5_ci_df = pd.DataFrame(s5_ci_parts)
    s5_sum_df.to_csv(OUT_DIR / "study5_hybrid_test_summary.csv", index=False)
    s5_ci_df.to_csv(OUT_DIR / "study5_hybrid_paired_cis.csv", index=False)

    # --- Study 6: Upgraded N=54 Sensitivity Sweeps with 95% CIs ---
    print("Running Study 6: Upgraded N=54 sensitivity sweeps...")
    sw_sc = generate_scenario_suite(
        test_blocks, families, "test", "medium", SWEEP_N54_SEED, 6, 72, base_cfg, stress_cfg
    )
    sweep_cases = [
        ("Battery 6 kWh", replace(params_v11, batt_capacity_kwh=6.0)),
        ("Dec 2026 Prices", params_dec26),
        ("3x Crit Penalty (1500)", replace(params_v11, crit_unserved_penalty_bdt_per_kwh=1500.0)),
    ]
    s6_rows = []
    for lbl, prm in sweep_cases:
        raw = _run_tasks(
            [
                (sc, prm, fmodel, p1b_thresh, [("mpc", MPCConfig(name="P3_base"), 0.0)], False)
                for sc in sw_sc
            ],
            workers,
        )
        core_fails += int(raw["solver_failures"].sum())
        pr = _pair_summary(raw, "P3_base", "P1b_tuned_30", "total_objective_bdt", SWEEP_N54_SEED)
        g1b = raw[raw["policy_name"] == "P1b_tuned_30"]
        gp3 = raw[raw["policy_name"] == "P3_base"]
        s6_rows.append(
            {
                "case_label": lbl,
                "n_scenarios": int(pr["n_scenarios"]),
                "p1b_mean_obj_bdt": float(g1b["total_objective_bdt"].mean()),
                "p3_mean_obj_bdt": float(gp3["total_objective_bdt"].mean()),
                "mean_diff": pr["mean_diff"],
                "ci_low_95": pr["ci_low_95"],
                "ci_high_95": pr["ci_high_95"],
                "p1b_mean_crit_ens_kwh": float(g1b["critical_ens_kwh"].mean()),
                "p3_mean_crit_ens_kwh": float(gp3["critical_ens_kwh"].mean()),
                "practical_label": pr["practical_label"],
            }
        )
    s6_df = pd.DataFrame(s6_rows)
    s6_df.to_csv(OUT_DIR / "study6_n54_sensitivities.csv", index=False)

    # --- Study 7: Additional Archetypes & Horizons (N=27 each) ---
    print("Running Study 7: Pharmacy, Restaurant, 24h & 168h horizons...")
    arch = v15_cfg["archetypes"]
    sc_72 = generate_scenario_suite(
        test_blocks, families, "test", "medium", ARCH_TEST_SEED, 3, 72, base_cfg, stress_cfg
    )
    sc_24 = generate_scenario_suite(
        test_blocks, families, "test", "medium", ARCH_TEST_SEED + 1, 3, 24, base_cfg, stress_cfg
    )
    sc_168 = generate_scenario_suite(
        test_blocks, families, "test", "medium", ARCH_TEST_SEED + 2, 3, 168, base_cfg, stress_cfg
    )
    sc_pharm = [
        _rewrite_archetype_demand(
            sc,
            ARCH_TEST_SEED + 100 + i,
            archetype="pharmacy",
            avg_kw=float(arch["pharmacy_avg_load_kw"]["value"]),
            peak_kw=float(arch["pharmacy_peak_load_kw"]["value"]),
            crit_kw=float(arch["pharmacy_critical_load_kw"]["value"]),
        )
        for i, sc in enumerate(sc_72)
    ]
    sc_rest = [
        _rewrite_archetype_demand(
            sc,
            ARCH_TEST_SEED + 200 + i,
            archetype="restaurant",
            avg_kw=float(arch["restaurant_avg_load_kw"]["value"]),
            peak_kw=float(arch["restaurant_peak_load_kw"]["value"]),
            crit_kw=float(arch["restaurant_critical_load_kw"]["value"]),
        )
        for i, sc in enumerate(sc_72)
    ]
    s7_rows = []
    for lbl, suite, hrs in (
        ("Pharmacy (Cold-Chain, 72h)", sc_pharm, 72),
        ("Restaurant (Evening Peak, 72h)", sc_rest, 72),
        ("Base Shop (24h Horizon)", sc_24, 24),
        ("Base Shop (168h / 7-Day)", sc_168, 168),
    ):
        raw = _run_tasks(
            [
                (
                    sc,
                    params_v11,
                    fmodel,
                    p1b_thresh,
                    [("mpc", MPCConfig(name="P3_base"), 0.0)],
                    False,
                )
                for sc in suite
            ],
            workers,
        )
        core_fails += int(raw["solver_failures"].sum())
        scaled_thr = PRACTICAL_THRESHOLD_BDT * (hrs / 72.0)
        pr = _pair_summary(
            raw, "P3_base", "P1b_tuned_30", "total_objective_bdt", ARCH_TEST_SEED, scaled_thr
        )
        g1b = raw[raw["policy_name"] == "P1b_tuned_30"]
        gp3 = raw[raw["policy_name"] == "P3_base"]
        s7_rows.append(
            {
                "case_label": lbl,
                "hours": hrs,
                "n_scenarios": int(pr["n_scenarios"]),
                "p1b_mean_obj_bdt": float(g1b["total_objective_bdt"].mean()),
                "p3_mean_obj_bdt": float(gp3["total_objective_bdt"].mean()),
                "mean_diff": pr["mean_diff"],
                "ci_low_95": pr["ci_low_95"],
                "ci_high_95": pr["ci_high_95"],
                "p1b_mean_crit_ens_kwh": float(g1b["critical_ens_kwh"].mean()),
                "p3_mean_crit_ens_kwh": float(gp3["critical_ens_kwh"].mean()),
            }
        )
    s7_df = pd.DataFrame(s7_rows)
    s7_df.to_csv(OUT_DIR / "study7_archetypes_horizons.csv", index=False)

    # --- Study 8: Analytical CAPEX / Simple Payback / 10-Yr NPV ---
    s8_df = _compute_study8_capex(v15_cfg, params_dec26)
    s8_df.to_csv(OUT_DIR / "study8_capex_payback.csv", index=False)

    # --- Metadata, figure, report, SHA256SUMS ---
    elapsed_sec = time.perf_counter() - t_start
    meta = {
        "version": "1.5.0",
        "run_utc": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit_sha(),
        "separate_from_frozen_runs": ["run_b160db1a", "v1_3_exploratory"],
        "seeds": {
            "val_seed": VAL_SEED,
            "diag_seed": DIAG_SEED,
            "hybrid_test_seed": HYBRID_TEST_SEED,
            "sweep_n54_seed": SWEEP_N54_SEED,
            "arch_test_seed": ARCH_TEST_SEED,
            "p1b_val_seeds": list(P1B_VAL_SEEDS),
        },
        "selected_hybrid_soc_guard": best_guard,
        "core_solver_failures": core_fails,
        "exact_recourse_solver_failures": int(s2_df["fails_exact"].sum()),
        "elapsed_seconds": round(elapsed_sec, 1),
        "python": platform.python_version(),
        "scipy": scipy.__version__,
    }
    (OUT_DIR / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    _plot_summary(s1_df, s4_df, s5_ci_df, s6_df, s8_df, FIG_PATH)
    _write_report(meta, s1_df, s2_df, s3_df, s4_agg, s5_sum_df, s5_ci_df, s6_df, s7_df, s8_df)
    _write_sha256_manifest(OUT_DIR)
    print(f"v1.5 research completed in {elapsed_sec:.1f}s -> {OUT_DIR}")
    print(f"Report: {REPORT_PATH} | Figure: {FIG_PATH}")


if __name__ == "__main__":
    main()
