"""Phase 8 Offline Interactive HTML Demo Dashboard Builder (v1.2 — Clear Light-Mode Edition).

Reads ONLY saved experiment artifacts from `reports/experiment_results/run_<hash>/`,
saved figures from `reports/figures/`, and `configs/base_case.yaml`.
Never computes new simulation science on its own. Outputs a single self-contained
offline HTML file (`reports/index.html`) designed for immediate first-impression
clarity in crisp Light Mode (with optional Dark Mode toggle):
  - Compact Hero with 3-step "How It Works", prominent "Explore an Outage" CTA,
    visible synthetic-outage notice, and GitHub / Final Report links
  - Top 3 Main Findings near the top (no overclaimed "Flip Point" card)
  - Plain-English terminology everywhere: Average Total Objective (BDT),
    Runs with Unmet Critical Load, 95th Percentile (P95), Battery Throughput (charge + discharge)
  - Interactive Dispatch Explorer with Side-by-Side Comparison (`P1b vs P3`),
    Reset button, Pre-Outage Battery SOC chips, Generator Starts & Runtime,
    keyboard navigation, and plain-English Glossary (SOC, ENS, MPC, P95, Throughput)
  - Cost vs. Objective formula box, Practical (>= 25 BDT) vs. Statistical checks,
    Block-Aware Bootstrap table, and Solver Runtime & Reliability table
  - Failure-Case Cost-Component Breakdown table (P1b vs P3 vs Delta vs P4 lower bound)
  - Qualified 24 kWh Sensitivity caveat (N=18, below 25 BDT practical threshold)
  - High-contrast Dark Mode & narrow-mobile responsive tables/layouts

Run offline from repository root:
    python src/build_dashboard.py
"""

from __future__ import annotations

import base64
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from gridforge.config import load_yaml_config

REPO_ROOT = Path(__file__).resolve().parents[1]
GITHUB_URL = "https://github.com/Ashikur14r/GridForge"
REPORT_URL = "https://github.com/Ashikur14r/GridForge/blob/main/reports/FINAL_REPORT.md"
PREREG_URL = "https://github.com/Ashikur14r/GridForge/blob/main/docs/PREREGISTRATION.md"
PREREG_V13_URL = "https://github.com/Ashikur14r/GridForge/blob/main/docs/PREREGISTRATION_V1_3_ADDENDUM.md"
SOURCES_URL = "https://github.com/Ashikur14r/GridForge/blob/main/docs/PRICE_AND_EQUIPMENT_SOURCES.md"
SITE_URL = "https://gridforge-flax.vercel.app"
UCI_URL = "https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)"
PRACTICAL_THRESHOLD_BDT = 25.0
SOLVER_TIME_LIMIT_MS = 2000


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
                "adjusted_operating_cost_bdt": round(float(pd_item["adjusted_operating_cost_bdt"]), 2),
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

    fig = plt.figure(figsize=(12, 6.3), dpi=100, facecolor="#f8fafc")
    ax = fig.add_axes([0, 0, 1, 1], facecolor="#f8fafc")
    ax.set_xlim(0, 1200)
    ax.set_ylim(0, 630)
    ax.axis("off")

    # Outer frame & top accent bar
    ax.add_patch(patches.FancyBboxPatch((36, 36), 1128, 558, boxstyle="round,pad=0,rounding_size=24",
                                        facecolor="#ffffff", edgecolor="#e2e8f0", linewidth=2))
    ax.add_patch(patches.Rectangle((36, 574), 1128, 20, facecolor="#0284c7", edgecolor="none"))

    # Eyebrow badge
    ax.add_patch(patches.FancyBboxPatch((82, 488), 470, 40, boxstyle="round,pad=0,rounding_size=20",
                                        facecolor="#e0f2fe", edgecolor="none"))
    ax.text(106, 508, "OPEN-SOURCE BACKUP-POWER BENCHMARK · BANGLADESH",
            fontsize=11.5, fontweight="bold", color="#0284c7", va="center")

    # Title & subtitle
    ax.text(82, 422, "GridForge", fontsize=44, fontweight="bold", color="#0f172a", va="center")
    ax.text(82, 366, f"7 dispatch strategies · {n_sc} unseen 3-day synthetic outage scenarios · Audited PGCB grid data",
            fontsize=16, color="#475569", va="center")

    # 3 metric cards
    cards = [
        (82, f"{p3_vs_p2_diff:+.2f} BDT", "vs Single-Forecast (P2)", "Confirmed · Full CI ≥ 25 BDT", "#d1fae5", "#047857"),
        (434, f"{p3_vs_p1b_diff:+.2f} BDT", "vs Tuned Rule (P1b)", f"Honest Null on Mean ({p3_win_pct:.1f}% wins)", "#fef3c7", "#b45309"),
        (786, f"{n_sc} / 0 fails", "Scenarios / Solver Fails", f"Frozen Run {run_id} · MIT", "#e0f2fe", "#0284c7"),
    ]
    for cx, big, lbl, sub, bg, fg in cards:
        ax.add_patch(patches.FancyBboxPatch((cx, 152), 332, 166, boxstyle="round,pad=0,rounding_size=16",
                                            facecolor=bg, edgecolor=fg, linewidth=1.6, alpha=0.92))
        ax.text(cx + 26, 266, big, fontsize=27, fontweight="bold", color=fg, va="center")
        ax.text(cx + 26, 222, lbl, fontsize=14.5, fontweight="bold", color="#0f172a", va="center")
        ax.text(cx + 26, 186, sub, fontsize=12, color="#334155", va="center")

    # Footer
    ax.text(82, 88, "gridforge-flax.vercel.app   ·   github.com/Ashikur14r/GridForge",
            fontsize=14, fontweight="bold", color="#0284c7", va="center")
    ax.text(1118, 88, "Synthetic site outages · Observed PGCB context",
            fontsize=12, color="#64748b", va="center", ha="right")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=100, facecolor="#f8fafc")
    plt.close(fig)
    return out_path

FOUR_DEC_COLS = {
    "mean_crit_ens_kwh",
    "p95_crit_ens_kwh",
    "worst_crit_ens_kwh",
    "p1b_mean_crit_ens_kwh",
    "p3_mean_crit_ens_kwh",
}

METRIC_LABELS = {
    "total_objective_bdt": "Total Objective (BDT, incl. penalties)",
    "adjusted_operating_cost_bdt": "Adjusted Operating Cost (BDT)",
    "critical_ens_kwh": "Unmet Critical Energy (kWh)",
}

CATEGORY_LABELS = {
    "engineering_assumption": "Engineering Assumption",
    "scenario_parameter": "Scenario Parameter",
    "derived_feature": "Derived from Data",
    "observed_source_data": "Observed Source Data",
}

FAMILY_FRIENDLY: dict[str, tuple[str, str]] = {
    "normal_grid": ("Calm Grid Days", "Typical days with rare, brief outages."),
    "moderate_stress": ("Moderate Grid Stress", "Some daytime load-shedding across the region."),
    "high_stress": ("High Grid Stress", "Heavy national load-shedding and frequent cuts."),
    "short_outages": ("Frequent Short Cuts", "Quick 1–2 hour outages that recover fast."),
    "long_persistent_outages": ("Long Persistent Outages", "Extended multi-hour outages (~5–6 h avg)."),
    "repeated_outages_short_recovery": ("Stop-and-Go Outages", "Repeated cuts with very short grid recovery."),
    "high_demand": ("High Shop Demand", "25% heavier customer/cooling load all day."),
    "forecast_error_demand_spikes": ("Surprise Demand Spikes", "Sudden 35–65% spikes during shop hours."),
    "combined_high_stress_high_demand": ("Worst-Case Combo", "Heavy grid stress + 25% higher shop demand."),
}


def _strategy_meta(policy_id: str) -> dict[str, str]:
    """Map internal policy IDs to clear, plain-English names, short badges, and descriptions."""
    if policy_id == "P1_fixed_25":
        return {
            "name": "Basic Fixed Rule (25%)",
            "code": "P1",
            "desc": "Untuned baseline: starts the diesel generator only when the battery drops to 25%.",
            "color": "#64748b",
            "tag": "Baseline",
        }
    if policy_id.startswith("P1b_"):
        m = re.search(r"(\d+)$", policy_id)
        pct = m.group(1) if m else "30"
        return {
            "name": f"Tuned Threshold Rule ({pct}%)",
            "code": "P1b",
            "desc": f"Best simple rule: starts diesel at {pct}% battery and recharges to 90% whenever the grid is back.",
            "color": "#d97706",
            "tag": "Best Simple Rule",
        }
    if policy_id == "P1c_time_aware":
        return {
            "name": "Evening-Reserve Rule",
            "code": "P1c",
            "desc": "Keeps extra battery reserve (starts diesel at 50%) during 1 PM–10 PM peak business hours.",
            "color": "#ea580c",
            "tag": "Time-Aware Rule",
        }
    if policy_id == "P2_det_mpc":
        return {
            "name": "Single-Forecast Planner",
            "code": "P2",
            "desc": "Plans 12 hours ahead using one best-guess forecast of shop demand and grid uptime.",
            "color": "#0284c7",
            "tag": "Deterministic MPC",
        }
    if policy_id == "P3_stoch_mpc":
        return {
            "name": "Uncertainty-Aware Planner",
            "code": "P3",
            "desc": "Plans 12 hours ahead across 6 possible outage futures to hedge against sudden outages.",
            "color": "#059669",
            "tag": "Main Smart Strategy",
        }
    if policy_id == "P3_misspec_low":
        return {
            "name": "Stress-Tested Planner (Wrong Beliefs)",
            "code": "P3-Mis",
            "desc": "Tests how the Uncertainty-Aware Planner holds up when its outage-risk model underestimates cuts.",
            "color": "#0d9488",
            "tag": "Robustness Test",
        }
    if policy_id == "P4_oracle":
        return {
            "name": "Hindsight Theoretical Best",
            "code": "P4 · Lower Bound",
            "desc": "Knows the exact future in advance — impossible in real life, shown only as the theoretical floor.",
            "color": "#4f46e5",
            "tag": "Lower Bound Only",
        }
    return {
        "name": policy_id,
        "code": policy_id,
        "desc": "Simulated backup-power dispatch strategy.",
        "color": "#334155",
        "tag": "Strategy",
    }


def _img_data_uri(path: Path) -> str:
    """Encode a PNG image as a self-contained base64 data URI for offline viewing."""
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _build_assumptions_rows(base_cfg: dict[str, Any]) -> str:
    rows = []
    for section, content in base_cfg.items():
        if not isinstance(content, dict):
            continue
        for pname, meta in content.items():
            if not isinstance(meta, dict) or "value" not in meta:
                continue
            cat = str(meta.get("category", ""))
            cat_label = CATEGORY_LABELS.get(cat, cat.replace("_", " ").title())
            friendly_param = f"{section.replace('_', ' ').title()} — {pname.replace('_', ' ').title()}"
            rows.append(
                f"<tr data-cat='{html.escape(cat)}'>"
                f"<td><strong>{html.escape(friendly_param)}</strong>"
                f"<div class='sub-code'>{html.escape(section)}.{html.escape(pname)}</div></td>"
                f"<td class='num'><strong>{html.escape(str(meta['value']))}</strong> "
                f"<span class='unit'>{html.escape(str(meta.get('unit', '')))}</span></td>"
                f"<td><span class='badge badge-{html.escape(cat)}'>{html.escape(cat_label)}</span></td>"
                f"<td class='wrap'>{html.escape(str(meta.get('source_or_rationale', '')))}</td>"
                "</tr>"
            )
    return "\n".join(rows)


def _format_strategy_cell(policy_id: str) -> tuple[str, str]:
    info = _strategy_meta(policy_id)
    row_cls = ""
    if policy_id == "P4_oracle":
        row_cls = " class='row-oracle'"
        badge_cls = "badge-bound"
    elif policy_id == "P3_stoch_mpc":
        row_cls = " class='row-highlight'"
        badge_cls = "badge-accent"
    else:
        badge_cls = "badge-neutral"
    cell = (
        f"<td><strong>{html.escape(info['name'])}</strong> "
        f"<span class='badge {badge_cls}'>{html.escape(info['code'])}</span></td>"
    )
    return cell, row_cls


def _df_to_html_table(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    col_labels: dict[str, str] | None = None,
    map_strategy_cols: set[str] | None = None,
    map_metric_col: str | None = None,
) -> str:
    cols = columns or list(df.columns)
    labels = col_labels or {}
    strat_cols = map_strategy_cols or set()
    thead = "".join(f"<th>{html.escape(labels.get(c, c))}</th>" for c in cols)
    body_rows = []
    for row in df[cols].itertuples(index=False, name=None):
        cells = []
        row_cls = ""
        for idx, val in enumerate(row):
            col_name = cols[idx]
            if col_name in strat_cols:
                cell_html, rc = _format_strategy_cell(str(val))
                cells.append(cell_html)
                if rc:
                    row_cls = rc
                continue
            if map_metric_col and col_name == map_metric_col:
                friendly = METRIC_LABELS.get(str(val), str(val))
                cells.append(f"<td>{html.escape(friendly)}</td>")
                continue
            if isinstance(val, float):
                if col_name in FOUR_DEC_COLS:
                    txt = f"{val:.4f}"
                elif col_name in {"pct_a_better", "pct_all_crit_served"}:
                    txt = f"{val:.1f}%"
                else:
                    txt = f"{val:,.2f}" if abs(val) >= 1.0 or val == 0.0 else f"{val:.4f}"
                cls = "num"
            elif isinstance(val, bool):
                txt = "Yes" if val else "No"
                cls = "num"
            else:
                txt = str(val)
                cls = "num" if isinstance(val, int) else ""
            if col_name == "p1b_minus_p3_obj_bdt" and isinstance(val, float):
                tone = "val-good" if val > 0 else "val-bad"
                cells.append(f"<td class='num {tone}'><strong>{val:+.2f}</strong></td>")
                continue
            if col_name == "mean_diff" and isinstance(val, float):
                tone = "val-good" if val < 0 else "val-warn"
                cells.append(f"<td class='num {tone}'><strong>{val:+.2f}</strong></td>")
                continue
            cells.append(f"<td class='{cls}'>{html.escape(txt)}</td>")
        body_rows.append(f"<tr{row_cls}>" + "".join(cells) + "</tr>")
    return (
        "<div class='scroll-hint'>← Swipe table horizontally to view all columns →</div>"
        "<div class='table-wrap'>"
        f"<table><thead><tr>{thead}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"
        "</div>"
    )


def _build_paired_table_html(paired_df: pd.DataFrame) -> str:
    """Paired comparisons with point-estimate and interval threshold labels."""
    df = paired_df.copy()
    pract_vals: list[str] = []
    for _, row in df.iterrows():
        metric = str(row["metric"])
        if metric.endswith("_bdt"):
            mean = float(row["mean_diff"])
            lo = min(abs(float(row["ci_low_95"])), abs(float(row["ci_high_95"])))
            same_sign = float(row["ci_low_95"]) * float(row["ci_high_95"]) > 0
            pract_vals.append(
                "Full CI ≥ 25 BDT" if same_sign and lo >= PRACTICAL_THRESHOLD_BDT
                else "Mean ≥ 25 (CI straddles)" if abs(mean) >= PRACTICAL_THRESHOLD_BDT
                else "Below 25 BDT"
            )
        else:
            pract_vals.append("— (kWh)")
    df["practical_sig"] = pract_vals
    cols = [
        "policy_a",
        "policy_b",
        "metric",
        "mean_diff",
        "ci_low_95",
        "ci_high_95",
        "pct_a_better",
        "excludes_zero",
        "practical_sig",
    ]
    labels = {
        "policy_a": "Strategy A",
        "policy_b": "Strategy B",
        "metric": "Metric Compared",
        "mean_diff": "Avg Diff (A − B)",
        "ci_low_95": "95% CI Low",
        "ci_high_95": "95% CI High",
        "pct_a_better": "A Won (%)",
        "excludes_zero": "Statistical (CI excl. 0)?",
        "practical_sig": "25 BDT threshold",
    }
    return _df_to_html_table(
        df,
        columns=cols,
        col_labels=labels,
        map_strategy_cols={"policy_a", "policy_b"},
        map_metric_col="metric",
    )


def _build_block_bootstrap_html(run_dir: Path) -> str:
    """Render additive block-aware cluster bootstrap check table if available."""
    path = run_dir / "block_bootstrap_check.csv"
    if not path.exists():
        return ""
    bdf = pd.read_csv(path)
    rows = []
    for _, r in bdf.iterrows():
        pa_cell, _ = _format_strategy_cell(str(r["policy_a"]))
        pb_cell, _ = _format_strategy_cell(str(r["policy_b"]))
        metric_lbl = METRIC_LABELS.get(str(r["metric"]), str(r["metric"]))
        md = float(r["mean_diff"])
        tone = "val-good" if md < 0 else "val-warn"
        sc_ci = f"[{float(r['scenario_ci_low_95']):+.2f}, {float(r['scenario_ci_high_95']):+.2f}]"
        bl_ci = f"[{float(r['block_ci_low_95']):+.2f}, {float(r['block_ci_high_95']):+.2f}]"
        sig_txt = "Yes" if bool(r["block_excludes_zero"]) else "No"
        threshold = float(r["practical_threshold_bdt"])
        lo = min(abs(float(r["block_ci_low_95"])), abs(float(r["block_ci_high_95"])))
        same_sign = float(r["block_ci_low_95"]) * float(r["block_ci_high_95"]) > 0
        pr_txt = (
            "Full CI ≥ 25 BDT" if same_sign and lo >= threshold
            else "Mean ≥ 25 (CI straddles)" if abs(md) >= threshold
            else "Below 25 BDT"
        )
        rows.append(
            "<tr>"
            f"{pa_cell}{pb_cell}"
            f"<td>{html.escape(metric_lbl)}</td>"
            f"<td class='num {tone}'><strong>{md:+.2f}</strong></td>"
            f"<td class='num'>{html.escape(sc_ci)}</td>"
            f"<td class='num'><strong>{html.escape(bl_ci)}</strong></td>"
            f"<td class='num'>{sig_txt}</td>"
            f"<td class='num'>{pr_txt}</td>"
            "</tr>"
        )
    return (
        "<h3 style='margin:24px 0 6px; font-size:1.02rem;'>"
        "Block-Aware Statistical Check (Reused Source Days)</h3>"
        "<p class='kpi-sub' style='margin:0 0 8px;'>"
        "Because 135 scenarios × 3 days = 405 block draws came from <strong>200 distinct 24-hour PGCB days</strong> "
        "(out of 338 available held-out days), this cluster bootstrap accounts for episodes spanning multiple days and reused days. "
        "<strong>All core conclusions remain unchanged</strong>; note that P3 vs. P1b (+32.74 BDT) has a mean above 25 BDT while its "
        "block-aware CI ([+19.12, +45.79]) straddles 25 BDT, whereas P3 vs. P2 (−189.21 BDT) clears 25 BDT across its full CI."
        "</p>"
        "<p class='kpi-sub' style='margin:0 0 10px; font-size:0.79rem;'>"
        "<strong>Method (block-incidence weighted cluster bootstrap):</strong> In each of 2,000 resamples we draw 200 distinct source days "
        "with replacement (multinomial counts <code>c<sub>d</sub></code>). Every 72h episode <code>i</code> spanning 3 source days "
        "(<code>d1, d2, d3</code>) receives weight <code>w<sub>i</sub> = (c<sub>d1</sub> + c<sub>d2</sub> + c<sub>d3</sub>) / 3</code>, "
        "and the weighted mean difference is computed."
        "</p>"
        "<div class='scroll-hint'>← Swipe table horizontally to view all columns →</div>"
        "<div class='table-wrap'><table><thead><tr>"
        "<th>Strategy A</th><th>Strategy B</th><th>Metric</th><th>Avg Diff (BDT)</th>"
        "<th>Scenario 95% CI</th><th>Block-Aware 95% CI</th><th>Still Excl. 0?</th><th>Practical (≥ 25 BDT)?</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _build_solver_timing_html(results_df: pd.DataFrame) -> str:
    """Render per-policy solver runtime distribution, failures, and fallback summary."""
    rows = []
    for pname, grp in results_df.groupby("policy_name", sort=False):
        cell_html, rc = _format_strategy_cell(str(pname))
        mean_ms = float(grp["mean_solve_ms"].mean())
        p95_ms = float(grp["mean_solve_ms"].quantile(0.95))
        max_ms = float(grp["mean_solve_ms"].max())
        fails = int(grp["solver_failures"].sum())
        fallbacks = int(grp["fallback_steps"].sum()) if "fallback_steps" in grp.columns else 0
        limit_txt = "Rule (<0.01 ms)" if str(pname).startswith("P1") else f"{SOLVER_TIME_LIMIT_MS:,} ms"
        rows.append(
            f"<tr{rc}>{cell_html}"
            f"<td class='num'>{mean_ms:.2f} ms</td>"
            f"<td class='num'>{p95_ms:.2f} ms</td>"
            f"<td class='num'>{max_ms:.2f} ms</td>"
            f"<td class='num'>{html.escape(limit_txt)}</td>"
            f"<td class='num'>{fails}</td>"
            f"<td class='num'>{fallbacks}</td>"
            "</tr>"
        )
    return (
        "<h3 style='margin:24px 0 6px; font-size:1.02rem;'>Solver Runtime &amp; Reliability Summary</h3>"
        "<p class='kpi-sub' style='margin:0 0 10px;'>"
        "Per-scenario average solve time per hourly decision (HiGHS MILP solver). "
        "Zero solver failures and zero rule-fallback steps occurred across all 945 policy-scenario runs."
        "</p>"
        "<div class='scroll-hint'>← Swipe table horizontally to view all columns →</div>"
        "<div class='table-wrap'><table><thead><tr>"
        "<th>Backup Strategy</th><th>Mean Solve (ms)</th><th>95th Percentile (P95)</th>"
        "<th>Max (ms)</th><th>Time Limit / Type</th><th>Solver Failures</th><th>Fallback Steps</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
        "<p class='kpi-sub' style='margin:8px 0 0; font-size:0.78rem;'>"
        "<strong>Hardware &amp; timing method:</strong> Measured with <code>time.perf_counter()</code> on Windows 11 "
        "(AMD64, 12 logical cores), Python 3.14.10, SciPy 1.18.1 (HiGHS MILP). P2/P3 values are per-scenario means across "
        "72 hourly solves (2,000 ms limit per step); P4 is one full 72h MILP solve per scenario."
        "</p>"
    )


def _build_failure_breakdown_html(
    results_df: pd.DataFrame, fail_scenario_id: str, p1b_name: str
) -> str:
    """Build exact cost-component breakdown table for the worst P3 failure scenario."""
    sub = results_df[results_df["scenario_id"] == fail_scenario_id]
    if sub.empty:
        return ""
    p1b_rows = sub[sub["policy_name"] == p1b_name]
    p3_rows = sub[sub["policy_name"] == "P3_stoch_mpc"]
    p4_rows = sub[sub["policy_name"] == "P4_oracle"]
    if p1b_rows.empty or p3_rows.empty or p4_rows.empty:
        return ""
    r1b = p1b_rows.iloc[0]
    r3 = p3_rows.iloc[0]
    r4 = p4_rows.iloc[0]

    p1b_info = _strategy_meta(p1b_name)
    spec = [
        ("Grid Electricity Cost (BDT)", "grid_cost_bdt", False, ""),
        ("Diesel Fuel Cost (BDT)", "diesel_cost_bdt", False, f"{r1b['fuel_litres']:.2f} L vs {r3['fuel_litres']:.2f} L"),
        ("Battery Wear Cost (BDT)", "degradation_cost_bdt", False, f"{r1b['batt_throughput_kwh']:.1f} vs {r3['batt_throughput_kwh']:.1f} kWh throughput"),
        ("Generator Start Fees (BDT)", "gen_start_cost_bdt", False, f"{int(r1b['gen_starts'])} vs {int(r3['gen_starts'])} starts"),
        ("Raw Operating Cost (BDT)", "operating_cost_bdt", True, "Sum of 4 items above"),
        ("Terminal Battery Valuation (BDT)", "terminal_soc_adjustment_bdt", False, "Ending SOC vs 70% start"),
        ("Adjusted Operating Cost (BDT)", "adjusted_operating_cost_bdt", True, "Raw + terminal valuation"),
        ("Unserved-Energy Penalty (BDT)", "unserved_penalty_bdt", False, f"{r1b['noncritical_ens_kwh']:.2f} vs {r3['noncritical_ens_kwh']:.2f} kWh non-crit; 0.000 crit"),
        ("Total Objective (BDT)", "total_objective_bdt", True, "Adjusted op cost + penalties"),
    ]
    tr_html = []
    for label, col, is_sub, note in spec:
        v1b = float(r1b[col])
        v3 = float(r3[col])
        v4 = float(r4[col])
        delta = v3 - v1b
        tone = "val-bad" if delta > 0.5 else ("val-good" if delta < -0.5 else "")
        cls = " class='row-subtotal'" if is_sub else ""
        if col == "total_objective_bdt":
            cls = " class='row-total'"
        tr_html.append(
            f"<tr{cls}>"
            f"<td>{html.escape(label)}<div class='sub-code'>{html.escape(note)}</div></td>"
            f"<td class='num'>{v1b:,.2f}</td>"
            f"<td class='num'>{v3:,.2f}</td>"
            f"<td class='num {tone}'><strong>{delta:+,.2f}</strong></td>"
            f"<td class='num'>{v4:,.2f}</td>"
            "</tr>"
        )
    ops_row = (
        "<tr>"
        "<td>Physical Operations Summary<div class='sub-code'>Not directly in BDT (explains costs above)</div></td>"
        f"<td class='num'>{int(r1b['gen_starts'])} starts · {int(r1b['gen_runtime_hours'])} h · {r1b['fuel_litres']:.1f} L</td>"
        f"<td class='num'>{int(r3['gen_starts'])} starts · {int(r3['gen_runtime_hours'])} h · {r3['fuel_litres']:.1f} L</td>"
        f"<td class='num val-bad'><strong>+{int(r3['gen_starts']) - int(r1b['gen_starts'])} starts · +{int(r3['gen_runtime_hours']) - int(r1b['gen_runtime_hours'])} h</strong></td>"
        f"<td class='num'>{int(r4['gen_starts'])} starts · {int(r4['gen_runtime_hours'])} h · {r4['fuel_litres']:.1f} L</td>"
        "</tr>"
    )
    return (
        "<h3 style='margin:20px 0 8px; font-size:1.05rem;'>Cost-Component Breakdown: Where the +775.01 BDT Came From</h3>"
        "<div class='table-wrap'><table><thead><tr>"
        "<th>Component</th>"
        f"<th>{html.escape(p1b_info['name'])} ({html.escape(p1b_info['code'])})</th>"
        "<th>Uncertainty-Aware Planner (P3)</th>"
        "<th>Delta (P3 − P1b)</th>"
        "<th>Hindsight Best (P4 · LB)</th>"
        "</tr></thead><tbody>"
        + "".join(tr_html)
        + ops_row
        + "</tbody></table></div>"
        "<p class='kpi-sub' style='margin:10px 0 0;'>"
        f"<strong>Why it happened:</strong> In this back-to-back worst-case combo, P3 imported less grid power "
        f"({float(r3['grid_cost_bdt']) - float(r1b['grid_cost_bdt']):+.0f} BDT) and cycled the battery less "
        f"({float(r3['batt_throughput_kwh']):.1f} vs {float(r1b['batt_throughput_kwh']):.1f} kWh throughput), "
        f"leaving lower charge when unexpected follow-on outages arrived beyond its 12-hour lookahead. "
        f"That triggered <strong>{int(r3['gen_starts'])} generator starts ({int(r3['gen_runtime_hours'])} h runtime)</strong> "
        f"vs. <strong>{int(r1b['gen_starts'])} starts ({int(r1b['gen_runtime_hours'])} h)</strong> for P1b — driving "
        f"<strong>{float(r3['diesel_cost_bdt']) - float(r1b['diesel_cost_bdt']):+.0f} BDT</strong> extra diesel, "
        f"<strong>{float(r3['gen_start_cost_bdt']) - float(r1b['gen_start_cost_bdt']):+.0f} BDT</strong> extra start fees, and "
        f"<strong>{float(r3['unserved_penalty_bdt']) - float(r1b['unserved_penalty_bdt']):+.0f} BDT</strong> extra non-critical penalty "
        f"(both kept critical unmet energy at <strong>0.000 kWh</strong>).</p>"
    )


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


def _build_strategy_guide_cards(summary_df: pd.DataFrame, n_sc: int) -> str:
    cards = []
    for _, row in summary_df.iterrows():
        pid = str(row["policy_name"])
        info = _strategy_meta(pid)
        ens_pos = int(row["crit_ens_pos_scenarios"]) if "crit_ens_pos_scenarios" in row else 0
        gen_hrs = float(row["mean_gen_runtime_hours"]) if "mean_gen_runtime_hours" in row else 0.0
        gen_starts = float(row["mean_gen_starts"]) if "mean_gen_starts" in row else 0.0
        extra_cls = ""
        if pid == "P3_stoch_mpc":
            extra_cls = " strat-featured"
        elif pid == "P4_oracle":
            extra_cls = " strat-oracle"
        cards.append(
            f"<div class='strat-card{extra_cls}'>"
            f"<div class='strat-top'>"
            f"<span class='strat-dot' style='background:{info['color']};'></span>"
            f"<span class='badge badge-neutral'>{html.escape(info['code'])}</span>"
            f"<span class='strat-tag'>{html.escape(info['tag'])}</span>"
            f"</div>"
            f"<h3>{html.escape(info['name'])}</h3>"
            f"<p>{html.escape(info['desc'])}</p>"
            f"<div class='strat-stats'>"
            f"<span>Average Total Objective: <strong>{float(row['mean_total_obj_bdt']):,.0f} BDT</strong></span>"
            f"<span>Gen: <strong>{gen_starts:.1f} starts · {gen_hrs:.1f} h</strong></span>"
            f"<span>Runs with Unmet Critical Load: <strong>{ens_pos}/{n_sc}</strong></span>"
            f"</div>"
            f"</div>"
        )
    return "\n".join(cards)


def _build_scenario_options(timelines: dict[str, Any]) -> str:
    opts = [
        '<option value="example_high_stress">Favorable Case for Uncertainty-Aware Planner: Long Outage</option>',
        '<option value="p3_failure_case">Failure Case: Back-to-Back Outages (Where Uncertainty-Aware Planner Lost)</option>',
    ]
    fam_keys = sorted(k for k in timelines if k.startswith("family_"))
    if fam_keys:
        opts.append('<optgroup label="Try One Typical Scenario From Each Outage Type">')
        for k in fam_keys:
            fam_id = k.removeprefix("family_")
            friendly_title, _ = FAMILY_FRIENDLY.get(fam_id, (fam_id.replace("_", " ").title(), ""))
            opts.append(f'<option value="{html.escape(k)}">{html.escape(friendly_title)}</option>')
        opts.append("</optgroup>")
    return "\n".join(opts)


def _build_v1_3_addendum_html() -> str:
    """Render the separate v1.3 Exploratory Addendum section if artifacts exist."""
    v13_dir = REPO_ROOT / "reports" / "experiment_results" / "v1_3_exploratory"
    fig_path = REPO_ROOT / "reports" / "figures" / "11_v1_3_exploratory_summary.png"
    meta_path = v13_dir / "metadata.json"
    if not (meta_path.exists() and fig_path.exists()):
        return ""
    vmeta = json.loads(meta_path.read_text(encoding="utf-8"))
    val_df = pd.read_csv(v13_dir / "val_tuning_summary.csv")
    pa = pd.read_csv(v13_dir / "exp_a_paired_cis.csv")
    pb = pd.read_csv(v13_dir / "exp_b_paired_cis.csv")
    pc = pd.read_csv(v13_dir / "exp_c_24kwh_54_paired_cis.csv")
    fig11_uri = _img_data_uri(fig_path)

    def _pair_obj_rows(df: pd.DataFrame, label: str) -> str:
        sub = df[df["metric"] == "total_objective_bdt"]
        out_rows = []
        for _, r in sub.iterrows():
            md = float(r["mean_diff"])
            tone = "val-good" if md < 0 else "val-warn"
            ci_txt = f"[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]"
            out_rows.append(
                "<tr>"
                f"<td><strong>{html.escape(label)}</strong></td>"
                f"<td>{html.escape(str(r['policy_a']))} − {html.escape(str(r['policy_b']))}</td>"
                f"<td class='num {tone}'><strong>{md:+.2f}</strong></td>"
                f"<td class='num'>{html.escape(ci_txt)}</td>"
                f"<td class='num'>{float(r['pct_a_better']):.1f}%</td>"
                f"<td class='num'>{html.escape(str(r['practical_label']))}</td>"
                "</tr>"
            )
        return "".join(out_rows)

    val_rows = []
    for _, r in val_df.iterrows():
        pn = str(r["policy_name"])
        cls = " class='row-highlight'" if pn == "P3_base" else ""
        tag = " (Selected)" if pn == "P3_base" else (" (Lowest obj., missed ENS guardrail by 0.0015 kWh)" if pn == "P3_h24_cvar25" else "")
        val_rows.append(
            f"<tr{cls}>"
            f"<td><strong>{html.escape(pn)}</strong>{html.escape(tag)}</td>"
            f"<td class='num'>{float(r['mean_total_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['p95_total_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['mean_crit_ens_kwh']):.4f}</td>"
            f"<td class='num'>{float(r['mean_gen_starts']):.2f}</td>"
            f"<td class='num'>{float(r['mean_solve_ms']):.1f} ms</td>"
            "</tr>"
        )

    return f"""
  <!-- v1.3 Exploratory Addendum (Strictly Separate from Frozen run_b160db1a) -->
  <section class="card" id="addendum">
    <div class="sec-head">
      <div>
        <h2>v1.3 Exploratory Addendum: CVaR/24h Lookahead, Cited Dec 2026 Prices &amp; Larger 24 kWh Sweep</h2>
        <p class="sec-desc">Pre-registered before execution (commit <code>{html.escape(str(vmeta['prereg_git_commit']))}</code>) using <strong>fresh seeds</strong> (<code>202703</code> / <code>202704</code>) — keeping frozen primary run <code>run_b160db1a</code> (<code>seed 202699</code>) 100% untouched. Total solver failures across all 4 stages: <strong>{int(vmeta['total_solver_failures'])}</strong>.</p>
      </div>
      <span class="ev-tag">Fresh-Seed Addendum</span>
    </div>
    <div class="banner" style="margin-bottom:14px;">
      <strong>Three Honest Takeaways from v1.3:</strong>
      (1) Doubling lookahead + adding risk aversion (<code>P3_h24_cvar25</code>) did <strong>not</strong> close the gap against <code>P1b</code> (<code>−2.06 BDT</code> vs <code>P3_base</code>, 95% CI <code>[−21.08, +15.39]</code>).
      (2) Under <strong>cited Dec 2026 Bangladesh prices</strong> (<code>16.13 BDT/kWh</code> incl. 5% VAT + <code>135.00 BDT/L</code> diesel), <code>P1b</code>'s lead <strong>widened</strong> to <code>+45.22 BDT</code>.
      (3) At <strong>3× larger sample (<code>N = 54</code>) for <code>24 kWh</code> battery</strong>, the apparent <code>N = 18</code> flip <strong>disappeared</strong>: <code>P3_base</code> trailed <code>P1b</code> by <code>+32.91 BDT</code> (95% CI <code>[+8.63, +61.42]</code>).
    </div>
    <figure role="button" tabindex="0" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}" style="margin-bottom:16px;"><img src="{fig11_uri}" alt="v1.3 Exploratory Addendum 3-Panel Summary" /><figcaption>Panel A: Validation tuning (N=27). Panel B: Fresh-seed tests under v1.1 vs. cited Dec 2026 Bangladesh prices (N=54). Panel C: Larger 24 kWh sweep with 95% CIs (N=54). Click to zoom.</figcaption></figure>

    <h3 style="margin:12px 0 6px; font-size:1rem;">Fresh-Seed Paired Comparisons (Total Objective, N = 54 Each, 2,000 Bootstrap Resamples)</h3>
    <div class="scroll-hint">← Swipe table horizontally to view all columns →</div>
    <div class="table-wrap"><table><thead><tr>
      <th>Experiment</th><th>Comparison (A − B)</th><th>Mean Diff (BDT)</th><th>95% CI</th><th>A Won (%)</th><th>25 BDT Threshold</th>
    </tr></thead><tbody>
      {_pair_obj_rows(pa, 'Exp A · v1.1 Prices (13 BDT, 105 BDT/L)')}
      {_pair_obj_rows(pb, 'Exp B · Cited Dec 2026 (16.13 BDT, 135 BDT/L)')}
      {_pair_obj_rows(pc, 'Exp C · 24 kWh Battery (N = 54)')}
    </tbody></table></div>

    <details class="repro-box" style="margin-top:12px;">
      <summary>Stage 1 Validation Tuning Table (<code>val</code> split, N = 27, seed 202701)</summary>
      <div class="scroll-hint">← Swipe table horizontally to view all columns →</div>
      <div class="table-wrap" style="margin-top:8px;"><table><thead><tr>
        <th>Candidate Policy</th><th>Mean Total Obj. (BDT)</th><th>P95 (BDT)</th><th>Crit. ENS (kWh)</th><th>Mean Gen Starts</th><th>Mean Solve</th>
      </tr></thead><tbody>{''.join(val_rows)}</tbody></table></div>
    </details>
    <p class="kpi-sub" style="margin:10px 0 0;">
      <strong>References:</strong> <a href="{PREREG_V13_URL}" target="_blank" rel="noopener">PREREGISTRATION_V1_3_ADDENDUM.md</a> · <a href="{SOURCES_URL}" target="_blank" rel="noopener">PRICE_AND_EQUIPMENT_SOURCES.md</a> (dated BERC LT-E &amp; BPC gazettes, 186F generator curve, LiFePO4 pack cost/cycle-life, VoLL rationale).
    </p>
  </section>
"""


def _latest_run_dir() -> Path:
    runs = list((REPO_ROOT / "reports" / "experiment_results").glob("run_*"))
    if not runs:
        raise FileNotFoundError("No saved run_* directories found under reports/experiment_results/")

    def _run_utc(d: Path) -> str:
        meta_path = d / "metadata.json"
        if not meta_path.exists():
            return ""
        return str(json.loads(meta_path.read_text(encoding="utf-8")).get("run_utc", ""))

    return max(runs, key=_run_utc)


def build_dashboard(run_dir: Path, out_html: Path) -> Path:
    """Build the self-contained offline dashboard HTML from a saved run directory."""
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

    p1b_info = _strategy_meta(p1b_name)
    physics_ver = str(meta.get("physics_version", base_cfg.get("config_version", "1.1.0")))
    n_sc = int(meta["n_test_scenarios"])
    n_per_fam = max(1, n_sc // max(1, results_df["family"].nunique()))
    distinct_blocks = int(meta["distinct_source_blocks"])

    family_breakdown = _compute_family_breakdown(results_df)
    strategy_guide_html = _build_strategy_guide_cards(summary_df, n_sc)
    block_boot_html = _build_block_bootstrap_html(run_dir)
    solver_timing_html = _build_solver_timing_html(results_df)
    v13_addendum_html = _build_v1_3_addendum_html()

    fig_dir = REPO_ROOT / "reports" / "figures"
    figs = {
        "pareto": _img_data_uri(fig_dir / "06_cost_vs_ens_pareto.png"),
        "dist": _img_data_uri(fig_dir / "07_policy_metric_distributions.png"),
        "regret": _img_data_uri(fig_dir / "08_regret_distributions.png"),
        "tornado": _img_data_uri(fig_dir / "09_sensitivity_tornado.png"),
        "failure": _img_data_uri(fig_dir / "10_p3_failure_case_timeline.png"),
    }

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
    p1b_ens_pos = int(p1b_sum["crit_ens_pos_scenarios"]) if "crit_ens_pos_scenarios" in p1b_sum else 0
    p3_fails = int(p3_sum["total_solver_failures"])

    sens_24kwh = sens_df[sens_df["case_label"].str.contains("24 kWh", na=False)]
    sens_24_val = float(sens_24kwh.iloc[0]["p1b_minus_p3_obj_bdt"]) if not sens_24kwh.empty else 0.0
    sens_24_n = int(sens_24kwh.iloc[0]["n_scenarios"]) if not sens_24kwh.empty else 18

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
            "p95_total_obj_bdt",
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
        "p95_total_obj_bdt": "95th Percentile (P95)",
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

    run_id = f"run_{meta['config_sha256'][:8]}"
    og_path = _build_og_card(
        REPO_ROOT / "reports" / "og_card.png",
        p3_vs_p2_diff=float(p3_vs_p2["mean_diff"]),
        p3_vs_p1b_diff=float(p3_vs_p1b["mean_diff"]),
        p3_win_pct=float(p3_vs_p1b["pct_a_better"]),
        n_sc=n_sc,
        run_id=run_id,
    )
    assert og_path.exists()

    strat_map_js = json.dumps(
        {pid: _strategy_meta(pid) for pid in summary_df["policy_name"].astype(str).tolist()}
    )
    timelines_json = json.dumps(_compact_timelines(timelines), separators=(",", ":"))
    family_json = json.dumps(family_breakdown, separators=(",", ":"))
    summary_csv_json = json.dumps(summary_csv_text)
    baseline_name_json = json.dumps(p1b_name)
    scenario_options_html = _build_scenario_options(timelines)

    gen_idle = base_cfg["generator"]["fuel_idle_litres_per_hour"]["value"]
    gen_slope = base_cfg["generator"]["fuel_litres_per_kwh"]["value"]
    gen_min_on = base_cfg["generator"]["min_on_time_hours"]["value"]
    gen_start_fee = base_cfg["generator"]["start_cost_bdt"]["value"]
    batt_deg = base_cfg["battery"]["degradation_cost_bdt_per_kwh"]["value"]
    crit_pen = exp_cfg["evaluation"]["critical_unserved_penalty_bdt_per_kwh"]["value"]
    nc_pen = exp_cfg["evaluation"]["noncritical_unserved_penalty_bdt_per_kwh"]["value"]

    fail_meta = timelines["failure_case_meta"]
    fail_ref_friendly = _strategy_meta(str(fail_meta["reference_policy"]))["name"]
    fail_breakdown_html = _build_failure_breakdown_html(
        results_df, str(fail_meta["scenario_id"]), p1b_name
    )

    favicon_svg = (
        "data:image/svg+xml,"
        "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
        "%3Crect width='64' height='64' rx='14' fill='%230284c7'/%3E"
        "%3Cpath d='M36 8L14 36h15l-3 20 24-28H35l1-20z' fill='%23fef08a'/%3E"
        "%3C/svg%3E"
    )
    og_desc = (
        "How should a small shop in Bangladesh manage grid, battery, and diesel backup? "
        f"GridForge compares 7 strategies across {n_sc} synthetic 3-day outage scenarios."
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>GridForge — Small-Business Backup-Power Benchmark</title>
<meta name="description" content="{html.escape(og_desc)}" />
<meta property="og:title" content="GridForge — Small-Business Backup-Power Benchmark" />
<meta property="og:description" content="{html.escape(og_desc)}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{SITE_URL}/" />
<meta property="og:image" content="{SITE_URL}/og_card.png" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="GridForge — Small-Business Backup-Power Benchmark" />
<meta name="twitter:description" content="{html.escape(og_desc)}" />
<meta name="twitter:image" content="{SITE_URL}/og_card.png" />
<link rel="icon" type="image/svg+xml" href="{favicon_svg}" />
<style>
  :root {{
    --bg: #f8fafc;
    --bg-elev: #ffffff;
    --card: #ffffff;
    --card-2: #f1f5f9;
    --border: #e2e8f0;
    --border-strong: #0284c7;
    --text: #0f172a;
    --muted: #475569;
    --subtle: #64748b;
    --accent: #0284c7;
    --accent-soft: #e0f2fe;
    --accent-2: #4f46e5;
    --good: #047857;
    --good-soft: #d1fae5;
    --warn: #b45309;
    --warn-soft: #fef3c7;
    --bad: #dc2626;
    --bad-soft: #fee2e2;
    --banner-bg: #fffbeb;
    --banner-border: #f59e0b;
    --banner-text: #78350f;
    --shadow: 0 2px 12px rgba(15, 23, 42, 0.05);
    --shadow-hover: 0 8px 24px rgba(15, 23, 42, 0.08);
    --badge-eng-bg: #dbeafe; --badge-eng-fg: #1d4ed8;
    --badge-scn-bg: #fef3c7; --badge-scn-fg: #92400e;
    --badge-der-bg: #d1fae5; --badge-der-fg: #065f46;
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --bg-elev: #111827;
    --card: #161f33;
    --card-2: #0f172a;
    --border: rgba(148, 163, 184, 0.24);
    --border-strong: #38bdf8;
    --text: #f8fafc;
    --muted: #cbd5e1;
    --subtle: #94a3b8;
    --accent: #38bdf8;
    --accent-soft: rgba(56, 189, 248, 0.2);
    --accent-2: #a5b4fc;
    --good: #34d399;
    --good-soft: rgba(52, 211, 153, 0.2);
    --warn: #fbbf24;
    --warn-soft: rgba(251, 191, 36, 0.2);
    --bad: #f87171;
    --bad-soft: rgba(248, 113, 113, 0.2);
    --banner-bg: rgba(217, 119, 6, 0.16);
    --banner-border: rgba(251, 191, 36, 0.55);
    --banner-text: #fde68a;
    --shadow: 0 6px 24px rgba(0, 0, 0, 0.35);
    --shadow-hover: 0 10px 30px rgba(0, 0, 0, 0.5);
    --badge-eng-bg: rgba(59, 130, 246, 0.25); --badge-eng-fg: #bfdbfe;
    --badge-scn-bg: rgba(245, 158, 11, 0.25); --badge-scn-fg: #fde68a;
    --badge-der-bg: rgba(16, 185, 129, 0.25); --badge-der-fg: #a7f3d0;
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; overflow-x: clip; }}
  body {{
    margin: 0;
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.58;
    overflow-x: clip;
    -webkit-font-smoothing: antialiased;
  }}
  a {{ color: var(--accent); }}
  a:focus-visible, button:focus-visible, select:focus-visible,
  .pol-card:focus-visible, figure:focus-visible, .legend-item:focus-visible, summary:focus-visible {{
    outline: 2.5px solid var(--accent);
    outline-offset: 2px;
  }}

  /* Sticky Top Bar */
  .topbar {{
    position: sticky; top: 0; z-index: 40;
    backdrop-filter: blur(12px);
    background: color-mix(in srgb, var(--bg-elev) 94%, transparent);
    border-bottom: 1px solid var(--border);
    padding: 10px 18px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 8px; font-weight: 800; font-size: 1.05rem; letter-spacing: -0.02em; white-space: nowrap; color: var(--text); text-decoration: none; }}
  .brand-icon {{
    width: 30px; height: 30px; border-radius: 8px;
    background: linear-gradient(135deg, #0284c7, #2563eb);
    display: grid; place-items: center; color: #fff; font-size: 0.95rem;
  }}
  .nav-links {{ display: flex; gap: 2px; flex-wrap: wrap; align-items: center; }}
  .nav-links a {{
    color: var(--muted); text-decoration: none; font-size: 0.77rem; font-weight: 500;
    padding: 4px 6px; border-radius: 7px; transition: all 0.15s; white-space: nowrap;
  }}
  .nav-links a:hover {{ color: var(--accent); background: var(--accent-soft); }}
  .top-actions {{ display: flex; gap: 5px; align-items: center; flex-wrap: nowrap; }}
  .top-actions button, .top-actions .btn-link {{ padding: 5px 8px; font-size: 0.77rem; white-space: nowrap; }}
  #themeBtn {{ min-width: 72px; text-align: center; }}

  /* Hero */
  .hero {{ max-width: 1240px; margin: 20px auto 0; padding: 0 22px; }}
  .hero-box {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 24px 28px;
    box-shadow: var(--shadow);
  }}
  .eyebrow {{
    display: inline-block; font-size: 0.76rem; font-weight: 700; color: var(--accent);
    background: var(--accent-soft); padding: 3px 11px; border-radius: 999px;
    letter-spacing: 0.03em; margin-bottom: 10px;
  }}
  .hero h1 {{
    margin: 0 0 8px 0; font-size: clamp(1.45rem, 2.8vw, 2.1rem);
    line-height: 1.2; letter-spacing: -0.03em; max-width: 880px;
  }}
  .hero-lead {{ font-size: 0.98rem; color: var(--muted); max-width: 780px; margin: 0 0 16px 0; }}
  .hero-actions {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 16px; }}
  .cta-primary {{
    display: inline-flex; align-items: center; gap: 6px;
    background: #0284c7; color: #fff; text-decoration: none;
    padding: 10px 18px; border-radius: 10px; font-weight: 700; font-size: 0.92rem;
    box-shadow: 0 3px 10px rgba(2, 132, 199, 0.25); transition: background 0.15s;
  }}
  .cta-primary:hover {{ background: #0369a1; }}
  .btn-link {{
    display: inline-flex; align-items: center; gap: 5px;
    background: var(--card-2); color: var(--text); text-decoration: none;
    border: 1px solid var(--border); padding: 9px 14px; border-radius: 9px;
    font-size: 0.85rem; font-weight: 600; transition: border-color 0.15s;
  }}
  .btn-link:hover {{ border-color: var(--border-strong); color: var(--accent); }}

  /* Compact 3-Step Strip */
  .how-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px; margin: 0 0 14px;
  }}
  .how-step {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 10px;
    padding: 11px 14px; display: flex; gap: 10px; align-items: flex-start;
  }}
  .how-num {{
    flex-shrink: 0; display: inline-grid; place-items: center; width: 22px; height: 22px;
    border-radius: 50%; background: var(--accent); color: #fff;
    font-size: 0.76rem; font-weight: 800; margin-top: 2px;
  }}
  .how-step h3 {{ margin: 0 0 2px 0; font-size: 0.88rem; }}
  .how-step p {{ margin: 0; font-size: 0.8rem; color: var(--muted); }}

  .banner {{
    background: var(--banner-bg); border: 1px solid var(--banner-border); color: var(--banner-text);
    padding: 10px 14px; border-radius: 10px; font-size: 0.84rem; line-height: 1.48;
  }}
  .meta-pills {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }}
  .meta-pill {{
    background: var(--card-2); border: 1px solid var(--border);
    padding: 3px 10px; border-radius: 999px; font-size: 0.74rem; color: var(--subtle);
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .prov-note {{ font-size: 0.78rem; color: var(--subtle); margin: 8px 0 0; }}

  main {{ max-width: 1240px; margin: 0 auto; padding: 20px 22px 68px; }}

  /* Top 3 Findings Grid */
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px; margin-bottom: 22px;
  }}
  .kpi-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px 20px; box-shadow: var(--shadow);
  }}
  .kpi-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }}
  .kpi-label {{ font-size: 0.84rem; font-weight: 700; color: var(--text); line-height: 1.32; }}
  .kpi-val {{ font-size: 1.7rem; font-weight: 800; margin: 6px 0 4px; font-variant-numeric: tabular-nums; letter-spacing: -0.025em; }}
  .kpi-sub {{ font-size: 0.82rem; color: var(--muted); }}

  /* Section Cards */
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 16px;
    padding: 24px 26px; margin-bottom: 22px; box-shadow: var(--shadow);
    scroll-margin-top: 72px;
  }}
  .sec-head {{
    display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap;
    gap: 10px; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 16px;
  }}
  .sec-head h2 {{ margin: 0 0 4px 0; font-size: 1.25rem; letter-spacing: -0.02em; }}
  .sec-desc {{ margin: 0; font-size: 0.9rem; color: var(--muted); max-width: 780px; }}
  .ev-tag {{
    font-size: 0.71rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
    padding: 4px 10px; border-radius: 999px; background: var(--accent-soft); color: var(--accent);
    white-space: nowrap;
  }}

  /* Strategy Guide Grid */
  .strat-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(255px, 1fr)); gap: 12px;
  }}
  .strat-card {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 12px;
    padding: 15px 16px; display: flex; flex-direction: column; gap: 6px;
  }}
  .strat-featured {{ background: color-mix(in srgb, var(--good-soft) 45%, var(--card)); border-color: color-mix(in srgb, var(--good) 45%, var(--border)); }}
  .strat-oracle {{ background: color-mix(in srgb, var(--accent-2) 8%, var(--card)); border-color: color-mix(in srgb, var(--accent-2) 32%, var(--border)); }}
  .strat-top {{ display: flex; align-items: center; gap: 8px; }}
  .strat-dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }}
  .strat-tag {{ font-size: 0.72rem; color: var(--subtle); font-weight: 600; margin-left: auto; }}
  .strat-card h3 {{ margin: 2px 0 0; font-size: 0.95rem; }}
  .strat-card p {{ margin: 0; font-size: 0.82rem; color: var(--muted); flex: 1; }}
  .strat-stats {{
    margin-top: 6px; padding-top: 8px; border-top: 1px solid var(--border);
    display: flex; flex-direction: column; gap: 2px;
    font-size: 0.78rem; color: var(--muted); font-variant-numeric: tabular-nums;
  }}

  /* Controls & Buttons */
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 12px; }}
  .ctrl-label {{ font-size: 0.86rem; font-weight: 600; color: var(--text); }}
  select, button {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    padding: 7px 12px; border-radius: 9px; font-size: 0.85rem; cursor: pointer;
    transition: all 0.15s; font-family: inherit; max-width: 100%;
  }}
  select:hover, button:hover {{ border-color: var(--border-strong); }}
  button.primary {{ background: #0284c7; border: 1px solid #0284c7; color: #fff; font-weight: 600; }}
  button.primary:hover {{ background: #0369a1; }}
  button.compare-active {{ background: #047857; border: 1px solid #047857; color: #fff; font-weight: 700; }}
  .toggle-group {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .pill-btn {{ padding: 5px 12px; border-radius: 999px; font-size: 0.79rem; font-weight: 600; background: var(--card-2); }}
  .pill-btn.active {{ background: var(--accent); color: #fff; border-color: var(--accent); }}

  /* Pre-Outage Strip */
  .metrics-strip {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 14px; margin-bottom: 12px; font-size: 0.82rem; color: var(--text);
    display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center;
  }}
  .soc-chip {{
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.76rem;
    font-weight: 600; background: var(--card); border: 1px solid var(--border);
    font-variant-numeric: tabular-nums; margin-right: 4px; margin-top: 2px;
  }}

  /* Interactive Timeline SVG */
  .chart-shell {{
    position: relative; background: var(--card-2); border: 1px solid var(--border);
    border-radius: 12px; padding: 10px; overflow-x: auto; -webkit-overflow-scrolling: touch; touch-action: pan-y;
  }}
  .timeline-svg {{
    width: 100%; height: auto; min-width: 520px; max-height: 410px; display: block; cursor: crosshair;
  }}
  .compare-grid {{
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px;
  }}
  .compare-pane {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 12px; padding: 10px;
    min-width: 0; max-width: 100%; overflow: hidden;
  }}
  .compare-head {{
    display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 6px;
    margin-bottom: 6px; font-size: 0.84rem;
  }}
  .compare-pane .timeline-svg {{ min-width: 420px; }}
  .tooltip {{
    position: fixed; pointer-events: none; display: none; z-index: 60;
    background: #0f172a; color: #f8fafc; border: 1px solid #38bdf8;
    border-radius: 9px; padding: 10px 12px; font-size: 0.78rem; min-width: 230px;
    box-shadow: 0 12px 28px rgba(15, 23, 42, 0.45); font-variant-numeric: tabular-nums;
  }}
  .tooltip-title {{ font-weight: 700; margin-bottom: 5px; border-bottom: 1px solid rgba(148,163,184,0.3); padding-bottom: 3px; }}
  .tooltip-row {{ display: flex; justify-content: space-between; gap: 12px; margin: 2px 0; }}
  .legend-bar {{
    display: flex; flex-wrap: wrap; gap: 10px 14px; font-size: 0.79rem; color: var(--muted);
    margin-top: 11px; align-items: center;
  }}
  .legend-item {{
    display: inline-flex; align-items: center; gap: 6px; cursor: pointer; user-select: none; font-weight: 500;
    padding: 3px 6px; border-radius: 6px;
  }}
  .legend-item:hover {{ background: var(--card-2); }}
  .legend-item.off {{ opacity: 0.38; text-decoration: line-through; }}
  .swatch {{ width: 14px; height: 4px; border-radius: 2px; display: inline-block; }}

  /* Glossary */
  .glossary {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 8px;
    margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border);
  }}
  .gloss-item {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 9px;
    padding: 8px 11px; font-size: 0.78rem; color: var(--muted);
  }}
  .gloss-item strong {{ color: var(--text); display: block; font-size: 0.8rem; margin-bottom: 1px; }}

  /* Strategy Picker Cards */
  .pol-cards {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(225px, 1fr));
    gap: 10px; margin-top: 10px;
  }}
  .pol-card {{
    background: var(--card-2); border: 1.5px solid var(--border); border-radius: 11px;
    padding: 12px 14px; font-size: 0.81rem; cursor: pointer; transition: all 0.15s;
    position: relative;
  }}
  .pol-card:hover {{ border-color: var(--border-strong); background: var(--card); transform: translateY(-1px); box-shadow: var(--shadow); }}
  .pol-card.active {{
    border-color: var(--accent); background: var(--card);
    box-shadow: 0 0 0 3px var(--accent-soft);
  }}
  .pol-state {{ font-size: 0.71rem; font-weight: 700; color: var(--subtle); margin-top: 4px; }}
  .pol-card.active .pol-state {{ color: var(--accent); }}
  .pol-card .big {{ font-size: 1.12rem; font-weight: 800; font-variant-numeric: tabular-nums; margin: 4px 0 2px; }}

  /* Cost Formula Box */
  .formula-box {{
    background: var(--card-2); border: 1px solid var(--border); border-left: 4px solid var(--accent);
    border-radius: 10px; padding: 12px 16px; margin-bottom: 16px; font-size: 0.83rem;
  }}
  .formula-box ul {{ margin: 6px 0 0 18px; padding: 0; color: var(--muted); }}
  .formula-box li {{ margin: 3px 0; }}

  /* Caveat Box */
  .caveat-box {{
    background: var(--banner-bg); border: 1px solid var(--banner-border); color: var(--banner-text);
    border-radius: 10px; padding: 11px 14px; margin-top: 14px; font-size: 0.83rem;
  }}

  /* 9 Families Grid */
  .fam-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 12px; }}
  .fam-card {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px 15px;
  }}
  .fam-title {{ display: flex; justify-content: space-between; align-items: flex-start; font-size: 0.9rem; font-weight: 700; gap: 8px; }}
  .fam-desc {{ font-size: 0.79rem; color: var(--muted); margin: 2px 0 9px; }}
  .bar-row {{ display: grid; grid-template-columns: 112px 1fr 56px; align-items: center; gap: 8px; font-size: 0.77rem; margin: 4px 0; }}
  .bar-track {{ background: color-mix(in srgb, var(--subtle) 22%, transparent); height: 8px; border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; }}

  /* Tables & Mobile Scroll Hint */
  .scroll-hint {{
    display: none; font-size: 0.74rem; color: var(--subtle); font-weight: 600;
    margin: 0 0 5px 2px;
  }}
  .table-wrap {{
    overflow-x: auto; -webkit-overflow-scrolling: touch;
    border-radius: 12px; border: 1px solid var(--border); max-width: 100%;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.82rem; }}
  th, td {{ text-align: left; padding: 9px 11px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
  .table-wrap table th:first-child,
  .table-wrap table td:first-child {{
    position: sticky; left: 0; z-index: 2;
    background: var(--card); box-shadow: 2px 0 6px rgba(15, 23, 42, 0.06);
  }}
  .table-wrap table th:first-child {{ background: var(--card-2); z-index: 3; }}
  .table-wrap tr.row-highlight td:first-child {{ background: color-mix(in srgb, var(--good-soft) 50%, var(--card)); }}
  .table-wrap tr.row-oracle td:first-child {{ background: color-mix(in srgb, var(--accent-2) 10%, var(--card)); }}
  .table-wrap tr.row-subtotal td:first-child {{ background: var(--card-2); }}
  .table-wrap tr.row-total td:first-child {{ background: var(--accent-soft); }}

  /* TL;DR Strip & Decision Guide */
  .tldr-bar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    background: var(--card-2); border: 1px solid var(--border); border-left: 4px solid var(--accent);
    border-radius: 10px; padding: 9px 13px; margin: 0 0 14px; font-size: 0.84rem;
  }}
  .tldr-chip {{
    display: inline-flex; align-items: center; gap: 4px;
    padding: 3px 10px; border-radius: 999px; font-weight: 700; font-size: 0.8rem;
    font-variant-numeric: tabular-nums;
  }}
  .tldr-good {{ background: var(--good-soft); color: var(--good); }}
  .tldr-warn {{ background: var(--warn-soft); color: var(--warn); }}
  .tldr-neutral {{ background: var(--accent-soft); color: var(--accent); }}
  .guide-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 12px;
  }}
  .guide-card {{
    background: var(--card-2); border: 1px solid var(--border); border-top: 4px solid var(--accent);
    border-radius: 12px; padding: 15px 16px;
  }}
  .guide-card.pick-p1b {{ border-top-color: #d97706; }}
  .guide-card.pick-p3 {{ border-top-color: #059669; }}
  .guide-card.pick-avoid {{ border-top-color: #dc2626; }}
  .guide-card h3 {{ margin: 0 0 4px; font-size: 0.94rem; }}
  .guide-pick {{ font-size: 0.78rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 6px; }}
  .guide-card p {{ margin: 0; font-size: 0.82rem; color: var(--muted); }}
  .repro-box {{
    margin: 14px 0 18px; background: var(--card-2); border: 1px solid var(--border);
    border-radius: 10px; padding: 9px 14px;
  }}
  .repro-box summary {{ font-size: 0.85rem; font-weight: 700; cursor: pointer; }}
  .repro-box pre {{
    margin: 8px 0; padding: 10px 12px; border-radius: 8px; overflow-x: auto;
    background: #0f172a; color: #e2e8f0; font-size: 0.78rem; line-height: 1.5;
  }}
  .back-to-top {{
    position: fixed; right: 18px; bottom: 18px; z-index: 50;
    background: #0284c7; color: #fff; border: none; border-radius: 999px;
    padding: 9px 14px; font-size: 0.8rem; font-weight: 700; cursor: pointer;
    box-shadow: 0 6px 18px rgba(2, 132, 199, 0.35); opacity: 0; pointer-events: none;
    transition: opacity 0.2s;
  }}
  .back-to-top.show {{ opacity: 1; pointer-events: auto; }}
  td.wrap {{ white-space: normal; max-width: 440px; color: var(--muted); }}
  th {{ color: var(--muted); font-weight: 700; background: var(--card-2); font-size: 0.74rem; letter-spacing: 0.015em; }}
  td.num {{ font-variant-numeric: tabular-nums; }}
  .sub-code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.7rem; color: var(--subtle); margin-top: 2px; white-space: normal; }}
  tr:last-child td {{ border-bottom: none; }}
  tr.row-highlight td {{ background: color-mix(in srgb, var(--good-soft) 50%, transparent); }}
  tr.row-oracle td {{ background: color-mix(in srgb, var(--accent-2) 8%, transparent); }}
  tr.row-subtotal td {{ background: var(--card-2); font-weight: 600; }}
  tr.row-total td {{ background: var(--accent-soft); font-weight: 800; border-top: 2px solid var(--border-strong); }}
  .val-good {{ color: var(--good); }}
  .val-bad {{ color: var(--bad); }}
  .val-warn {{ color: var(--warn); }}
  .unit {{ color: var(--subtle); font-size: 0.76rem; }}

  /* Badges */
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 0.69rem; font-weight: 700; letter-spacing: 0.02em; white-space: nowrap;
  }}
  .badge-neutral {{ background: color-mix(in srgb, var(--subtle) 20%, transparent); color: var(--text); }}
  .badge-good {{ background: var(--good-soft); color: var(--good); }}
  .badge-warn {{ background: var(--warn-soft); color: var(--warn); }}
  .badge-accent {{ background: var(--accent-soft); color: var(--accent); }}
  .badge-bound {{ background: color-mix(in srgb, var(--accent-2) 18%, transparent); color: var(--accent-2); }}
  .badge-engineering_assumption {{ background: var(--badge-eng-bg); color: var(--badge-eng-fg); }}
  .badge-scenario_parameter {{ background: var(--badge-scn-bg); color: var(--badge-scn-fg); }}
  .badge-derived_feature {{ background: var(--badge-der-bg); color: var(--badge-der-fg); }}

  /* Figures & Lightbox */
  .img-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; }}
  .img-grid > *, .limits > *, .compare-grid > *, .kpi-grid > * {{ min-width: 0; max-width: 100%; }}
  figure {{
    margin: 0; background: #ffffff; border-radius: 12px; padding: 10px; color: #0f172a;
    border: 1px solid var(--border); cursor: zoom-in; transition: box-shadow 0.15s;
  }}
  figure:hover {{ box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12); }}
  figure img {{ width: 100%; height: auto; display: block; border-radius: 6px; }}
  figcaption {{ font-size: 0.81rem; color: #334155; margin-top: 7px; font-weight: 500; }}
  .lightbox {{
    position: fixed; inset: 0; background: rgba(15, 23, 42, 0.92); z-index: 100;
    display: none; place-items: center; padding: 20px; cursor: zoom-out;
  }}
  .lightbox.open {{ display: grid; }}
  .lightbox img {{ max-width: 96vw; max-height: 90vh; border-radius: 10px; background: #fff; padding: 8px; cursor: default; }}
  .lightbox-close {{
    position: fixed; top: 16px; right: 20px; z-index: 101;
    background: #ffffff; color: #0f172a; border: none; border-radius: 999px;
    padding: 8px 14px; font-weight: 700; font-size: 0.85rem; cursor: pointer;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
  }}
  .lightbox-close:hover {{ background: #e2e8f0; }}

  .limits {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px; }}
  .limit-box {{ background: var(--card-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }}
  details {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 10px;
    padding: 11px 15px; margin-bottom: 8px;
  }}
  summary {{ font-weight: 600; font-size: 0.91rem; cursor: pointer; }}
  details p {{ margin: 7px 0 2px; font-size: 0.86rem; color: var(--muted); }}

  footer {{
    text-align: center; padding: 22px 16px; font-size: 0.8rem; color: var(--subtle);
    border-top: 1px solid var(--border);
  }}
  @media (max-width: 960px) {{
    .kpi-grid {{ grid-template-columns: 1fr; }}
    .compare-grid {{ grid-template-columns: 1fr; }}
  }}
  .winner-banner {{
    background: var(--accent-soft); border: 1.5px solid var(--border-strong); color: var(--text);
    border-radius: 10px; padding: 10px 14px; margin-bottom: 10px; font-size: 0.84rem;
    display: none; flex-wrap: wrap; gap: 6px 16px; align-items: center; justify-content: space-between;
  }}
  .winner-banner.p1b {{ background: var(--warn-soft); border-color: var(--warn); }}
  .winner-banner.p3 {{ background: var(--good-soft); border-color: var(--good); }}
  .demo-tip {{
    font-size: 0.83rem; color: var(--muted); background: var(--card-2);
    border: 1px dashed var(--border-strong); border-radius: 9px; padding: 7px 12px;
    margin-bottom: 10px;
  }}
  .prov-details {{
    margin-top: 12px; background: var(--card-2); border: 1px solid var(--border);
    border-radius: 10px; padding: 8px 13px;
  }}
  .prov-details summary {{ font-size: 0.81rem; font-weight: 600; color: var(--muted); cursor: pointer; }}
  .cta-secondary {{
    display: inline-flex; align-items: center; gap: 6px;
    background: var(--warn-soft); color: var(--warn); border: 1px solid var(--warn);
    padding: 9px 15px; border-radius: 10px; font-weight: 700; font-size: 0.88rem; cursor: pointer;
  }}
  .cta-secondary:hover {{ filter: brightness(0.97); }}
  @media (max-width: 760px) {{
    .scroll-hint {{ display: block; }}
    .table-wrap table th:first-child,
    .table-wrap table td:first-child {{
      max-width: 142px; min-width: 112px; white-space: normal;
      line-height: 1.28; font-size: 0.74rem; padding: 8px 8px;
    }}
    .limits, .img-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .topbar {{ padding: 8px 12px; }}
    .nav-links {{ display: none; }}
    .hero, main {{ padding-left: 12px; padding-right: 12px; }}
    .hero-box, .card {{ padding: 16px 14px; }}
    .hero h1 {{ font-size: 1.38rem; }}
    .kpi-val {{ font-size: 1.48rem; }}
    .compare-pane .timeline-svg {{ min-width: 480px; }}
    .top-actions button, .top-actions .btn-link {{ padding: 5px 7px; font-size: 0.74rem; }}
    #themeBtn {{ min-width: 62px; }}
  }}
</style>
</head>
<body>

<nav class="topbar" aria-label="Primary navigation">
  <a href="#overview" class="brand">
    <div class="brand-icon" aria-hidden="true">⚡</div>
    <span>GridForge</span>
  </a>
  <div class="nav-links">
    <a href="#overview">Overview</a>
    <a href="#explorer">Explorer</a>
    <a href="#guide">Guide</a>
    <a href="#benchmark">Results</a>
    <a href="#sensitivity">Sensitivity</a>
    <a href="#failure">Failure</a>
  </div>
  <div class="top-actions">
    <a class="btn-link" href="{GITHUB_URL}" target="_blank" rel="noopener">GitHub</a>
    <a class="btn-link" href="{REPORT_URL}" target="_blank" rel="noopener">Report</a>
    <button type="button" onclick="toggleTheme()" id="themeBtn" aria-label="Toggle color theme">☾ Dark</button>
    <button type="button" class="primary" onclick="downloadSummaryCsv()">⬇ CSV</button>
  </div>
</nav>

<div class="hero" id="overview">
  <div class="hero-box">
    <span class="eyebrow">Open-Source Backup-Power Benchmark · Bangladesh Small Business</span>
    <h1>How Should a Small Shop Manage Grid, Battery &amp; Diesel Backup?</h1>
    <p class="hero-lead">
      GridForge compares 7 backup-power strategies across <strong>{n_sc} unseen 3-day synthetic outage scenarios</strong> built on <a href="{UCI_URL}" target="_blank" rel="noopener">92,650 hours of PGCB national grid records (UCI ID 1175)</a>.
    </p>
    <div class="tldr-bar" id="tldr" aria-label="10-second summary">
      <strong>10-Second TL;DR:</strong>
      <span class="tldr-chip tldr-good">−189 BDT vs single-forecast (P2) ✅</span>
      <span class="tldr-chip tldr-warn">+33 BDT vs tuned rule (P1b) ❌ (on mean)</span>
      <span class="tldr-chip tldr-neutral">{n_sc} scenarios · {p3_fails} solver failures</span>
    </div>
    <div class="hero-actions">
      <a href="#explorer" class="cta-primary">Explore an Outage →</a>
      <button type="button" class="cta-secondary" onclick="openFailureComparison()">Inspect Failure Case (P1b vs P3) →</button>
    </div>

    <section class="kpi-grid" id="findings" aria-label="Top three main findings" style="margin:6px 0 14px;">
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">{h2_title}</span><span class="badge {h2_badge_cls}">{h2_badge_txt}</span></div>
        <div class="kpi-val {h2_val_cls}">{p3_vs_p2['mean_diff']:+.2f} BDT</div>
        <div class="kpi-sub">P3 beat P2 on average total objective (<strong>Full CI ≥ 25 BDT</strong>; won <strong>{p3_vs_p2['pct_a_better']:.1f}%</strong> of runs).</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">{h1_title}</span><span class="badge {h1_badge_cls}">{h1_badge_txt}</span></div>
        <div class="kpi-val {h1_val_cls}">{p3_vs_p1b['mean_diff']:+.2f} BDT</div>
        <div class="kpi-sub">P3 lost to {html.escape(p1b_info['code'])} by <strong>{p3_vs_p1b['mean_diff']:+.2f} BDT</strong> on mean objective ({p3_vs_p1b_op['mean_diff']:+.2f} BDT adj. op cost), despite winning <strong>{p3_vs_p1b['pct_a_better']:.1f}%</strong> of individual runs — rare extreme bursts pulled the mean up.</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-top"><span class="kpi-label">Runs with Unmet Critical Load (P3)</span><span class="badge {ens_badge_cls}">{ens_badge_txt}</span></div>
        <div class="kpi-val">{p3_ens_mean:.4f} kWh</div>
        <div class="kpi-sub">Best simple rule ({html.escape(p1b_info['code'])}): <strong>{p1b_ens_pos} / {n_sc}</strong> ({p1b_ens_mean:.4f} kWh avg). {p3_fails} solver failures.</div>
      </div>
    </section>

    <div class="banner">
      <strong>Scope &amp; Metric Notice:</strong> All shop-level outages are <strong>synthetic scenarios</strong> (national PGCB data gives stress context only). The headline <strong>Total Objective</strong> combines <strong>operating cost</strong> (grid, diesel, battery wear, generator starts) + <strong>terminal battery valuation</strong> + <strong>unserved-energy penalties</strong> — fixed equipment only, not verified real-world savings or payback.
    </div>

    <details class="prov-details">
      <summary>Run Provenance &amp; Data Sampling Details (<code>run_{html.escape(meta['config_sha256'][:8])}</code> · {distinct_blocks} / 338 held-out days)</summary>
      <div class="meta-pills" style="margin-top:8px;">
        <span class="meta-pill">Run: run_{html.escape(meta['config_sha256'][:8])}</span>
        <span class="meta-pill">Commit: {html.escape(str(meta['git_commit']))}</span>
        <span class="meta-pill">Physics: v{html.escape(physics_ver)}</span>
        <span class="meta-pill">{n_sc} Scenarios (9 families × {n_per_fam})</span>
        <span class="meta-pill">{distinct_blocks} / 338 Held-Out Days Sampled</span>
      </div>
      <p class="prov-note">
        <strong>Config Hash &amp; Sampling:</strong> <code>run_{html.escape(meta['config_sha256'][:8])}</code> is the prefix of SHA-256 <code>{html.escape(meta['config_sha256'][:16])}…</code>; commit <code>{html.escape(str(meta['git_commit']))}</code> identifies the exact code snapshot. From <strong>338 eligible held-out 24h PGCB days</strong> (2024-07-01 to 2025-06-17: 199 normal, 127 moderate, 12 high-stress), 135 × 3 = 405 draws with replacement touched <strong>{distinct_blocks} distinct days</strong>. Primary source: <a href="{UCI_URL}" target="_blank" rel="noopener">PGCB Hourly Generation Dataset (UCI ID 1175, DOI 10.24432/C59P6V)</a>. BPDB daily data was reserved as a supporting cross-check reference only and was <strong>not</strong> used in <code>run_{html.escape(meta['config_sha256'][:8])}</code>.
      </p>
      <div class="how-grid" style="margin:10px 0 2px;">
        <div class="how-step">
          <div class="how-num">1</div>
          <div><h3>Real National Context</h3><p>92,650 hours of PGCB national grid records (2015–2025) anchor calm vs. high-stress periods.</p></div>
        </div>
        <div class="how-step">
          <div class="how-num">2</div>
          <div><h3>One Hypothetical Shop</h3><p>12 kWh battery, 5 kW inverter, 5 kW diesel generator, open 9 AM–10 PM.</p></div>
        </div>
        <div class="how-step">
          <div class="how-num">3</div>
          <div><h3>Fair Head-to-Head Test</h3><p>Identical {n_sc} scenarios, fuel curve ({gen_idle} L/h idle + {gen_slope} L/kWh), and prices.</p></div>
        </div>
      </div>
    </details>
  </div>
</div>

<main>
  <!-- 1. Interactive Dual-Panel Dispatch Explorer -->
  <section class="card" id="explorer">
    <div class="sec-head">
      <div>
        <h2>Interactive 3-Day Outage Explorer</h2>
        <p class="sec-desc">Hover or touch any hour to compare grid import, diesel output, and battery state of charge on identical synthetic outages.</p>
      </div>
      <span class="ev-tag">Main Demo</span>
    </div>
    <div class="demo-tip"><strong>Start here:</strong> Choose <em>"Failure Case: Back-to-Back Outages"</em>, then click <strong>Compare: P1b vs P3</strong> — or use the preset button at the top.</div>
    <div class="controls">
      <label class="ctrl-label" for="scenarioSelect">Scenario:</label>
      <select id="scenarioSelect" onchange="renderTimeline()">
        {scenario_options_html}
      </select>
      <button type="button" id="compareToggleBtn" onclick="toggleCompare()">⇄ Compare: Tuned Rule (P1b) vs. Uncertainty-Aware Planner (P3)</button>
      <button type="button" id="resetExplorerBtn" onclick="resetExplorer()">↺ Reset</button>
    </div>

    <div id="compareWinnerBanner" class="winner-banner" role="status" aria-live="polite"></div>
    <div id="outageMetricsStrip" class="metrics-strip"></div>

    <div id="singleChartWrap" class="chart-shell">
      <svg id="timelineSvg" class="timeline-svg" viewBox="0 0 1000 390" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Hourly dispatch and battery state of charge timeline"></svg>
    </div>

    <div id="compareChartWrap" class="compare-grid" style="display:none;">
      <div class="compare-pane">
        <div class="compare-head" id="compareHeadLeft"></div>
        <div class="chart-shell" style="padding:6px; border:none;">
          <svg id="compareSvgLeft" class="timeline-svg" viewBox="0 0 1000 390" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Tuned Threshold Rule P1b timeline"></svg>
        </div>
      </div>
      <div class="compare-pane">
        <div class="compare-head" id="compareHeadRight"></div>
        <div class="chart-shell" style="padding:6px; border:none;">
          <svg id="compareSvgRight" class="timeline-svg" viewBox="0 0 1000 390" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Uncertainty-Aware Planner P3 timeline"></svg>
        </div>
      </div>
    </div>

    <div class="legend-bar" id="legendBar">
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="outage" onclick="toggleSeries('outage')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('outage');}}"><span class="swatch" style="background:repeating-linear-gradient(45deg,rgba(220,38,38,0.38),rgba(220,38,38,0.38) 3px,rgba(220,38,38,0.08) 3px,rgba(220,38,38,0.08) 6px); height:10px; border:1px solid rgba(220,38,38,0.5);"></span>Hatched Band = Grid Outage (synthetic)</span>
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="total" onclick="toggleSeries('total')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('total');}}"><span class="swatch" style="background:#64748b;"></span>Dotted Gray = Shop Demand (kW)</span>
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="grid" onclick="toggleSeries('grid')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('grid');}}"><span class="swatch" style="background:#0284c7;"></span>Solid Blue = Utility Grid (kW)</span>
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="gen" onclick="toggleSeries('gen')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('gen');}}"><span class="swatch" style="border-top:3px dashed #d97706; background:none; height:0;"></span>Dashed Amber = Diesel Output (kW)</span>
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="unmet" onclick="toggleSeries('unmet')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('unmet');}}"><span class="swatch" style="background:#dc2626; height:10px;"></span>Red Bar = Unmet Load (kWh)</span>
      <span class="legend-item" role="button" tabindex="0" title="Click to toggle series" data-series="soc" onclick="toggleSeries('soc')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleSeries('soc');}}"><span class="swatch" style="background:#0f766e;"></span>Teal Line + Dots = Battery SOC % (20%–90%)</span>
    </div>

    <div class="ctrl-label" style="margin-top:14px;">Select a strategy card to inspect it on this scenario (cards are clickable / keyboard-accessible):</div>
    <div id="policyCompareCards" class="pol-cards"></div>

    <div class="glossary" aria-label="Glossary of technical terms">
      <div class="gloss-item"><strong>SOC (State of Charge)</strong>Battery charge level as a % of 12 kWh capacity (operating bounds: 20%–90%).</div>
      <div class="gloss-item"><strong>ENS (Energy Not Served)</strong>Electricity demand that could not be supplied during an hour, measured in kWh.</div>
      <div class="gloss-item"><strong>MPC (Model Predictive Control)</strong>Rolling-horizon planner that re-optimizes the next 12 hours at every time step.</div>
      <div class="gloss-item"><strong>P95 (95th Percentile)</strong>Value that 95% of runs fall at or below — shows tail severity without hiding outliers.</div>
      <div class="gloss-item"><strong>Battery Throughput</strong>Total energy moved <em>into plus out of</em> the battery (charge + discharge kWh); wear is billed on this total.</div>
    </div>
  </section>

  <!-- Actionable Decision Guide -->
  <section class="card" id="guide">
    <div class="sec-head">
      <div>
        <h2>Which Strategy Should a Shop Actually Pick?</h2>
        <p class="sec-desc">Actionable guidance derived strictly from saved <code>run_{html.escape(meta['config_sha256'][:8])}</code> per-family and sensitivity results (synthetic scenarios — validate locally before real deployment).</p>
      </div>
      <span class="ev-tag">Decision Guide</span>
    </div>
    <div class="guide-grid">
      <div class="guide-card pick-p1b">
        <div class="guide-pick val-warn">Pick Tuned Rule (P1b)</div>
        <h3>Severe, Long, or Back-to-Back Outages</h3>
        <p><strong>15–25 h outages / 72 h (12 kWh battery):</strong> P1b beats P3 by <strong>+39.9 to +120.5 BDT</strong> on mean objective (<code>high_stress</code> +39.9, <code>long_persistent</code> +88.1, <code>combined_worst</code> +120.5) AND delivers <strong>0.0000 kWh</strong> critical ENS (vs 0.016–0.024 kWh for P3). Zero forecasting hardware needed.</p>
      </div>
      <div class="guide-card pick-p3">
        <div class="guide-pick val-good">Uncertainty-Aware (P3) Edges Ahead</div>
        <h3>Short or Moderate Outages</h3>
        <p><strong>2–5 h outages / 72 h (12 kWh battery):</strong> P3 beats P1b by <strong>−15.81 BDT</strong> (86.7% wins) on <code>short_outages</code> and <strong>−3.27 BDT</strong> (60.0% wins) on <code>moderate_stress</code>, with <strong>0.0000 kWh</strong> critical ENS for both. Small margin — below 25 BDT practical bar.</p>
      </div>
      <div class="guide-card pick-p3">
        <div class="guide-pick val-good">Reliability Advantage for P3</div>
        <h3>Undersized Battery (6 kWh Sweep, N=18)</h3>
        <p>When storage is tight, P3 cuts P1b's unmet critical energy by <strong>97%</strong> (<code>0.0980 → 0.0032 kWh</code>) at near-identical objective (<code>+0.14 BDT</code>). At 24 kWh, the small N=18 hint (+17.02 BDT) was <strong>refuted at N=54 in <a href="#addendum">v1.3 Exp C</a></strong>: P1b led by <strong>+32.91 BDT</strong> (95% CI <code>[+8.63, +61.42]</code>).</p>
      </div>
      <div class="guide-card pick-avoid">
        <div class="guide-pick val-bad">Avoid Deploying</div>
        <h3>Single-Forecast Planner (P2)</h3>
        <p>Worst policy overall: loses <strong>−189.21 BDT</strong> to P3 on mean objective (<strong>−417 to −469 BDT</strong> in severe regimes) and suffers the most runs with unmet critical load (<strong>29 / 135</strong> vs 12 for P3 and 2 for P1b).</p>
      </div>
    </div>
    <div class="caveat-box" style="margin-top:12px;">
      <strong>Cost vs. Reliability Honesty Note:</strong> On the 12 kWh base case, P3's <strong>+32.74 BDT</strong> mean objective deficit vs. P1b is <em>not</em> buying extra reliability — P1b had <strong>fewer</strong> runs with unmet critical load (<strong>2/135</strong>, <code>0.0006 kWh</code> vs <strong>12/135</strong>, <code>0.0080 kWh</code> for P3). P3's reliability advantage appears against untuned <code>P1</code> (18/135), deterministic <code>P2</code> (29/135), and in the small-battery <code>6 kWh</code> sweep.
    </div>
  </section>

  <!-- Plain-English Guide to the 7 Strategies -->
  <section class="card" id="strategies">
    <div class="sec-head">
      <div>
        <h2>Meet the 7 Backup Strategies Tested</h2>
        <p class="sec-desc">Codes like <code>P1b</code> or <code>P3</code> are short labels for these 7 approaches. Every strategy faces identical outage traces and physics.</p>
      </div>
      <span class="ev-tag">Strategy Guide</span>
    </div>
    <div class="strat-grid">
      {strategy_guide_html}
    </div>
  </section>

  <!-- 2. Performance Across All 9 Outage Scenario Types -->
  <section class="card" id="families">
    <div class="sec-head">
      <div>
        <h2>Average Total Objective Across All 9 Outage Types ({n_per_fam} Runs Each)</h2>
        <p class="sec-desc">Shorter bars are lower average total objective (BDT, incl. penalties). Compare Tuned Rule (P1b), Single-Forecast (P2), Uncertainty-Aware Planner (P3), and Hindsight Lower Bound (P4).</p>
      </div>
      <span class="ev-tag">Held-Out Test Data</span>
    </div>
    <div id="familyGrid" class="fam-grid"></div>
  </section>

  <!-- 3. Full Benchmark Table & Statistical Confidence -->
  <section class="card" id="benchmark">
    <div class="sec-head">
      <div>
        <h2>Full Head-to-Head Results &amp; Statistical Checks</h2>
        <p class="sec-desc">Averages across all {n_sc} unseen 72-hour test scenarios. <strong>Hindsight Theoretical Best (P4)</strong> knows the future and is strictly a lower-bound reference.</p>
      </div>
      <span class="ev-tag">{n_sc} Test Scenarios</span>
    </div>

    <div class="formula-box">
      <strong>Operating Cost vs. Total Objective — What Is Included?</strong>
      <ul>
        <li><strong>Raw Operating Cost:</strong> Grid electricity + Diesel fuel + Battery wear ({batt_deg} BDT/kWh on charge + discharge throughput) + Generator start fees ({gen_start_fee} BDT/start).</li>
        <li><strong>Adjusted Operating Cost:</strong> Raw Operating Cost <em>plus</em> <strong>Terminal Battery Valuation</strong> (values ending battery energy relative to {init_soc_pct}% starting SOC so policies cannot cheat by draining the battery at hour 72).</li>
        <li><strong>Total Objective:</strong> Adjusted Operating Cost <em>plus</em> <strong>Unserved-Energy Penalties</strong> ({crit_pen} BDT/kWh critical load, {nc_pen} BDT/kWh non-critical load).</li>
      </ul>
    </div>

    {_df_to_html_table(summary_df, summary_cols, summary_labels, map_strategy_cols={"policy_name"})}

    <details class="repro-box">
      <summary>Reproduce This Result (Frozen Run <code>run_{html.escape(meta['config_sha256'][:8])}</code> · Commit <code>{html.escape(str(meta['git_commit']))}</code>)</summary>
      <pre>pip install -e ".[dev]"
python src/download_pgcb.py
python src/audit_pgcb.py
python src/run_heldout_experiment.py
python src/block_bootstrap_check.py
python src/build_dashboard.py</pre>
      <p class="kpi-sub" style="margin:4px 0 0;">Verify artifacts: <a href="{PREREG_URL}" target="_blank" rel="noopener">PREREGISTRATION.md</a> · <a href="{REPORT_URL}" target="_blank" rel="noopener">FINAL_REPORT.md</a> · <a href="{GITHUB_URL}/blob/main/reports/experiment_results/run_{html.escape(meta['config_sha256'][:8])}/metadata.json" target="_blank" rel="noopener">metadata.json</a></p>
    </details>

    <h3 style="margin:22px 0 6px; font-size:1.02rem;">Paired Comparisons: Statistical vs. Practical Significance (2,000 Bootstrap Resamples)</h3>
    <p class="kpi-sub" style="margin:0 0 10px;">Negative <strong>Avg Diff (A − B)</strong> means Strategy A had lower objective/cost/ENS than Strategy B. Pre-registered practical threshold: <strong>≥ 25 BDT</strong> per 3-day episode.</p>
    {_build_paired_table_html(paired_df)}

    {block_boot_html}
    {solver_timing_html}
  </section>

  <!-- 4. Visual Trade-off & Gap vs Best -->
  <section class="card" id="tradeoff">
    <div class="sec-head">
      <div>
        <h2>Objective vs. Reliability Trade-off &amp; Score Distributions</h2>
        <p class="sec-desc">Click or press Enter on any chart to zoom full screen. Closer to the bottom-left means lower average total objective and less unmet critical load.</p>
      </div>
      <span class="ev-tag">Click Any Chart to Zoom</span>
    </div>
    <div class="img-grid">
      <figure role="button" tabindex="0" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}"><img src="{figs['pareto']}" alt="Total Objective vs Unmet Critical Energy Pareto" /><figcaption>Average total objective vs. unmet critical energy across all 7 strategies (bottom-left is best).</figcaption></figure>
      <figure role="button" tabindex="0" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}"><img src="{figs['regret']}" alt="Regret vs Hindsight Theoretical Best" /><figcaption>Extra total objective above the hindsight theoretical lower bound (0 = perfect).</figcaption></figure>
    </div>
    <figure role="button" tabindex="0" style="margin-top: 16px;" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}"><img src="{figs['dist']}" alt="Full Objective and Operating Cost Distributions" /><figcaption>Spread of total objective and adjusted operating cost across all {n_sc} unseen scenarios.</figcaption></figure>
  </section>

  <!-- 5. What-If Sensitivity Tests -->
  <section class="card" id="sensitivity">
    <div class="sec-head">
      <div>
        <h2>What-If Sensitivity Tests (Small 18-Run Sweeps)</h2>
        <p class="sec-desc">Varying outage frequency, diesel price (85–140 BDT/L), battery size (6–24 kWh), and critical penalty (3×) on a smaller paired subset (<code>N = {sens_24_n}</code> scenarios per sweep).</p>
      </div>
      <span class="ev-tag">Exploratory Sensitivity</span>
    </div>
    <div class="img-grid">
      <figure role="button" tabindex="0" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}"><img src="{figs['tornado']}" alt="What-If Sensitivity Chart" /><figcaption>Positive values show P3 below P1b on average total objective; negative values show P1b ahead (click to zoom).</figcaption></figure>
      <div>{_df_to_html_table(sens_df, list(sens_df.columns), sens_labels)}</div>
    </div>
    <div class="caveat-box">
      <strong>24 kWh Battery Sensitivity Qualification (Small Sample, Refuted at N = 54):</strong> At 24 kWh battery capacity, the original <code>N = 18</code> sweep showed <strong>{sens_24_val:+.2f} BDT</strong> — <strong>below the pre-registered 25 BDT practical threshold</strong> with no saved CI. <strong>Refuted at N = 54 in <a href="#addendum">v1.3 Exp C</a>:</strong> at 3× sample size with 95% CIs, P1b led P3 by <strong>+32.91 BDT</strong> (95% CI <code>[+8.63, +61.42]</code>).
    </div>
  </section>

  <!-- 6. Honest Failure Case -->
  <section class="card" id="failure">
    <div class="sec-head">
      <div>
        <h2>Where the Uncertainty-Aware Planner Lost (Full Transparency)</h2>
        <p class="sec-desc">Worst single scenario for P3 (<code>{html.escape(str(fail_meta['scenario_id']))}</code>): P3 finished <strong class="val-bad">{fail_meta['p3_minus_ref_bdt']:+.2f} BDT higher</strong> in total objective than <strong>{html.escape(fail_ref_friendly)}</strong>.</p>
      </div>
      <span class="ev-tag">Mandatory Failure Case</span>
    </div>
    <figure role="button" tabindex="0" onclick="openLightbox(this)" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this);}}"><img src="{figs['failure']}" alt="Uncertainty-Aware Planner Failure Case Timeline" /><figcaption>Side-by-side timeline of the worst single scenario for the Uncertainty-Aware Planner (click to zoom).</figcaption></figure>
    {fail_breakdown_html}
  </section>

  {v13_addendum_html}

  <!-- 7. Limits, Judge Q&A & Assumptions -->
  <section class="card" id="assumptions">
    <div class="sec-head">
      <div>
        <h2>Assumptions, Honest Limits &amp; Common Questions</h2>
        <p class="sec-desc">Every modeling choice is labeled to separate observed national data from engineering assumptions and synthetic scenario parameters.</p>
      </div>
      <span class="ev-tag">Transparency &amp; FAQ</span>
    </div>
    <div class="limits">
      <div class="limit-box">
        <strong class="val-good">What This Benchmark Shows</strong>
        <p class="kpi-sub" style="margin:6px 0 0;">Under Willans-line diesel idling ({gen_idle} L/h + {gen_slope} L/kWh), {gen_min_on}-hour minimum run time, and {batt_deg} BDT/kWh battery wear, P3 <strong>lost to tuned rule P1b by {p3_vs_p1b['mean_diff']:+.2f} BDT on average total objective</strong> (despite winning {p3_vs_p1b['pct_a_better']:.1f}% of individual runs), while decisively beating single-forecast P2 ({p3_vs_p2['mean_diff']:+.2f} BDT, Full CI ≥ 25 BDT).</p>
      </div>
      <div class="limit-box">
        <strong class="val-bad">What This Does NOT Claim</strong>
        <p class="kpi-sub" style="margin:6px 0 0;">GridForge does <strong>not</strong> predict real feeder outages, does <strong>not</strong> use measured shop blackout logs, does <strong>not</strong> evaluate equipment payback, and does <strong>not</strong> claim verified real-world savings for any business.</p>
      </div>
    </div>

    <h3 style="margin: 16px 0 9px; font-size: 1rem;">Quick Answers for Judges &amp; Reviewers</h3>
    <details><summary>Is the outage data real?</summary><p>The national Bangladesh grid-stress context (PGCB, UCI ID 1175) is real observed data (92,650 hours from 2015–2025). The individual shop outage traces are synthetic scenarios conditioned on those stress levels and tested across low, medium, and high severity.</p></details>
    <details><summary>Why did you update the physics in v1.1?</summary><p>During our own self-audit of v1.0, we caught an unrealistic shortcut: zero idling fuel let smart planners leave the diesel generator running at 0 kW for 20+ hours to avoid restart fees. In v1.1 we added a real Willans-line idling burn ({gen_idle} L/h), a binding {gen_min_on}-hour minimum run time, and realistic LFP battery wear ({batt_deg} BDT/kWh) — and published the honest new results even though the simple rule became harder to beat.</p></details>
    <details><summary>Is the comparison fair and original?</summary><p>GridForge does not claim to invent stochastic MPC. Its contribution is benchmarking rigor: identical physics simulator, identical causal <code>ForecastModel</code> for P2 and P3, identical {n_sc} held-out scenarios, pre-registered thresholds, block-aware CIs, and mandatory failure-case reporting.</p></details>
    <details><summary>Why are real-world savings still unverified?</summary><p>Because tariffs (13 BDT/kWh) and diesel price (105 BDT/L) are illustrative placeholders, site outages are synthetic, and resolution is hourly. Real-world validation requires collecting anonymized 15-minute meter and outage records from a volunteer shop in Bangladesh.</p></details>

    <div class="controls" style="margin-top: 18px;">
      <span class="ctrl-label">Filter Model Parameters:</span>
      <div class="toggle-group" id="catFilters">
        <button type="button" class="pill-btn active" onclick="filterAssumptions('all', this)">All</button>
        <button type="button" class="pill-btn" onclick="filterAssumptions('engineering_assumption', this)">Engineering Assumptions</button>
        <button type="button" class="pill-btn" onclick="filterAssumptions('scenario_parameter', this)">Scenario Parameters</button>
        <button type="button" class="pill-btn" onclick="filterAssumptions('derived_feature', this)">Derived from Data</button>
      </div>
    </div>
    <div class="table-wrap">
      <table id="assumptionsTable">
        <thead><tr><th>Setting</th><th>Value &amp; Unit</th><th>Evidence Type</th><th>Why This Value Was Chosen</th></tr></thead>
        <tbody>{_build_assumptions_rows(base_cfg)}</tbody>
      </table>
    </div>
  </section>
</main>

<footer>
  <strong>GridForge</strong> · MIT Open-Source Benchmark · Run <code>run_{html.escape(meta['config_sha256'][:8])}</code> · Commit <code>{html.escape(str(meta['git_commit']))}</code> · Held-Out Window: <code>2024-07-01</code> to <code>2025-06-17</code> (PGCB UCI ID 1175)<br />
  <a href="{GITHUB_URL}" target="_blank" rel="noopener">GitHub Repo</a> · <a href="{REPORT_URL}" target="_blank" rel="noopener">FINAL_REPORT.md</a> · <a href="{PREREG_URL}" target="_blank" rel="noopener">PREREGISTRATION.md</a> · <a href="{SOURCES_URL}" target="_blank" rel="noopener">Price Sources</a> · <a href="{PREREG_V13_URL}" target="_blank" rel="noopener">v1.3 Addendum</a> · <a href="{UCI_URL}" target="_blank" rel="noopener">PGCB Dataset</a>
</footer>

<button type="button" id="backToTopBtn" class="back-to-top" onclick="window.scrollTo({{top:0, behavior:'smooth'}})" aria-label="Back to top">↑ Top</button>

<div id="chartTooltip" class="tooltip" role="tooltip"></div>
<div id="lightbox" class="lightbox" onclick="closeLightbox()" role="dialog" aria-modal="true" aria-label="Zoomed chart preview">
  <button type="button" class="lightbox-close" onclick="closeLightbox()" aria-label="Close zoomed chart">× Close</button>
  <img id="lightboxImg" src="" alt="Zoomed chart" onclick="event.stopPropagation()" />
</div>

<script>
const TIMELINES = {timelines_json};
const FAMILIES = {family_json};
const STRATEGIES = {strat_map_js};
const SUMMARY_CSV = {summary_csv_json};
const BASELINE_NAME = {baseline_name_json};

let activePolicy = 'P3_stoch_mpc';
let compareMode = false;
const visibleSeries = {{ outage: true, total: true, grid: true, gen: true, unmet: true, soc: true }};

function stratName(id) {{
  return (STRATEGIES[id] && STRATEGIES[id].name) ? STRATEGIES[id].name : id;
}}
function stratCode(id) {{
  return (STRATEGIES[id] && STRATEGIES[id].code) ? STRATEGIES[id].code : id;
}}

function toggleTheme() {{
  const root = document.documentElement;
  const next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
  root.setAttribute('data-theme', next);
  document.getElementById('themeBtn').textContent = next === 'light' ? '☾ Dark' : '☀ Light';
  renderTimeline();
}}

function downloadSummaryCsv() {{
  const blob = new Blob([SUMMARY_CSV], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'gridforge_summary_metrics.csv';
  a.click();
  URL.revokeObjectURL(url);
}}

function openLightbox(figEl) {{
  const img = figEl.querySelector('img');
  document.getElementById('lightboxImg').src = img.src;
  document.getElementById('lightbox').classList.add('open');
}}
function closeLightbox() {{
  document.getElementById('lightbox').classList.remove('open');
}}
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeLightbox(); }});

function filterAssumptions(cat, btn) {{
  document.querySelectorAll('#catFilters .pill-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('#assumptionsTable tbody tr').forEach(tr => {{
    tr.style.display = (cat === 'all' || tr.dataset.cat === cat) ? '' : 'none';
  }});
}}

function toggleSeries(key) {{
  visibleSeries[key] = !visibleSeries[key];
  const el = document.querySelector(`.legend-item[data-series="${{key}}"]`);
  if (el) el.classList.toggle('off', !visibleSeries[key]);
  renderTimeline();
}}

function selectPolicy(name) {{
  activePolicy = name;
  if (compareMode) {{
    compareMode = false;
    updateCompareBtn();
  }}
  renderTimeline();
}}

function updateCompareBtn() {{
  const btn = document.getElementById('compareToggleBtn');
  btn.classList.toggle('compare-active', compareMode);
  btn.textContent = compareMode
    ? '✓ Comparing Side-by-Side (P1b vs. P3) — Click for Single View'
    : '⇄ Compare: Tuned Rule (P1b) vs. Uncertainty-Aware Planner (P3)';
}}

function toggleCompare() {{
  compareMode = !compareMode;
  updateCompareBtn();
  renderTimeline();
}}

function openFailureComparison() {{
  document.getElementById('scenarioSelect').value = 'p3_failure_case';
  compareMode = true;
  updateCompareBtn();
  renderTimeline();
  const target = document.getElementById('explorer');
  if (target) {{
    target.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
  }}
}}

function resetExplorer() {{
  document.getElementById('scenarioSelect').value = 'example_high_stress';
  activePolicy = 'P3_stoch_mpc';
  compareMode = false;
  updateCompareBtn();
  Object.keys(visibleSeries).forEach(k => {{
    visibleSeries[k] = true;
    const el = document.querySelector(`.legend-item[data-series="${{k}}"]`);
    if (el) el.classList.remove('off');
  }});
  hideTip();
  renderTimeline();
}}

function computePreOutageSocs(sc, p) {{
  const out = [];
  for (let t = 0; t < sc.grid_available.length; t++) {{
    if (!sc.grid_available[t] && (t === 0 || sc.grid_available[t - 1])) {{
      const day = Math.floor(t / 24) + 1;
      const hod = String(sc.hour_of_day[t]).padStart(2, '0') + ':00';
      const soc = t === 0 ? {init_soc_pct}.0 : p.soc_end_pct[t - 1];
      out.push(`D${{day}} ${{hod}} → ${{soc.toFixed(0)}}%`);
    }}
  }}
  return out;
}}

function drawSvgInto(svgEl, sc, policyName, p, maxPowOverride) {{
  const T = sc.grid_available.length;
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const gridColor = isLight ? '#e2e8f0' : 'rgba(148,163,184,0.18)';
  const axisText = isLight ? '#475569' : '#cbd5e1';
  const titleText = isLight ? '#0f172a' : '#f1f5f9';
  const gridCol = isLight ? '#0284c7' : '#38bdf8';
  const genCol = isLight ? '#d97706' : '#fbbf24';
  const socCol = isLight ? '#0f766e' : '#2dd4bf';
  const loadCol = isLight ? '#64748b' : '#cbd5e1';
  const hatchId = `outageHatch_${{svgEl.id || 'main'}}`;

  const W = 1000, padL = 58, padR = 26;
  const plotW = W - padL - padR;
  const topY0 = 28, topH = 186;
  const botY0 = 252, botH = 106;

  const xOf = i => padL + (i / T) * plotW;
  const maxPow = maxPowOverride || Math.max(8, Math.ceil(Math.max(...sc.total_load_kw, ...p.grid_import_kw) + 1));
  const yPow = v => topY0 + topH - (Math.min(Math.max(v, 0), maxPow) / maxPow) * topH;
  const ySoc = v => botY0 + botH - (Math.min(Math.max(v, 0), 100) / 100) * botH;

  let parts = [];
  parts.push(`<defs><pattern id="${{hatchId}}" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="${{isLight ? 'rgba(220,38,38,0.09)' : 'rgba(248,113,113,0.16)'}}" /><line x1="0" y1="0" x2="0" y2="8" stroke="${{isLight ? 'rgba(185,28,28,0.34)' : 'rgba(252,165,165,0.38)'}}" stroke-width="2" /></pattern></defs>`);
  parts.push(`<text x="${{padL}}" y="18" fill="${{titleText}}" font-size="12" font-weight="700">Power Supply &amp; Shop Demand (kW)</text>`);
  parts.push(`<text x="${{padL}}" y="242" fill="${{titleText}}" font-size="12" font-weight="700">Battery State of Charge (%)</text>`);

  if (visibleSeries.outage) {{
    for (let i = 0; i < T; i++) {{
      if (!sc.grid_available[i]) {{
        const x = xOf(i), w = plotW / T;
        parts.push(`<rect x="${{x}}" y="${{topY0}}" width="${{w}}" height="${{topH}}" fill="url(#${{hatchId}})" />`);
        parts.push(`<rect x="${{x}}" y="${{botY0}}" width="${{w}}" height="${{botH}}" fill="url(#${{hatchId}})" />`);
      }}
    }}
  }}
  for (let g = 0; g <= maxPow; g += 2) {{
    const y = yPow(g);
    parts.push(`<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="${{gridColor}}" />`);
    parts.push(`<text x="${{padL - 8}}" y="${{y + 4}}" fill="${{axisText}}" font-size="11" text-anchor="end">${{g}} kW</text>`);
  }}
  for (const s of [0, 20, 50, 90, 100]) {{
    const y = ySoc(s);
    const dash = (s === 20 || s === 90) ? 'stroke-dasharray="4,3"' : '';
    const col = (s === 20) ? 'rgba(220,38,38,0.65)' : (s === 90 ? 'rgba(5,150,105,0.65)' : gridColor);
    parts.push(`<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="${{col}}" ${{dash}} />`);
    parts.push(`<text x="${{padL - 8}}" y="${{y + 4}}" fill="${{axisText}}" font-size="11" text-anchor="end">${{s}}%</text>`);
  }}

  const stepPath = (arr, yFn) => {{
    let d = '';
    for (let i = 0; i < T; i++) {{
      const x1 = xOf(i), x2 = xOf(i + 1), y = yFn(arr[i]);
      d += (i === 0 ? `M ${{x1}} ${{y}}` : ` L ${{x1}} ${{y}}`) + ` L ${{x2}} ${{y}}`;
    }}
    return d;
  }};

  if (visibleSeries.total) {{
    parts.push(`<path d="${{stepPath(sc.total_load_kw, yPow)}}" fill="none" stroke="${{loadCol}}" stroke-width="1.5" stroke-dasharray="3,3" />`);
  }}
  if (visibleSeries.grid) {{
    parts.push(`<path d="${{stepPath(p.grid_import_kw, yPow)}}" fill="none" stroke="${{gridCol}}" stroke-width="2.2" />`);
  }}
  if (visibleSeries.gen) {{
    parts.push(`<path d="${{stepPath(p.gen_power_kw, yPow)}}" fill="none" stroke="${{genCol}}" stroke-width="2.6" stroke-dasharray="9,3" />`);
  }}
  if (visibleSeries.unmet) {{
    for (let i = 0; i < T; i++) {{
      const u = p.unserved_crit_kwh[i] + p.unserved_nc_kwh[i];
      if (u > 1e-6) {{
        const y = yPow(u);
        parts.push(`<rect x="${{xOf(i) + 1}}" y="${{y}}" width="${{Math.max(2, plotW / T - 2)}}" height="${{yPow(0) - y}}" fill="rgba(220,38,38,0.88)" stroke="#7f1d1d" stroke-width="0.6" />`);
      }}
    }}
  }}

  if (visibleSeries.soc) {{
    const socPts = p.soc_end_pct.map((v, i) => `${{xOf(i + 0.5)}},${{ySoc(v)}}`).join(' ');
    const areaPts = `${{xOf(0.5)}},${{ySoc(0)}} ${{socPts}} ${{xOf(T - 0.5)}},${{ySoc(0)}}`;
    parts.push(`<polygon points="${{areaPts}}" fill="${{isLight ? 'rgba(15,118,110,0.12)' : 'rgba(45,212,191,0.18)'}}" />`);
    parts.push(`<polyline points="${{socPts}}" fill="none" stroke="${{socCol}}" stroke-width="2.6" />`);
    for (let i = 0; i < T; i += 6) {{
      parts.push(`<circle cx="${{xOf(i + 0.5)}}" cy="${{ySoc(p.soc_end_pct[i])}}" r="3.1" fill="${{socCol}}" stroke="${{isLight ? '#ffffff' : '#0f172a'}}" stroke-width="1" />`);
    }}
  }}

  for (let i = 0; i <= T; i += 12) {{
    const dayLbl = i === 0 ? 'Start (0h)' : (i === 24 ? 'Day 2 (24h)' : (i === 48 ? 'Day 3 (48h)' : (i === 72 ? 'End (72h)' : `${{i}}h`)));
    parts.push(`<text x="${{xOf(i)}}" y="378" fill="${{axisText}}" font-size="11" text-anchor="middle">${{dayLbl}}</text>`);
  }}
  parts.push(`<line class="hover-line" x1="-10" y1="${{topY0}}" x2="-10" y2="${{botY0 + botH}}" stroke="${{gridCol}}" stroke-width="1.5" stroke-dasharray="3,2" style="display:none;" />`);
  svgEl.innerHTML = parts.join('');

  const bindHover = (clientX, clientY) => {{
    const rect = svgEl.getBoundingClientRect();
    const relX = ((clientX - rect.left) / rect.width) * W;
    const idx = Math.floor(((relX - padL) / plotW) * T);
    if (idx < 0 || idx >= T) {{ hideTip(); return; }}
    showTipAtHour(sc, idx, clientX, clientY, compareMode ? [BASELINE_NAME, 'P3_stoch_mpc'] : [policyName]);
    const activeSvgs = compareMode
      ? [document.getElementById('compareSvgLeft'), document.getElementById('compareSvgRight')]
      : [svgEl];
    const cx = xOf(idx + 0.5);
    activeSvgs.forEach(el => {{
      const ln = el.querySelector('.hover-line');
      if (ln) {{ ln.setAttribute('x1', cx); ln.setAttribute('x2', cx); ln.style.display = 'block'; }}
    }});
  }};

  svgEl.onmousemove = evt => bindHover(evt.clientX, evt.clientY);
  svgEl.onmouseleave = hideTip;
  svgEl.ontouchstart = evt => {{ if (evt.touches.length) bindHover(evt.touches[0].clientX, evt.touches[0].clientY); }};
  svgEl.ontouchmove = evt => {{ if (evt.touches.length) bindHover(evt.touches[0].clientX, evt.touches[0].clientY); }};
  svgEl.ontouchend = hideTip;
}}

function showTipAtHour(sc, idx, clientX, clientY, policyNames) {{
  const tip = document.getElementById('chartTooltip');
  const dayNum = Math.floor(idx / 24) + 1;
  const hod = String(sc.hour_of_day[idx]).padStart(2, '0') + ':00';
  const status = sc.grid_available[idx] ? '<span style="color:#34d399">GRID ON</span>' : '<span style="color:#f87171">GRID OUTAGE</span>';
  let body = `<div class="tooltip-title">Day ${{dayNum}}, ${{hod}} · ${{status}} · Load ${{sc.total_load_kw[idx].toFixed(2)}} kW</div>`;
  policyNames.forEach(pn => {{
    const pd = sc.policies[pn];
    if (!pd) return;
    const unmet = pd.unserved_crit_kwh[idx] + pd.unserved_nc_kwh[idx];
    if (policyNames.length > 1) {{
      body += `<div style="font-weight:700; color:#bae6fd; margin-top:4px; font-size:0.75rem;">${{stratCode(pn)}}</div>`;
    }}
    body += `
      <div class="tooltip-row"><span>Grid / Diesel:</span><strong><span style="color:#38bdf8">${{pd.grid_import_kw[idx].toFixed(2)}}</span> / <span style="color:#fbbf24">${{pd.gen_power_kw[idx].toFixed(2)}} kW</span></strong></div>
      <div class="tooltip-row"><span>Battery SOC:</span><strong style="color:#34d399">${{pd.soc_end_pct[idx].toFixed(1)}}%</strong></div>
      <div class="tooltip-row"><span>Unmet Load:</span><strong style="color:${{unmet > 0 ? '#f87171' : '#94a3b8'}}">${{unmet.toFixed(3)}} kWh</strong></div>
    `;
  }});
  tip.innerHTML = body;
  tip.style.display = 'block';
  const leftPx = Math.min(window.innerWidth - 260, Math.max(10, clientX + 14));
  const topPx = Math.min(window.innerHeight - 210, Math.max(12, clientY - 12));
  tip.style.left = leftPx + 'px';
  tip.style.top = topPx + 'px';
}}

function hideTip() {{
  document.getElementById('chartTooltip').style.display = 'none';
  document.querySelectorAll('.hover-line').forEach(ln => {{ ln.style.display = 'none'; }});
}}

function renderTimeline() {{
  const scKey = document.getElementById('scenarioSelect').value;
  const sc = TIMELINES[scKey];
  if (!sc.policies[activePolicy]) activePolicy = Object.keys(sc.policies)[0];
  const outageHrs = sc.grid_available.filter(v => !v).length;

  const singleWrap = document.getElementById('singleChartWrap');
  const compareWrap = document.getElementById('compareChartWrap');
  const winnerBanner = document.getElementById('compareWinnerBanner');
  const strip = document.getElementById('outageMetricsStrip');

  if (compareMode && sc.policies[BASELINE_NAME] && sc.policies['P3_stoch_mpc']) {{
    singleWrap.style.display = 'none';
    compareWrap.style.display = 'grid';
    const pL = sc.policies[BASELINE_NAME];
    const pR = sc.policies['P3_stoch_mpc'];
    const sharedMax = Math.max(8, Math.ceil(Math.max(...sc.total_load_kw, ...pL.grid_import_kw, ...pR.grid_import_kw) + 1));
    drawSvgInto(document.getElementById('compareSvgLeft'), sc, BASELINE_NAME, pL, sharedMax);
    drawSvgInto(document.getElementById('compareSvgRight'), sc, 'P3_stoch_mpc', pR, sharedMax);

    const diff = pR.total_objective_bdt - pL.total_objective_bdt;
    const critDiff = pR.critical_ens_kwh - pL.critical_ens_kwh;
    const startsDiff = pR.gen_starts - pL.gen_starts;
    const hrsDiff = pR.gen_runtime_hours - pL.gen_runtime_hours;
    const p3Won = diff < -1e-6;
    const p1bWon = diff > 1e-6;
    const winLabel = p3Won
      ? `Winner on this scenario: Uncertainty-Aware Planner (P3) saves ${{(-diff).toFixed(1)}} BDT`
      : (p1bWon ? `Winner on this scenario: Tuned Threshold Rule (P1b) saves ${{diff.toFixed(1)}} BDT` : 'Tie on total objective');
    winnerBanner.className = 'winner-banner ' + (p3Won ? 'p3' : (p1bWon ? 'p1b' : ''));
    winnerBanner.style.display = 'flex';
    winnerBanner.innerHTML =
      `<strong>${{winLabel}}</strong>` +
      `<span>Objective Δ (P3 − P1b): <strong>${{diff >= 0 ? '+' : ''}}${{diff.toFixed(1)}} BDT</strong> · ` +
      `Critical ENS Δ: <strong>${{critDiff >= 0 ? '+' : ''}}${{critDiff.toFixed(3)}} kWh</strong> · ` +
      `Gen Δ: <strong>${{startsDiff >= 0 ? '+' : ''}}${{startsDiff}} starts, ${{hrsDiff >= 0 ? '+' : ''}}${{hrsDiff}}h</strong></span>`;

    const socL = computePreOutageSocs(sc, pL).slice(0, 6).map(s => `<span class="soc-chip">${{s}}</span>`).join('');
    const socR = computePreOutageSocs(sc, pR).slice(0, 6).map(s => `<span class="soc-chip">${{s}}</span>`).join('');
    document.getElementById('compareHeadLeft').innerHTML =
      `<strong>${{stratName(BASELINE_NAME)}}</strong><span><strong>${{pL.total_objective_bdt.toFixed(0)}} BDT</strong> · ${{pL.gen_starts}} starts · ${{pL.gen_runtime_hours}}h · ${{pL.critical_ens_kwh.toFixed(3)}} kWh crit</span>`;
    document.getElementById('compareHeadRight').innerHTML =
      `<strong>${{stratName('P3_stoch_mpc')}}</strong><span><strong>${{pR.total_objective_bdt.toFixed(0)}} BDT</strong> · ${{pR.gen_starts}} starts · ${{pR.gen_runtime_hours}}h · ${{pR.critical_ens_kwh.toFixed(3)}} kWh crit</span>`;
    strip.innerHTML =
      `<span><strong>${{outageHrs}}h outages / 72h</strong></span>` +
      `<span><strong>P1b SOC before outages:</strong> ${{socL || 'None'}}</span>` +
      `<span><strong>P3 SOC before outages:</strong> ${{socR || 'None'}}</span>`;
  }} else {{
    compareWrap.style.display = 'none';
    winnerBanner.style.display = 'none';
    singleWrap.style.display = 'block';
    const p = sc.policies[activePolicy];
    drawSvgInto(document.getElementById('timelineSvg'), sc, activePolicy, p, null);
    const socList = computePreOutageSocs(sc, p);
    const socHtml = socList.length
      ? socList.map(s => `<span class="soc-chip">${{s}}</span>`).join('')
      : '<span class="soc-chip">No outage in this scenario</span>';
    strip.innerHTML =
      `<span><strong>${{stratName(activePolicy)}}</strong> · Total Objective: <strong>${{p.total_objective_bdt.toFixed(0)}} BDT</strong> · Gen: <strong>${{p.gen_starts}} starts · ${{p.gen_runtime_hours}}h · ${{p.fuel_litres.toFixed(2)}} L</strong> · ${{outageHrs}}h outages / 72h</span>` +
      `<span><strong>Battery charge right before each outage:</strong> ${{socHtml}}</span>`;
  }}

  const cards = Object.entries(sc.policies).map(([name, d]) => {{
    const isAct = (!compareMode && name === activePolicy) || (compareMode && (name === BASELINE_NAME || name === 'P3_stoch_mpc'));
    const info = STRATEGIES[name] || {{ name, code: name, color: '#64748b' }};
    const badgeCls = name === 'P4_oracle' ? 'badge-bound' : (name === 'P3_stoch_mpc' ? 'badge-accent' : 'badge-neutral');
    const stateTxt = compareMode
      ? ((name === BASELINE_NAME || name === 'P3_stoch_mpc') ? '● In Compare View (click for solo)' : 'Click to inspect solo')
      : (name === activePolicy ? '● Currently Viewing' : 'Click to view');
    return `<div class="pol-card ${{isAct ? 'active' : ''}}" role="button" tabindex="0" aria-pressed="${{isAct}}" onclick="selectPolicy('${{name}}')" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();selectPolicy('${{name}}');}}">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
        <strong style="font-size:0.83rem;">${{info.name}}</strong>
        <span class='badge ${{badgeCls}}'>${{info.code}}</span>
      </div>
      <div class="big">${{d.total_objective_bdt.toFixed(0)}} BDT</div>
      <div class="kpi-sub">Gen: ${{d.gen_starts}} starts · ${{d.gen_runtime_hours}}h · Unmet Crit: ${{d.critical_ens_kwh.toFixed(3)}} kWh</div>
      <div class="pol-state">${{stateTxt}}</div>
    </div>`;
  }}).join('');
  document.getElementById('policyCompareCards').innerHTML = cards;
}}

function renderFamilies() {{
  const grid = document.getElementById('familyGrid');
  const polOrder = [
    [BASELINE_NAME, 'Tuned Rule (P1b)', '#d97706'],
    ['P2_det_mpc', '1-Forecast (P2)', '#0284c7'],
    ['P3_stoch_mpc', 'Uncertainty-Aware (P3)', '#059669'],
    ['P4_oracle', 'P4 Floor (LB)', '#4f46e5'],
  ];
  grid.innerHTML = FAMILIES.map(f => {{
    const vals = polOrder.filter(([k]) => f.policies[k]).map(([k]) => f.policies[k].mean_obj);
    const maxV = Math.max(...vals);
    const minV = Math.min(...vals);
    const span = Math.max(1, maxV - minV * 0.85);
    const bars = polOrder.filter(([pk]) => f.policies[pk]).map(([pk, lbl, col]) => {{
      const v = f.policies[pk].mean_obj;
      const pct = Math.max(14, Math.min(100, ((v - minV * 0.85) / span) * 100));
      return `<div class="bar-row">
        <span style="color:var(--muted); font-weight:500;">${{lbl}}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%; background:${{col}};"></div></div>
        <span class="num" style="text-align:right; font-weight:700;">${{v.toFixed(0)}}</span>
      </div>`;
    }}).join('');
    const baseObj = f.policies[BASELINE_NAME] ? f.policies[BASELINE_NAME].mean_obj : f.policies.P3_stoch_mpc.mean_obj;
    const diff = baseObj - f.policies.P3_stoch_mpc.mean_obj;
    const diffBadge = diff >= 0 ? 'badge-good' : 'badge-warn';
    const diffText = diff >= 0 ? `P3 lower by ${{diff.toFixed(0)}} BDT` : `P1b lower by ${{(-diff).toFixed(0)}} BDT`;
    return `<div class="fam-card">
      <div class="fam-title">
        <span>${{f.label}}</span>
        <span class="badge ${{diffBadge}}">${{diffText}}</span>
      </div>
      <div class="fam-desc">${{f.desc}} (Avg outages: <strong>${{f.mean_outage_hours}}h</strong> / 72h)</div>
      ${{bars}}
    </div>`;
  }}).join('');
}}

renderTimeline();
renderFamilies();
window.addEventListener('scroll', () => {{
  const btn = document.getElementById('backToTopBtn');
  if (btn) btn.classList.toggle('show', window.scrollY > 500);
}}, {{ passive: true }});
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_doc, encoding="utf-8")
    return out_html


def main() -> None:
    if len(sys.argv) > 1:
        run_dir = Path(sys.argv[1])
    else:
        run_dir = _latest_run_dir()
    out_path = build_dashboard(run_dir, REPO_ROOT / "reports" / "index.html")
    print(f"Built offline dashboard from {run_dir} -> {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
