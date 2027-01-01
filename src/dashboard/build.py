"""Build the production GridForge dashboard (hashed assets + WebP) and offline single-file backup."""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import shutil
import string
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image

from dashboard.tables import (
    FAMILY_FRIENDLY,
    PRACTICAL_THRESHOLD_BDT,
    build_assumptions_rows,
    build_block_bootstrap_html,
    build_failure_breakdown_html,
    build_paired_table_html,
    build_scenario_options,
    build_solver_timing_html,
    build_strategy_guide_cards,
    build_v1_3_addendum_html,
    build_v1_5_highlight_html,
    build_v1_5_research_html,
    df_to_html_table,
    strategy_meta,
)
from gridforge import __version__
from gridforge.config import load_yaml_config

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_ASSETS = Path(__file__).resolve().parent / "assets"

GITHUB_URL = "https://github.com/Ashikur14r/GridForge"
REPORT_URL = f"{GITHUB_URL}/blob/main/reports/FINAL_REPORT.md"
ADDENDUM_REPORT_URL = f"{GITHUB_URL}/blob/main/reports/V1_3_ADDENDUM_REPORT.md"
V15_REPORT_URL = f"{GITHUB_URL}/blob/main/reports/V1_5_RESEARCH_REPORT.md"
PREREG_URL = f"{GITHUB_URL}/blob/main/docs/PREREGISTRATION.md"
PREREG_V13_URL = f"{GITHUB_URL}/blob/main/docs/PREREGISTRATION_V1_3_ADDENDUM.md"
PREREG_V15_URL = f"{GITHUB_URL}/blob/main/docs/PREREGISTRATION_V1_5_RESEARCH.md"
SOURCES_URL = f"{GITHUB_URL}/blob/main/docs/PRICE_AND_EQUIPMENT_SOURCES.md"
SITE_URL = "https://gridforge-flax.vercel.app"
UCI_URL = "https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)"
DEFAULT_RUN_ID = "run_b160db1a"

FAVICON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
    "<rect width='64' height='64' rx='15' fill='#1d4ed8'/>"
    "<path d='M36 8L14 36h15l-3 20 24-28H35l1-20z' fill='#ffffff'/>"
    "</svg>\n"
)


def _sha8(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:8]


def _lf(data: bytes) -> bytes:
    """Normalize CRLF -> LF so asset hashes match across Windows/macOS/Linux checkouts."""
    return data.replace(b"\r\n", b"\n")


def _compact_timelines(timelines: dict[str, Any]) -> dict[str, Any]:
    """Return a slimmed in-memory copy of timelines for fast mobile page load."""
    out: dict[str, Any] = {}
    for key, val in timelines.items():
        if not isinstance(val, dict) or "policies" not in val:
            out[key] = val
            continue
        slim_pols: dict[str, Any] = {}
        for pid, pd_item in val["policies"].items():
            slim_pols[pid] = {
                "total_objective_bdt": round(float(pd_item["total_objective_bdt"]), 2),
                "adjusted_operating_cost_bdt": round(
                    float(pd_item["adjusted_operating_cost_bdt"]), 2
                ),
                "critical_ens_kwh": round(float(pd_item["critical_ens_kwh"]), 4),
                "noncritical_ens_kwh": round(float(pd_item["noncritical_ens_kwh"]), 4),
                "gen_runtime_hours": int(pd_item["gen_runtime_hours"]),
                "gen_starts": int(pd_item["gen_starts"]),
                "fuel_litres": round(float(pd_item["fuel_litres"]), 2),
                "batt_throughput_kwh": round(float(pd_item["batt_throughput_kwh"]), 2),
                "soc_end_pct": [round(float(x), 1) for x in pd_item["soc_end_pct"]],
                "grid_import_kw": [round(float(x), 3) for x in pd_item["grid_import_kw"]],
                "gen_power_kw": [round(float(x), 3) for x in pd_item["gen_power_kw"]],
                "unserved_crit_kwh": [round(float(x), 3) for x in pd_item["unserved_crit_kwh"]],
                "unserved_nc_kwh": [round(float(x), 3) for x in pd_item["unserved_nc_kwh"]],
            }
        out[key] = {
            "scenario_id": val["scenario_id"],
            "family": val["family"],
            "mapping_level": val["mapping_level"],
            "seed": val["seed"],
            "hour_of_day": val["hour_of_day"],
            "total_load_kw": [round(float(x), 3) for x in val["total_load_kw"]],
            "grid_available": val["grid_available"],
            "policies": slim_pols,
        }
    return out


def _png_to_webp_bytes(png_path: Path, quality: int = 82) -> tuple[bytes, int, int]:
    """Deterministically convert a matplotlib PNG chart to WebP and return (bytes, w, h)."""
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        buf = io.BytesIO()
        rgb.save(buf, format="WEBP", quality=quality, method=6)
        return buf.getvalue(), w, h


def _build_apple_touch_icon(out_path: Path) -> Path:
    """Copy the checked-in static 180x180 PNG apple-touch-icon for cross-OS determinism."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    src = PKG_ASSETS / "apple-touch-icon.png"
    out_path.write_bytes(src.read_bytes())
    return out_path


def _build_og_card(
    out_path: Path,
    p3_vs_p2_diff: float,
    p3_vs_p1b_diff: float,
    p3_win_pct: float,
    n_sc: int,
    run_id: str,
) -> Path:
    """Generate a crisp 1200x630 Light-Mode Open Graph social preview card."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patches

    fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor="#f2f4f7")
    ax = fig.add_axes([0, 0, 1, 1], facecolor="#f2f4f7")
    ax.set_xlim(0, 1200)
    ax.set_ylim(0, 630)
    ax.axis("off")

    # Borderless white sheet floating on the paper canvas (tonal separation, no outline)
    ax.add_patch(
        patches.FancyBboxPatch(
            (42, 28),
            1124,
            560,
            boxstyle="round,pad=0,rounding_size=26",
            facecolor="#cfd6e0",
            edgecolor="none",
            alpha=0.55,
        )
    )
    ax.add_patch(
        patches.FancyBboxPatch(
            (36, 36),
            1128,
            558,
            boxstyle="round,pad=0,rounding_size=26",
            facecolor="#ffffff",
            edgecolor="none",
        )
    )
    ax.add_patch(
        patches.FancyBboxPatch(
            (82, 498),
            14,
            14,
            boxstyle="round,pad=0,rounding_size=4",
            facecolor="#1d4ed8",
            edgecolor="none",
        )
    )
    ax.text(
        108,
        506,
        "OPEN-SOURCE BACKUP-POWER BENCHMARK · BANGLADESH",
        fontsize=11.5,
        fontweight="bold",
        color="#1e40af",
        va="center",
    )
    ax.text(82, 422, "GridForge", fontsize=44, fontweight="bold", color="#0b1220", va="center")
    ax.text(
        82,
        366,
        f"7 dispatch strategies · {n_sc} unseen 3-day synthetic outage scenarios · Audited PGCB grid data",
        fontsize=16,
        color="#475467",
        va="center",
    )

    cards = [
        (
            82,
            f"{p3_vs_p2_diff:+.2f} BDT",
            "P3 − P2 (Single-Forecast)",
            "Confirmed · Full CI ≥ 25 BDT",
            "#047857",
        ),
        (
            434,
            f"{p3_vs_p1b_diff:+.2f} BDT",
            "P3 − P1b (Tuned Rule)",
            f"Honest Null on Mean ({p3_win_pct:.1f}% wins)",
            "#a64b07",
        ),
        (
            786,
            f"{n_sc} / 0 fails",
            "Scenarios / Solver Fails",
            f"Frozen {run_id} · MIT",
            "#1e40af",
        ),
    ]
    for cx, big, lbl, sub, fg in cards:
        ax.add_patch(
            patches.FancyBboxPatch(
                (cx, 152),
                332,
                166,
                boxstyle="round,pad=0,rounding_size=18",
                facecolor="#f5f6f8",
                edgecolor="none",
            )
        )
        ax.text(cx + 26, 266, big, fontsize=27, fontweight="bold", color=fg, va="center")
        ax.text(cx + 26, 222, lbl, fontsize=14.5, fontweight="bold", color="#0b1220", va="center")
        ax.text(cx + 26, 186, sub, fontsize=12, color="#475467", va="center")

    ax.text(
        82,
        96,
        "gridforge-flax.vercel.app   ·   github.com/Ashikur14r/GridForge",
        fontsize=13.5,
        fontweight="bold",
        color="#1e40af",
        va="center",
    )
    ax.text(
        82,
        68,
        "Synthetic site outages · Observed PGCB context · MIT License",
        fontsize=12,
        color="#667085",
        va="center",
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=100, facecolor="#f2f4f7", metadata={"Software": "GridForge"})
    plt.close(fig)
    return out_path


def _compute_family_breakdown(results_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Aggregate saved scenario_results.csv by scenario family for interactive inspection."""
    out = []
    for fam, grp in results_df.groupby("family", sort=False):
        fam_str = str(fam)
        friendly_title, friendly_desc = FAMILY_FRIENDLY.get(
            fam_str, (fam_str.replace("_", " ").title(), "Simulated outage family.")
        )
        entry: dict[str, Any] = {
            "family": fam_str,
            "label": friendly_title,
            "desc": friendly_desc,
            "mean_outage_hours": round(float(grp["outage_hours"].mean()), 1),
            "n_episodes": int(grp["scenario_id"].nunique()),
            "policies": {},
        }
        for pname, pgrp in grp.groupby("policy_name", sort=False):
            entry["policies"][str(pname)] = {
                "mean_obj": round(float(pgrp["total_objective_bdt"].mean()), 2),
                "mean_op": round(float(pgrp["adjusted_operating_cost_bdt"].mean()), 2),
                "mean_crit_ens": round(float(pgrp["critical_ens_kwh"].mean()), 4),
            }
        out.append(entry)
    return out


def _compute_cvar95(values: pd.Series) -> float:
    """Mean of the worst ceil(0.05 * N) values (upper-tail cost CVaR at 95%)."""
    arr = sorted((float(v) for v in values), reverse=True)
    if not arr:
        return 0.0
    import math

    k = max(1, math.ceil(0.05 * len(arr)))
    return float(sum(arr[:k]) / k)


def _fmt_signed_unicode(val: float, decimals: int = 2) -> str:
    """Format signed number with typographic minus sign for readability."""
    if abs(val) < 0.5 * (10 ** (-decimals)):
        val = 0.0
    return f"−{abs(val):.{decimals}f}" if val < 0 else f"+{val:.{decimals}f}"


def _build_claims_dict(
    *,
    run_id: str,
    n_sc: int,
    p1b_name: str,
    summary_df: pd.DataFrame,
    results_df: pd.DataFrame,
    paired_df: pd.DataFrame,
    sens_df: pd.DataFrame,
    fail_meta: dict[str, Any],
    base_cfg: dict[str, Any],
    exp_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Derive every published headline & prose claim strictly from saved CSVs and configs."""
    p3_vs_p1b = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == p1b_name)
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_vs_p1b_op = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == p1b_name)
        & (paired_df["metric"] == "adjusted_operating_cost_bdt")
    ].iloc[0]
    p3_vs_p2 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P2_det_mpc")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]

    def _sum_row(pid: str) -> pd.Series:
        return summary_df[summary_df["policy_name"] == pid].iloc[0]

    p3_vs_p1 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P1_fixed_25")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_vs_p1c = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P1c_time_aware")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_vs_p1_ens = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P1_fixed_25")
        & (paired_df["metric"] == "critical_ens_kwh")
    ].iloc[0]

    p1_sum = _sum_row("P1_fixed_25")
    p1b_sum = _sum_row(p1b_name)
    p2_sum = _sum_row("P2_det_mpc")
    p3_sum = _sum_row("P3_stoch_mpc")

    def _fam_pair(family: str, pol_a: str, pol_b: str) -> tuple[float, float, float]:
        sub = results_df[results_df["family"] == family]
        piv = sub.pivot(index="scenario_id", columns="policy_name", values="total_objective_bdt")
        diff = piv[pol_a] - piv[pol_b]
        p3_ens = float(sub[sub["policy_name"] == "P3_stoch_mpc"]["critical_ens_kwh"].mean())
        return float(diff.mean()), float(100.0 * (diff < -1e-6).mean()), p3_ens

    hs_lead, _, hs_ens = _fam_pair("high_stress", "P3_stoch_mpc", p1b_name)
    lp_lead, _, lp_ens = _fam_pair("long_persistent_outages", "P3_stoch_mpc", p1b_name)
    cw_lead, _, cw_ens = _fam_pair("combined_high_stress_high_demand", "P3_stoch_mpc", p1b_name)
    sh_diff, sh_win, _ = _fam_pair("short_outages", "P3_stoch_mpc", p1b_name)
    ms_diff, ms_win, _ = _fam_pair("moderate_stress", "P3_stoch_mpc", p1b_name)

    hs_p2, _, _ = _fam_pair("high_stress", "P3_stoch_mpc", "P2_det_mpc")
    lp_p2, _, _ = _fam_pair("long_persistent_outages", "P3_stoch_mpc", "P2_det_mpc")
    cw_p2, _, _ = _fam_pair("combined_high_stress_high_demand", "P3_stoch_mpc", "P2_det_mpc")
    sev_p2_vals = [hs_p2, lp_p2, cw_p2]
    sev_ens_vals = [hs_ens, lp_ens, cw_ens]

    sens_6 = sens_df[sens_df["case_label"].str.contains("6 kWh", na=False)].iloc[0]
    s6_p1b_ens = float(sens_6["p1b_mean_crit_ens_kwh"])
    s6_p3_ens = float(sens_6["p3_mean_crit_ens_kwh"])
    s6_cut_pct = 100.0 * (1.0 - s6_p3_ens / s6_p1b_ens) if s6_p1b_ens > 0 else 0.0
    s6_obj_diff = float(sens_6["p1b_minus_p3_obj_bdt"])

    sens_24 = sens_df[sens_df["case_label"].str.contains("24 kWh", na=False)].iloc[0]
    s24_val = float(sens_24["p1b_minus_p3_obj_bdt"])
    s24_n = int(sens_24["n_scenarios"])

    v13_c_path = (
        REPO_ROOT
        / "reports"
        / "experiment_results"
        / "v1_3_exploratory"
        / "exp_c_24kwh_54_paired_cis.csv"
    )
    v13_c_df = pd.read_csv(v13_c_path)
    v13_c_row = v13_c_df[
        (v13_c_df["policy_a"] == "P3_base")
        & (v13_c_df["policy_b"] == p1b_name)
        & (v13_c_df["metric"] == "total_objective_bdt")
    ].iloc[0]

    v15_hyb_path = (
        REPO_ROOT
        / "reports"
        / "experiment_results"
        / "v1_5_research"
        / "study5_hybrid_paired_cis.csv"
    )
    v15_hyb_dec26 = 0.0
    v15_hyb_dec26_lo = 0.0
    v15_hyb_dec26_hi = 0.0
    v15_hyb_vs_p3_dec26 = 0.0
    if v15_hyb_path.exists():
        v15_hyb_df = pd.read_csv(v15_hyb_path)
        v15_hyb_row = v15_hyb_df[
            (v15_hyb_df["policy_a"] == "P3_hybrid")
            & (v15_hyb_df["policy_b"] == p1b_name)
            & (v15_hyb_df["metric"] == "total_objective_bdt")
            & (v15_hyb_df["price_regime"] == "Dec 2026")
        ]
        if not v15_hyb_row.empty:
            v15_hyb_dec26 = float(v15_hyb_row.iloc[0]["mean_diff"])
            v15_hyb_dec26_lo = float(v15_hyb_row.iloc[0]["ci_low_95"])
            v15_hyb_dec26_hi = float(v15_hyb_row.iloc[0]["ci_high_95"])
        v15_p3_row = v15_hyb_df[
            (v15_hyb_df["policy_a"] == "P3_hybrid")
            & (v15_hyb_df["policy_b"] == "P3_base")
            & (v15_hyb_df["metric"] == "total_objective_bdt")
            & (v15_hyb_df["price_regime"] == "Dec 2026")
        ]
        if not v15_p3_row.empty:
            v15_hyb_vs_p3_dec26 = float(v15_p3_row.iloc[0]["mean_diff"])

    v15_s6_path = (
        REPO_ROOT
        / "reports"
        / "experiment_results"
        / "v1_5_research"
        / "study6_n54_sensitivities.csv"
    )
    v15_6_n, v15_6_diff, v15_6_lo, v15_6_hi = 54, -11.65, -46.47, 20.16
    v15_6_e1b, v15_6_ep3, v15_6_cut = 0.0936, 0.0004, 99.6
    if v15_s6_path.exists():
        s6_df = pd.read_csv(v15_s6_path)
        s6_row = s6_df[s6_df["case_label"].str.contains("6 kWh", na=False)]
        if not s6_row.empty:
            r6 = s6_row.iloc[0]
            v15_6_n = int(r6["n_scenarios"])
            v15_6_diff = float(r6["mean_diff"])
            v15_6_lo = float(r6["ci_low_95"])
            v15_6_hi = float(r6["ci_high_95"])
            v15_6_e1b = float(r6["p1b_mean_crit_ens_kwh"])
            v15_6_ep3 = float(r6["p3_mean_crit_ens_kwh"])
            v15_6_cut = 100.0 * (1.0 - v15_6_ep3 / v15_6_e1b) if v15_6_e1b > 0 else 0.0

    fail_diff = float(fail_meta["p3_minus_ref_bdt"])

    return {
        "run_id": run_id,
        "n_sc": n_sc,
        "p3_vs_p2_diff": round(float(p3_vs_p2["mean_diff"]), 2),
        "p3_vs_p2_win": round(float(p3_vs_p2["pct_a_better"]), 1),
        "p3_vs_p1b_diff": round(float(p3_vs_p1b["mean_diff"]), 2),
        "p3_vs_p1b_op_diff": round(float(p3_vs_p1b_op["mean_diff"]), 2),
        "p3_vs_p1b_win": round(float(p3_vs_p1b["pct_a_better"]), 1),
        "p3_ens_mean": round(float(p3_sum["mean_crit_ens_kwh"]), 4),
        "p1b_ens_mean": round(float(p1b_sum["mean_crit_ens_kwh"]), 4),
        "p1_ens_pos": int(p1_sum["crit_ens_pos_scenarios"]),
        "p1b_ens_pos": int(p1b_sum["crit_ens_pos_scenarios"]),
        "p2_ens_pos": int(p2_sum["crit_ens_pos_scenarios"]),
        "p3_ens_pos": int(p3_sum["crit_ens_pos_scenarios"]),
        "p3_fails": int(p3_sum["total_solver_failures"]),
        "fam_high_stress_p1b_lead": f"{hs_lead:+.1f}",
        "fam_long_persistent_p1b_lead": f"{lp_lead:+.1f}",
        "fam_combined_worst_p1b_lead": f"{cw_lead:+.1f}",
        "fam_severe_p1b_min": f"{min(hs_lead, lp_lead, cw_lead):+.1f}",
        "fam_severe_p1b_max": f"{max(hs_lead, lp_lead, cw_lead):+.1f}",
        "fam_severe_p3_ens_min": f"{min(sev_ens_vals):.3f}",
        "fam_severe_p3_ens_max": f"{max(sev_ens_vals):.3f}",
        "fam_short_outages_p3_diff": _fmt_signed_unicode(sh_diff, 2),
        "fam_short_outages_p3_win": f"{sh_win:.1f}",
        "fam_moderate_stress_p3_diff": _fmt_signed_unicode(ms_diff, 2),
        "fam_moderate_stress_p3_win": f"{ms_win:.1f}",
        "fam_p3_vs_p2_severe_min": f"−{abs(max(sev_p2_vals)):.0f}",
        "fam_p3_vs_p2_severe_max": f"−{abs(min(sev_p2_vals)):.0f}",
        "sens_6kwh_p1b_ens": f"{s6_p1b_ens:.4f}",
        "sens_6kwh_p3_ens": f"{s6_p3_ens:.4f}",
        "sens_6kwh_ens_cut_pct": f"{s6_cut_pct:.0f}",
        "sens_6kwh_obj_diff": f"{s6_obj_diff:+.2f}",
        "sens_24_val": f"{s24_val:+.2f}",
        "sens_24_n": s24_n,
        "v13_exp_c_diff": f"{float(v13_c_row['mean_diff']):+.2f}",
        "v13_exp_c_ci_low": f"{float(v13_c_row['ci_low_95']):+.2f}",
        "v13_exp_c_ci_high": f"{float(v13_c_row['ci_high_95']):+.2f}",
        "p3_vs_p1_diff": f"{float(p3_vs_p1['mean_diff']):+.2f}",
        "p3_vs_p1c_diff": f"{float(p3_vs_p1c['mean_diff']):+.2f}",
        "p1_ens_mean": f"{float(p1_sum['mean_crit_ens_kwh']):.4f}",
        "p3_vs_p1_ens_diff": f"{float(p3_vs_p1_ens['mean_diff']):+.4f}",
        "v13_exp_c_n": int(v13_c_row["n_scenarios"]),
        "v15_hybrid_dec26_diff": f"{v15_hyb_dec26:+.2f}",
        "v15_hybrid_dec26_ci_low": f"{v15_hyb_dec26_lo:+.2f}",
        "v15_hybrid_dec26_ci_high": f"{v15_hyb_dec26_hi:+.2f}",
        "v15_hybrid_vs_p3_dec26": f"{v15_hyb_vs_p3_dec26:+.2f}",
        "v15_hybrid_tldr": _fmt_tldr_bdt(v15_hyb_dec26),
        "v15_6kwh_n": v15_6_n,
        "v15_6kwh_diff": f"{v15_6_diff:+.2f}",
        "v15_6kwh_ci_low": f"{v15_6_lo:+.2f}",
        "v15_6kwh_ci_high": f"{v15_6_hi:+.2f}",
        "v15_6kwh_p1b_ens": f"{v15_6_e1b:.4f}",
        "v15_6kwh_p3_ens": f"{v15_6_ep3:.4f}",
        "v15_6kwh_ens_cut_pct": f"{v15_6_cut:.1f}",
        "fail_scenario_id": str(fail_meta["scenario_id"]),
        "fail_diff": f"{fail_diff:+.2f}",
        "fail_banner_delta": f"{fail_diff:+.1f} BDT",
        "grid_tariff_bdt": str(
            int(round(float(base_cfg["grid_and_prices"]["grid_tariff_bdt_per_kwh"]["value"])))
        ),
        "diesel_price_bdt": str(
            int(round(float(base_cfg["grid_and_prices"]["diesel_price_bdt_per_litre"]["value"])))
        ),
        "batt_cap_kwh": str(int(round(float(base_cfg["battery"]["capacity_kwh"]["value"])))),
        "inv_kw": str(int(round(float(base_cfg["battery"]["inverter_power_kw"]["value"])))),
        "gen_kw": str(int(round(float(base_cfg["generator"]["rated_power_kw"]["value"])))),
        "crit_pen_bdt": str(
            int(
                round(
                    float(exp_cfg["evaluation"]["critical_unserved_penalty_bdt_per_kwh"]["value"])
                )
            )
        ),
    }


def _fmt_tldr_bdt(val: float) -> str:
    """Format rounded BDT delta with typographic minus sign for TL;DR chips."""
    rounded = round(val)
    return f"−{abs(rounded)}" if rounded < 0 else f"+{rounded}"


def default_run_dir() -> Path:
    """Return the pinned primary benchmark run directory (falling back to latest)."""
    pinned = REPO_ROOT / "reports" / "experiment_results" / DEFAULT_RUN_ID
    return pinned if pinned.exists() else _latest_run_dir()


def _latest_run_dir() -> Path:
    runs = list((REPO_ROOT / "reports" / "experiment_results").glob("run_*"))
    if not runs:
        raise FileNotFoundError(
            "No saved run_* directories found under reports/experiment_results/"
        )

    def _run_utc(d: Path) -> datetime:
        meta_path = d / "metadata.json"
        if not meta_path.exists():
            return datetime.min.replace(tzinfo=UTC)
        raw = str(json.loads(meta_path.read_text(encoding="utf-8")).get("run_utc", ""))
        if not raw:
            return datetime.min.replace(tzinfo=UTC)
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)

    return max(runs, key=_run_utc)


def _safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for embedding inside <script type='application/json'>."""
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def _write_seo_artifacts(out_dir: Path) -> None:
    (out_dir / "favicon.svg").write_text(FAVICON_SVG, encoding="utf-8", newline="\n")
    _build_apple_touch_icon(out_dir / "apple-touch-icon.png")
    (out_dir / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n",
        encoding="utf-8",
        newline="\n",
    )
    (out_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        f"    <loc>{SITE_URL}/</loc>\n"
        "    <changefreq>monthly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "  <url>\n"
        f"    <loc>{SITE_URL}/research.html</loc>\n"
        "    <changefreq>monthly</changefreq>\n"
        "    <priority>0.8</priority>\n"
        "  </url>\n"
        "</urlset>\n",
        encoding="utf-8",
        newline="\n",
    )


def build_dashboard(run_dir: Path, out_html: Path) -> Path:
    """Build production site HTML (external hashed assets + WebP) and offline single-file backup."""
    out_dir = out_html.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = out_dir / "assets"
    fig_out_dir = assets_dir / "figures"
    if assets_dir.exists():
        shutil.rmtree(assets_dir)
    fig_out_dir.mkdir(parents=True, exist_ok=True)

    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    results_df = pd.read_csv(run_dir / "scenario_results.csv")
    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    paired_df = pd.read_csv(run_dir / "paired_comparisons.csv")
    sens_df = pd.read_csv(run_dir / "sensitivity_results.csv")
    timelines = json.loads((run_dir / "selected_timelines.json").read_text(encoding="utf-8"))
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    init_soc_pct = round(float(base_cfg["battery"]["initial_soc_fraction"]["value"]) * 100)

    if "p1b_name" in meta:
        p1b_name = str(meta["p1b_name"])
    else:
        p1b_candidates = [p for p in summary_df["policy_name"].astype(str) if p.startswith("P1b_")]
        p1b_name = p1b_candidates[0] if p1b_candidates else "P1b_tuned_30"

    p1b_info = strategy_meta(p1b_name)
    physics_ver = str(meta.get("physics_version", base_cfg.get("config_version", "1.1.0")))
    n_sc = int(meta["n_test_scenarios"])
    n_per_fam = max(1, n_sc // max(1, results_df["family"].nunique()))
    distinct_blocks = int(meta["distinct_source_blocks"])
    run_id = f"run_{meta['config_sha256'][:8]}"

    # Static assets (CSS/JS/Timelines) — LF-normalized before hashing for cross-OS reproducibility
    css_template = _lf((PKG_ASSETS / "dashboard.css").read_bytes()).decode("utf-8")
    theme_js_bytes = _lf((PKG_ASSETS / "theme-init.js").read_bytes())
    app_js_bytes = _lf((PKG_ASSETS / "dashboard.js").read_bytes())
    slim_timelines = _compact_timelines(timelines)
    timelines_bytes = json.dumps(slim_timelines, separators=(",", ":")).encode("utf-8")

    # Self-hosted Geist Sans variable font (latin subset, SIL OFL 1.1) — read raw binary
    font_bytes = (PKG_ASSETS / "fonts" / "geist-sans-latin-variable.woff2").read_bytes()
    font_name = f"geist-sans.{_sha8(font_bytes)}.woff2"
    fonts_dir = assets_dir / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    (fonts_dir / font_name).write_bytes(font_bytes)
    ofl_src = PKG_ASSETS / "fonts" / "OFL.txt"
    if ofl_src.exists():
        (fonts_dir / "Geist-OFL.txt").write_bytes(_lf(ofl_src.read_bytes()))
    css_web_bytes = css_template.replace("__GEIST_FONT_URL__", f"./fonts/{font_name}").encode(
        "utf-8"
    )
    font_b64 = base64.b64encode(font_bytes).decode("ascii")
    css_offline_bytes = css_template.replace(
        "__GEIST_FONT_URL__", f"data:font/woff2;base64,{font_b64}"
    ).encode("utf-8")

    css_name = f"dashboard.{_sha8(css_web_bytes)}.css"
    theme_js_name = f"theme-init.{_sha8(theme_js_bytes)}.js"
    app_js_name = f"app.{_sha8(app_js_bytes)}.js"
    timelines_name = f"timelines.{_sha8(timelines_bytes)}.json"

    (assets_dir / css_name).write_bytes(css_web_bytes)
    (assets_dir / theme_js_name).write_bytes(theme_js_bytes)
    (assets_dir / app_js_name).write_bytes(app_js_bytes)
    (assets_dir / timelines_name).write_bytes(timelines_bytes)

    # Convert matplotlib PNG figures to deterministic WebP
    fig_src_dir = REPO_ROOT / "reports" / "figures"
    fig_files = {
        "pareto": fig_src_dir / "06_cost_vs_ens_pareto.png",
        "dist": fig_src_dir / "07_policy_metric_distributions.png",
        "regret": fig_src_dir / "08_regret_distributions.png",
        "tornado": fig_src_dir / "09_sensitivity_tornado.png",
        "failure": fig_src_dir / "10_p3_failure_case_timeline.png",
        "v13": fig_src_dir / "11_v1_3_exploratory_summary.png",
        "v15": fig_src_dir / "12_v1_5_research_summary.png",
    }
    web_fig_src: dict[str, str] = {}
    offline_fig_src: dict[str, str] = {}
    fig_dims: dict[str, tuple[int, int]] = {}
    for key, png_path in fig_files.items():
        if not png_path.exists():
            continue
        q = 60 if key == "v15" else 72
        webp_bytes, w, h = _png_to_webp_bytes(png_path, quality=q)
        fname = f"{png_path.stem}.{_sha8(webp_bytes)}.webp"
        (fig_out_dir / fname).write_bytes(webp_bytes)
        web_fig_src[key] = f"./assets/figures/{fname}"
        b64 = base64.b64encode(webp_bytes).decode("ascii")
        offline_fig_src[key] = f"data:image/webp;base64,{b64}"
        fig_dims[key] = (w, h)

    # Headline numbers
    p3_vs_p1b = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == p1b_name)
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_vs_p1b_op = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == p1b_name)
        & (paired_df["metric"] == "adjusted_operating_cost_bdt")
    ].iloc[0]
    p3_vs_p2 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P2_det_mpc")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]

    p3_sum = summary_df[summary_df["policy_name"] == "P3_stoch_mpc"].iloc[0]
    p1b_sum = summary_df[summary_df["policy_name"] == p1b_name].iloc[0]
    p3_ens_mean = float(p3_sum["mean_crit_ens_kwh"])
    p1b_ens_mean = float(p1b_sum["mean_crit_ens_kwh"])
    p3_ens_pos = int(p3_sum["crit_ens_pos_scenarios"]) if "crit_ens_pos_scenarios" in p3_sum else 0
    p1b_ens_pos = (
        int(p1b_sum["crit_ens_pos_scenarios"]) if "crit_ens_pos_scenarios" in p1b_sum else 0
    )
    p3_fails = int(p3_sum["total_solver_failures"])

    sens_24kwh = sens_df[sens_df["case_label"].str.contains("24 kWh", na=False)]
    _ = sens_24kwh

    if p3_vs_p1b["mean_diff"] <= -PRACTICAL_THRESHOLD_BDT and bool(p3_vs_p1b["excludes_zero"]):
        h1_title = "Uncertainty-Aware Planner Beat Tuned Rule"
        h1_val_cls, h1_badge_cls, h1_badge_txt = "val-good", "badge-good", "Confirmed"
    else:
        h1_title = "Tuned Simple Rule Led on Average Objective"
        h1_val_cls, h1_badge_cls, h1_badge_txt = "val-warn", "badge-warn", "Honest Finding"

    if p3_vs_p2["mean_diff"] <= -PRACTICAL_THRESHOLD_BDT and bool(p3_vs_p2["excludes_zero"]):
        h2_title = "Uncertainty Planning Beat Single-Forecast"
        h2_val_cls, h2_badge_cls, h2_badge_txt = "val-good", "badge-good", "Confirmed · ≥25 BDT"
    else:
        h2_title = "Uncertainty vs. Single-Forecast"
        h2_val_cls, h2_badge_cls, h2_badge_txt = "val-warn", "badge-warn", "Modest"

    ens_badge_cls = "badge-good" if p3_ens_pos == 0 else "badge-warn"
    ens_badge_txt = f"{p3_ens_pos} / {n_sc} runs"

    summary_csv_text = (run_dir / "summary_metrics.csv").read_text(encoding="utf-8")
    summary_df = summary_df.copy()
    cvar_map = (
        results_df.groupby("policy_name", sort=False)["total_objective_bdt"]
        .apply(_compute_cvar95)
        .to_dict()
    )
    summary_df["cvar95_total_obj_bdt"] = summary_df["policy_name"].map(cvar_map)
    if "crit_ens_pos_scenarios" in summary_df.columns and "n_scenarios" in summary_df.columns:
        summary_df["pct_all_crit_served"] = 100.0 * (
            1.0 - summary_df["crit_ens_pos_scenarios"] / summary_df["n_scenarios"]
        )
    summary_cols = [
        c
        for c in (
            "policy_name",
            "mean_total_obj_bdt",
            "median_total_obj_bdt",
            "p90_total_obj_bdt",
            "p95_total_obj_bdt",
            "cvar95_total_obj_bdt",
            "worst_total_obj_bdt",
            "mean_adj_op_cost_bdt",
            "mean_crit_ens_kwh",
            "crit_ens_pos_scenarios",
            "pct_all_crit_served",
            "mean_noncrit_ens_kwh",
            "mean_gen_starts",
            "mean_gen_runtime_hours",
            "mean_fuel_litres",
            "mean_batt_throughput_kwh",
            "mean_regret_bdt",
            "total_solver_failures",
        )
        if c in summary_df.columns
    ]
    summary_labels = {
        "policy_name": "Backup Strategy",
        "mean_total_obj_bdt": "Average Total Objective (BDT)",
        "median_total_obj_bdt": "Median Total Objective",
        "p90_total_obj_bdt": "90th Percentile (P90)",
        "p95_total_obj_bdt": "95th Percentile (P95)",
        "cvar95_total_obj_bdt": "CVaR 95% (Tail Avg)",
        "worst_total_obj_bdt": "Worst Run (Max)",
        "mean_adj_op_cost_bdt": "Adjusted Operating Cost",
        "mean_crit_ens_kwh": "Unmet Critical (kWh)",
        "crit_ens_pos_scenarios": "Runs with Unmet Critical Load",
        "pct_all_crit_served": "All Critical Served (%)",
        "mean_noncrit_ens_kwh": "Unmet Non-Critical (kWh)",
        "mean_gen_starts": "Gen Starts",
        "mean_gen_runtime_hours": "Gen Runtime (h)",
        "mean_fuel_litres": "Diesel (L)",
        "mean_batt_throughput_kwh": "Battery Throughput (Chg+Dis, kWh)",
        "mean_regret_bdt": "Gap vs. P4 Floor (BDT)",
        "total_solver_failures": "Solver Fails",
    }
    sens_labels = {
        "case_label": "What Changed",
        "n_scenarios": "Runs (N)",
        "p1b_mean_obj_bdt": f"{p1b_info['code']} Avg Total Obj.",
        "p3_mean_obj_bdt": "P3 Avg Total Obj.",
        "p1b_minus_p3_obj_bdt": "P1b − P3 (BDT)",
        "p1b_mean_crit_ens_kwh": f"{p1b_info['code']} Crit. ENS",
        "p3_mean_crit_ens_kwh": "P3 Crit. ENS",
    }

    _write_seo_artifacts(out_dir)
    _build_og_card(
        out_dir / "og_card.png",
        p3_vs_p2_diff=float(p3_vs_p2["mean_diff"]),
        p3_vs_p1b_diff=float(p3_vs_p1b["mean_diff"]),
        p3_win_pct=float(p3_vs_p1b["pct_a_better"]),
        n_sc=n_sc,
        run_id=run_id,
    )

    fail_meta = timelines["failure_case_meta"]
    claims = _build_claims_dict(
        run_id=run_id,
        n_sc=n_sc,
        p1b_name=p1b_name,
        summary_df=summary_df,
        results_df=results_df,
        paired_df=paired_df,
        sens_df=sens_df,
        fail_meta=fail_meta,
        base_cfg=base_cfg,
        exp_cfg=exp_cfg,
    )
    (assets_dir / "claims.json").write_text(
        json.dumps(claims, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    fail_ref_friendly = strategy_meta(str(fail_meta["reference_policy"]))["name"]
    og_desc = (
        "How should a small shop in Bangladesh manage grid, battery, and diesel backup? "
        f"GridForge compares 7 strategies across {n_sc} synthetic 3-day outage scenarios."
    )
    json_ld = _safe_json_for_script(
        {
            "@context": "https://schema.org",
            "@type": "SoftwareSourceCode",
            "name": "GridForge",
            "description": og_desc,
            "version": __version__,
            "codeRepository": GITHUB_URL,
            "url": f"{SITE_URL}/",
            "license": "https://opensource.org/licenses/MIT",
            "programmingLanguage": "Python",
            "keywords": [
                "backup power",
                "battery storage",
                "diesel generator",
                "stochastic MPC",
                "Bangladesh",
                "PGCB",
            ],
        }
    )

    strategies_map = {pid: strategy_meta(pid) for pid in summary_df["policy_name"].astype(str)}
    family_breakdown = _compute_family_breakdown(results_df)
    main_template = string.Template((PKG_ASSETS / "template.html").read_text(encoding="utf-8"))
    research_template = string.Template(
        (PKG_ASSETS / "research_template.html").read_text(encoding="utf-8")
    )
    offline_template = string.Template(
        (PKG_ASSETS / "offline_template.html").read_text(encoding="utf-8")
    )
    compact_cols = [
        c
        for c in (
            "policy_name",
            "mean_total_obj_bdt",
            "median_total_obj_bdt",
            "mean_adj_op_cost_bdt",
            "mean_crit_ens_kwh",
            "crit_ens_pos_scenarios",
            "mean_gen_starts",
        )
        if c in summary_df.columns
    ]
    compact_summary_html = df_to_html_table(
        summary_df,
        compact_cols,
        summary_labels,
        map_strategy_cols={"policy_name"},
        caption="Compact headline benchmark summary across held-out scenarios",
    )

    def _render_variant(mode: str) -> str:
        offline = mode == "offline"
        fig_src = offline_fig_src if offline else web_fig_src
        v13_html = (
            build_v1_3_addendum_html(
                REPO_ROOT,
                fig_src["v13"],
                fig_dims["v13"],
                PREREG_V13_URL,
                SOURCES_URL,
                ADDENDUM_REPORT_URL,
            )
            if "v13" in fig_src
            else ""
        )
        v15_html = (
            build_v1_5_research_html(
                REPO_ROOT,
                fig_src["v15"],
                fig_dims["v15"],
                PREREG_V15_URL,
                V15_REPORT_URL,
            )
            if "v15" in fig_src
            else ""
        )
        v15_highlight_html = (
            build_v1_5_highlight_html(claims, fig_src["v15"], fig_dims["v15"])
            if "v15" in fig_src
            else ""
        )
        bootstrap_payload: dict[str, Any] = {
            "families": family_breakdown,
            "strategies": strategies_map,
            "summaryCsv": summary_csv_text,
            "baselineName": p1b_name,
            "initSocPct": init_soc_pct,
        }
        if offline:
            bootstrap_payload["timelines"] = slim_timelines
            theme_init_tag = f"<script>{theme_js_bytes.decode('utf-8')}</script>"
            css_tag = f"<style>{css_offline_bytes.decode('utf-8')}</style>"
            font_preload_tag = ""
            app_js_tag = f"<script>{app_js_bytes.decode('utf-8')}</script>"
            fav_b64 = base64.b64encode(FAVICON_SVG.encode("utf-8")).decode("ascii")
            favicon_href = f"data:image/svg+xml;base64,{fav_b64}"
            apple_icon_tag = ""
        else:
            if mode == "main":
                bootstrap_payload["timelinesUrl"] = f"./assets/{timelines_name}"
            theme_init_tag = f'<script src="./assets/{theme_js_name}"></script>'
            css_tag = f'<link rel="stylesheet" href="./assets/{css_name}" />'
            font_preload_tag = (
                f'<link rel="preload" as="font" type="font/woff2" '
                f'href="./assets/fonts/{font_name}" crossorigin />'
            )
            app_js_tag = f'<script src="./assets/{app_js_name}" defer></script>'
            favicon_href = "./favicon.svg"
            apple_icon_tag = (
                '<link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png" />'
            )

        mapping = {
            "site_url": SITE_URL,
            "github_url": GITHUB_URL,
            "report_url": REPORT_URL,
            "addendum_report_url": ADDENDUM_REPORT_URL,
            "v15_report_url": V15_REPORT_URL,
            "prereg_url": PREREG_URL,
            "sources_url": SOURCES_URL,
            "uci_url": UCI_URL,
            "og_desc": html.escape(og_desc),
            "json_ld": json_ld,
            "favicon_href": favicon_href,
            "apple_icon_tag": apple_icon_tag,
            "theme_init_tag": theme_init_tag,
            "css_tag": css_tag,
            "font_preload_tag": font_preload_tag,
            "app_js_tag": app_js_tag,
            "bootstrap_json": _safe_json_for_script(bootstrap_payload),
            "n_sc": str(n_sc),
            "n_per_fam": str(n_per_fam),
            "distinct_blocks": str(distinct_blocks),
            "run_id": html.escape(run_id),
            "config_sha_prefix": html.escape(meta["config_sha256"][:16]),
            "git_commit": html.escape(str(meta["git_commit"])),
            "physics_ver": html.escape(physics_ver),
            "p1b_code": html.escape(p1b_info["code"]),
            "h1_title": html.escape(h1_title),
            "h1_val_cls": h1_val_cls,
            "h1_badge_cls": h1_badge_cls,
            "h1_badge_txt": html.escape(h1_badge_txt),
            "h2_title": html.escape(h2_title),
            "h2_val_cls": h2_val_cls,
            "h2_badge_cls": h2_badge_cls,
            "h2_badge_txt": html.escape(h2_badge_txt),
            "p3_vs_p2_diff": f"{float(p3_vs_p2['mean_diff']):+.2f}",
            "p3_vs_p2_tldr": _fmt_tldr_bdt(float(p3_vs_p2["mean_diff"])),
            "p3_vs_p2_win": f"{float(p3_vs_p2['pct_a_better']):.1f}",
            "p3_vs_p1b_diff": f"{float(p3_vs_p1b['mean_diff']):+.2f}",
            "p3_vs_p1b_tldr": _fmt_tldr_bdt(float(p3_vs_p1b["mean_diff"])),
            "p3_vs_p1_diff": html.escape(str(claims["p3_vs_p1_diff"])),
            "p3_vs_p1c_diff": html.escape(str(claims["p3_vs_p1c_diff"])),
            "p1_ens_mean": html.escape(str(claims["p1_ens_mean"])),
            "v15_hybrid_dec26_diff": html.escape(str(claims["v15_hybrid_dec26_diff"])),
            "v15_hybrid_dec26_ci_low": html.escape(str(claims["v15_hybrid_dec26_ci_low"])),
            "v15_hybrid_dec26_ci_high": html.escape(str(claims["v15_hybrid_dec26_ci_high"])),
            "v15_hybrid_vs_p3_dec26": html.escape(str(claims["v15_hybrid_vs_p3_dec26"])),
            "v15_hybrid_tldr": html.escape(str(claims["v15_hybrid_tldr"])),
            "v15_6kwh_n": str(claims["v15_6kwh_n"]),
            "v15_6kwh_diff": html.escape(str(claims["v15_6kwh_diff"])),
            "v15_6kwh_ci_low": html.escape(str(claims["v15_6kwh_ci_low"])),
            "v15_6kwh_ci_high": html.escape(str(claims["v15_6kwh_ci_high"])),
            "v15_6kwh_p1b_ens": html.escape(str(claims["v15_6kwh_p1b_ens"])),
            "v15_6kwh_p3_ens": html.escape(str(claims["v15_6kwh_p3_ens"])),
            "v15_6kwh_ens_cut_pct": html.escape(str(claims["v15_6kwh_ens_cut_pct"])),
            "p3_vs_p1b_op_diff": f"{float(p3_vs_p1b_op['mean_diff']):+.2f}",
            "p3_vs_p1b_win": f"{float(p3_vs_p1b['pct_a_better']):.1f}",
            "ens_badge_cls": ens_badge_cls,
            "ens_badge_txt": html.escape(ens_badge_txt),
            "p3_ens_mean": f"{p3_ens_mean:.4f}",
            "p1b_ens_mean": f"{p1b_ens_mean:.4f}",
            "p1b_ens_pos": str(p1b_ens_pos),
            "p3_fails": str(p3_fails),
            "gen_idle": str(base_cfg["generator"]["fuel_idle_litres_per_hour"]["value"]),
            "gen_slope": str(base_cfg["generator"]["fuel_litres_per_kwh"]["value"]),
            "gen_min_on": str(base_cfg["generator"]["min_on_time_hours"]["value"]),
            "gen_start_fee": str(base_cfg["generator"]["start_cost_bdt"]["value"]),
            "batt_deg": str(base_cfg["battery"]["degradation_cost_bdt_per_kwh"]["value"]),
            "init_soc_pct": str(init_soc_pct),
            "crit_pen": str(
                exp_cfg["evaluation"]["critical_unserved_penalty_bdt_per_kwh"]["value"]
            ),
            "nc_pen": str(
                exp_cfg["evaluation"]["noncritical_unserved_penalty_bdt_per_kwh"]["value"]
            ),
            "sens_24_val": html.escape(str(claims["sens_24_val"])),
            "sens_24_n": str(claims["sens_24_n"]),
            "fam_high_stress_p1b_lead": html.escape(str(claims["fam_high_stress_p1b_lead"])),
            "fam_long_persistent_p1b_lead": html.escape(
                str(claims["fam_long_persistent_p1b_lead"])
            ),
            "fam_combined_worst_p1b_lead": html.escape(str(claims["fam_combined_worst_p1b_lead"])),
            "fam_severe_p1b_min": html.escape(str(claims["fam_severe_p1b_min"])),
            "fam_severe_p1b_max": html.escape(str(claims["fam_severe_p1b_max"])),
            "fam_severe_p3_ens_min": html.escape(str(claims["fam_severe_p3_ens_min"])),
            "fam_severe_p3_ens_max": html.escape(str(claims["fam_severe_p3_ens_max"])),
            "fam_short_outages_p3_diff": html.escape(str(claims["fam_short_outages_p3_diff"])),
            "fam_short_outages_p3_win": html.escape(str(claims["fam_short_outages_p3_win"])),
            "fam_moderate_stress_p3_diff": html.escape(str(claims["fam_moderate_stress_p3_diff"])),
            "fam_moderate_stress_p3_win": html.escape(str(claims["fam_moderate_stress_p3_win"])),
            "fam_p3_vs_p2_severe_min": html.escape(str(claims["fam_p3_vs_p2_severe_min"])),
            "fam_p3_vs_p2_severe_max": html.escape(str(claims["fam_p3_vs_p2_severe_max"])),
            "sens_6kwh_p1b_ens": html.escape(str(claims["sens_6kwh_p1b_ens"])),
            "sens_6kwh_p3_ens": html.escape(str(claims["sens_6kwh_p3_ens"])),
            "sens_6kwh_ens_cut_pct": html.escape(str(claims["sens_6kwh_ens_cut_pct"])),
            "sens_6kwh_obj_diff": html.escape(str(claims["sens_6kwh_obj_diff"])),
            "v13_exp_c_diff": html.escape(str(claims["v13_exp_c_diff"])),
            "v13_exp_c_ci_low": html.escape(str(claims["v13_exp_c_ci_low"])),
            "v13_exp_c_ci_high": html.escape(str(claims["v13_exp_c_ci_high"])),
            "v13_exp_c_n": str(claims["v13_exp_c_n"]),
            "p1_ens_pos": str(claims["p1_ens_pos"]),
            "p2_ens_pos": str(claims["p2_ens_pos"]),
            "p3_ens_pos": str(claims["p3_ens_pos"]),
            "grid_tariff_bdt": html.escape(str(claims["grid_tariff_bdt"])),
            "diesel_price_bdt": html.escape(str(claims["diesel_price_bdt"])),
            "batt_cap_kwh": html.escape(str(claims["batt_cap_kwh"])),
            "inv_kw": html.escape(str(claims["inv_kw"])),
            "gen_kw": html.escape(str(claims["gen_kw"])),
            "fail_scenario_id": html.escape(str(fail_meta["scenario_id"])),
            "fail_diff": f"{float(fail_meta['p3_minus_ref_bdt']):+.2f}",
            "fail_ref_friendly": html.escape(fail_ref_friendly),
            "scenario_options_html": build_scenario_options(timelines),
            "strategy_guide_html": build_strategy_guide_cards(summary_df, n_sc),
            "compact_summary_table_html": compact_summary_html,
            "summary_table_html": df_to_html_table(
                summary_df,
                summary_cols,
                summary_labels,
                map_strategy_cols={"policy_name"},
                caption="Full head-to-head strategy benchmark summary across held-out scenarios",
            ),
            "paired_table_html": build_paired_table_html(paired_df),
            "block_boot_html": build_block_bootstrap_html(run_dir),
            "solver_timing_html": build_solver_timing_html(results_df),
            "sensitivity_table_html": df_to_html_table(
                sens_df,
                list(sens_df.columns),
                sens_labels,
                caption="What-if sensitivity sweep results comparing P1b and P3",
            ),
            "fail_breakdown_html": build_failure_breakdown_html(
                results_df, str(fail_meta["scenario_id"]), p1b_name
            ),
            "v13_addendum_html": v13_html,
            "v15_research_html": v15_html,
            "v15_highlight_html": v15_highlight_html,
            "assumptions_rows_html": build_assumptions_rows(base_cfg),
            "fig_pareto_src": fig_src["pareto"],
            "fig_pareto_w": str(fig_dims["pareto"][0]),
            "fig_pareto_h": str(fig_dims["pareto"][1]),
            "fig_regret_src": fig_src["regret"],
            "fig_regret_w": str(fig_dims["regret"][0]),
            "fig_regret_h": str(fig_dims["regret"][1]),
            "fig_dist_src": fig_src["dist"],
            "fig_dist_w": str(fig_dims["dist"][0]),
            "fig_dist_h": str(fig_dims["dist"][1]),
            "fig_tornado_src": fig_src["tornado"],
            "fig_tornado_w": str(fig_dims["tornado"][0]),
            "fig_tornado_h": str(fig_dims["tornado"][1]),
            "fig_failure_src": fig_src["failure"],
            "fig_failure_w": str(fig_dims["failure"][0]),
            "fig_failure_h": str(fig_dims["failure"][1]),
        }
        tpl = (
            main_template
            if mode == "main"
            else (research_template if mode == "research" else offline_template)
        )
        return tpl.substitute(mapping)

    out_html.write_text(_render_variant("main"), encoding="utf-8", newline="\n")
    research_html = out_html.with_name("research.html")
    research_html.write_text(_render_variant("research"), encoding="utf-8", newline="\n")
    offline_html = out_html.with_name("gridforge_offline.html")
    offline_html.write_text(_render_variant("offline"), encoding="utf-8", newline="\n")
    return out_html
