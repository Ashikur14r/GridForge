"""Accessible HTML table and strategy card builders for the GridForge dashboard."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from gridforge.config import load_yaml_config

PRACTICAL_THRESHOLD_BDT = 25.0
SOLVER_TIME_LIMIT_MS = 2000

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
    "long_persistent_outages": (
        "Long Persistent Outages",
        "Extended multi-hour outages (~5–6 h avg).",
    ),
    "repeated_outages_short_recovery": (
        "Stop-and-Go Outages",
        "Repeated cuts with very short grid recovery.",
    ),
    "high_demand": ("High Shop Demand", "25% heavier customer/cooling load all day."),
    "forecast_error_demand_spikes": (
        "Surprise Demand Spikes",
        "Sudden 35–65% spikes during shop hours.",
    ),
    "combined_high_stress_high_demand": (
        "Worst-Case Combo",
        "Heavy grid stress + 25% higher shop demand.",
    ),
}

_ACRONYM_MAP = {
    "Kw": "kW",
    "Kwh": "kWh",
    "Bdt": "BDT",
    "Soc": "SOC",
    "Pct": "%",
    "Lfp": "LFP",
    "Milp": "MILP",
    "P95": "P95",
    "Ens": "ENS",
    "Mpc": "MPC",
    "Cvar": "CVaR",
    "Pgcb": "PGCB",
    "Bpdb": "BPDB",
    "Berc": "BERC",
    "Bpc": "BPC",
    "Vat": "VAT",
    "Dc": "DC",
    "Ac": "AC",
    "Ev": "EV",
    "Ar1": "AR(1)",
    "P1b": "P1b",
    "P1c": "P1c",
}


def humanize_key(raw: str) -> str:
    """Turn snake_case config keys into readable labels while preserving SI/domain casing."""
    tokens = raw.replace("_", " ").title().split()
    out = [_ACRONYM_MAP.get(tok, tok) for tok in tokens]
    return " ".join(out)


def strategy_meta(policy_id: str) -> dict[str, str]:
    """Map internal policy IDs to clear, plain-English names, short badges, and descriptions."""
    if policy_id == "P1_fixed_25":
        return {
            "name": "Basic Fixed Rule (25%)",
            "code": "P1",
            "desc": "Untuned baseline: starts the diesel generator only when the battery drops to 25%.",
            "color": "#64748b",
            "dot_cls": "strat-dot-p1",
            "tag": "Baseline",
        }
    if policy_id.startswith("P1b_"):
        m = re.search(r"(\d+)$", policy_id)
        pct = m.group(1) if m else "30"
        return {
            "name": f"Tuned Threshold Rule ({pct}%)",
            "code": "P1b",
            "desc": f"Best simple rule: starts diesel at {pct}% battery and recharges to 90% whenever the grid is back.",
            "color": "#b45309",
            "dot_cls": "strat-dot-p1b",
            "tag": "Practical Default",
        }
    if policy_id == "P1c_time_aware":
        return {
            "name": "Evening-Reserve Rule",
            "code": "P1c",
            "desc": "Keeps extra battery reserve (starts diesel at 50%) during 1 PM–10 PM peak business hours.",
            "color": "#c2410c",
            "dot_cls": "strat-dot-p1c",
            "tag": "Time-Aware Rule",
        }
    if policy_id == "P2_det_mpc":
        return {
            "name": "Single-Forecast Planner",
            "code": "P2",
            "desc": "Plans 12 hours ahead using one best-guess forecast of shop demand and grid uptime.",
            "color": "#0369a1",
            "dot_cls": "strat-dot-p2",
            "tag": "Deterministic MPC",
        }
    if policy_id == "P3_stoch_mpc":
        return {
            "name": "Uncertainty-Aware Planner",
            "code": "P3",
            "desc": "Plans 12 hours ahead across 6 possible outage futures to hedge against sudden outages.",
            "color": "#047857",
            "dot_cls": "strat-dot-p3",
            "tag": "Research Arm · Stochastic MPC",
        }
    if policy_id == "P3_misspec_low":
        return {
            "name": "Stress-Tested Planner (Wrong Beliefs)",
            "code": "P3-Mis",
            "desc": "Tests how the Uncertainty-Aware Planner holds up when its outage-risk model underestimates cuts.",
            "color": "#0f766e",
            "dot_cls": "strat-dot-p3m",
            "tag": "Robustness Test",
        }
    if policy_id == "P4_oracle":
        return {
            "name": "Hindsight Theoretical Best",
            "code": "P4 · Lower Bound",
            "desc": "Knows the exact future in advance — impossible in real life, shown only as the theoretical floor.",
            "color": "#4338ca",
            "dot_cls": "strat-dot-p4",
            "tag": "Lower Bound Only",
        }
    return {
        "name": policy_id,
        "code": policy_id,
        "desc": "Simulated backup-power dispatch strategy.",
        "color": "#334155",
        "dot_cls": "strat-dot-default",
        "tag": "Strategy",
    }


def _wrap_table(table_html: str, region_label: str, *, show_hint: bool = True) -> str:
    hint = (
        "<div class='scroll-hint' aria-hidden='true'>"
        "← Scroll / swipe table horizontally to view all columns →</div>"
        if show_hint
        else ""
    )
    return (
        f"{hint}<div class='table-wrap' tabindex='0' role='region' "
        f"aria-label='{html.escape(region_label)}'>{table_html}</div>"
    )


DISPLAY_RATIONALE_OVERRIDES: dict[tuple[str, str], str] = {
    (
        "simulation",
        "time_step_hours",
    ): "Hourly simulation time step used across all policies in the benchmark.",
    (
        "battery",
        "degradation_cost_bdt_per_kwh",
    ): (
        "LiFePO4 throughput wear proxy anchored to Bangladesh retail pricing "
        "(~225,000 BDT for a 12 kWh pack over 3,000 cycles at 80% DoD = 19.2 kWh "
        "charge+discharge per cycle -> 3.91 BDT/kWh, rounded to 4.0 BDT/kWh; "
        "see PRICE_AND_EQUIPMENT_SOURCES.md)."
    ),
    (
        "battery",
        "throughput_definition",
    ): "Counts charge plus discharge kWh consistently across all policies.",
    (
        "generator",
        "allow_gen_battery_charging",
    ): (
        "Surplus generator capacity may charge the battery within inverter limits; "
        "any remaining surplus is explicitly recorded as curtailed_kw."
    ),
    (
        "terminal_soc",
        "rule",
    ): (
        "Shortfall below starting SOC is valued at grid_tariff / eta_ch and surplus "
        "is credited at grid_tariff * eta_dis, reported separately."
    ),
    (
        "policies_provisional",
        "p1_gen_start_soc_fraction",
    ): "Untuned baseline generator-start SOC threshold (25%) for policy P1.",
    (
        "policies_provisional",
        "p1b_gen_start_soc_fraction",
    ): (
        "Validation-tuned threshold (30%) selected strictly on the chronological "
        "validation split; never tuned on held-out test scenarios."
    ),
}


def build_assumptions_rows(base_cfg: dict[str, Any]) -> str:
    rows = []
    for section, content in base_cfg.items():
        if not isinstance(content, dict):
            continue
        sec_label = humanize_key(section)
        for pname, meta in content.items():
            if not isinstance(meta, dict) or "value" not in meta:
                continue
            cat = str(meta.get("category", ""))
            cat_label = CATEGORY_LABELS.get(cat, humanize_key(cat))
            friendly_param = f"{sec_label} — {humanize_key(pname)}"
            rationale = DISPLAY_RATIONALE_OVERRIDES.get(
                (section, pname), str(meta.get("source_or_rationale", ""))
            )
            rows.append(
                f"<tr data-cat='{html.escape(cat)}'>"
                f"<td><strong>{html.escape(friendly_param)}</strong>"
                f"<div class='sub-code'>{html.escape(section)}.{html.escape(pname)}</div></td>"
                f"<td class='num'><strong>{html.escape(str(meta['value']))}</strong> "
                f"<span class='unit'>{html.escape(str(meta.get('unit', '')))}</span></td>"
                f"<td><span class='badge badge-{html.escape(cat)}'>{html.escape(cat_label)}</span></td>"
                f"<td class='wrap'>{html.escape(rationale)}</td>"
                "</tr>"
            )
    return "\n".join(rows)


def _format_strategy_cell(policy_id: str) -> tuple[str, str]:
    info = strategy_meta(policy_id)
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


def df_to_html_table(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    col_labels: dict[str, str] | None = None,
    map_strategy_cols: set[str] | None = None,
    map_metric_col: str | None = None,
    caption: str = "Benchmark results table",
) -> str:
    cols = columns or list(df.columns)
    labels = col_labels or {}
    strat_cols = map_strategy_cols or set()
    thead = "".join(f"<th scope='col'>{html.escape(labels.get(c, c))}</th>" for c in cols)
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
    table_html = (
        f"<table><caption class='sr-only'>{html.escape(caption)}</caption>"
        f"<thead><tr>{thead}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"
    )
    return _wrap_table(table_html, caption)


def build_paired_table_html(paired_df: pd.DataFrame) -> str:
    """Paired comparisons with point-estimate and interval threshold labels."""
    df = paired_df.copy()
    pract_vals: list[str] = []
    for _, row in df.iterrows():
        metric = str(row["metric"])
        if metric.endswith("_bdt"):
            mean = float(row["mean_diff"])
            lo = min(abs(float(row["ci_low_95"])), abs(float(row["ci_high_95"])))
            same_sign = float(row["ci_low_95"]) * float(row["ci_high_95"]) > 0
            if same_sign and lo >= PRACTICAL_THRESHOLD_BDT:
                label = "Full CI ≥ 25 BDT"
            elif abs(mean) >= PRACTICAL_THRESHOLD_BDT:
                label = "Mean ≥ 25 (CI straddles)"
            else:
                label = "Below 25 BDT"
            pract_vals.append(label)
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
        "practical_sig": "25 BDT Threshold",
    }
    return df_to_html_table(
        df,
        columns=cols,
        col_labels=labels,
        map_strategy_cols={"policy_a", "policy_b"},
        map_metric_col="metric",
        caption="Paired bootstrap comparisons of strategies on held-out scenarios",
    )


def build_block_bootstrap_html(run_dir: Path) -> str:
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
        if same_sign and lo >= threshold:
            pr_txt = "Full CI ≥ 25 BDT"
        elif abs(md) >= threshold:
            pr_txt = "Mean ≥ 25 (CI straddles)"
        else:
            pr_txt = "Below 25 BDT"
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
    table_html = (
        "<table><caption class='sr-only'>Block-aware cluster bootstrap confidence intervals</caption>"
        "<thead><tr>"
        "<th scope='col'>Strategy A</th><th scope='col'>Strategy B</th>"
        "<th scope='col'>Metric</th><th scope='col'>Avg Diff (BDT)</th>"
        "<th scope='col'>Scenario 95% CI</th><th scope='col'>Block-Aware 95% CI</th>"
        "<th scope='col'>Still Excl. 0?</th><th scope='col'>Practical (≥ 25 BDT)?</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )
    return (
        "<h3 class='subhead'>Block-Aware Statistical Check (Reused Source Days)</h3>"
        "<p class='kpi-sub mb-2'>"
        "Because 135 scenarios × 3 days = 405 block draws came from "
        "<strong>200 distinct 24-hour PGCB days</strong> (out of 338 available held-out days), "
        "this cluster bootstrap accounts for episodes spanning multiple days and reused days. "
        "<strong>All core conclusions remain unchanged</strong>; note that P3 vs. P1b (+32.74 BDT) "
        "has a mean above 25 BDT while its block-aware CI ([+19.12, +45.79]) straddles 25 BDT, "
        "whereas P3 vs. P2 (−189.21 BDT) clears 25 BDT across its full CI."
        "</p>"
        "<p class='kpi-sub mb-2 text-sm'>"
        "<strong>Method (block-incidence weighted cluster bootstrap):</strong> In each of 2,000 resamples "
        "we draw 200 distinct source days with replacement (multinomial counts <code>c<sub>d</sub></code>). "
        "Every 72h episode <code>i</code> spanning 3 source days (<code>d1, d2, d3</code>) receives weight "
        "<code>w<sub>i</sub> = (c<sub>d1</sub> + c<sub>d2</sub> + c<sub>d3</sub>) / 3</code>, "
        "and the weighted mean difference is computed."
        "</p>" + _wrap_table(table_html, "Block-aware cluster bootstrap confidence intervals")
    )


def build_solver_timing_html(results_df: pd.DataFrame) -> str:
    """Render per-policy solver runtime distribution, failures, and fallback summary."""
    rows = []
    for pname, grp in results_df.groupby("policy_name", sort=False):
        cell_html, rc = _format_strategy_cell(str(pname))
        mean_ms = float(grp["mean_solve_ms"].mean())
        p95_ms = float(grp["mean_solve_ms"].quantile(0.95))
        max_ms = float(grp["mean_solve_ms"].max())
        fails = int(grp["solver_failures"].sum())
        fallbacks = int(grp["fallback_steps"].sum()) if "fallback_steps" in grp.columns else 0
        limit_txt = (
            "Rule (<0.01 ms)" if str(pname).startswith("P1") else f"{SOLVER_TIME_LIMIT_MS:,} ms"
        )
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
    table_html = (
        "<table><caption class='sr-only'>Solver runtime and reliability summary</caption>"
        "<thead><tr>"
        "<th scope='col'>Backup Strategy</th><th scope='col'>Mean Solve (ms)</th>"
        "<th scope='col'>95th Percentile (P95)</th><th scope='col'>Max (ms)</th>"
        "<th scope='col'>Time Limit / Type</th><th scope='col'>Solver Failures</th>"
        "<th scope='col'>Fallback Steps</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )
    return (
        "<h3 class='subhead'>Solver Runtime &amp; Reliability Summary</h3>"
        "<p class='kpi-sub mb-2'>"
        "Per-scenario average solve time per hourly decision (HiGHS MILP solver). "
        "Zero solver failures and zero rule-fallback steps occurred across all 945 policy-scenario runs."
        "</p>"
        + _wrap_table(table_html, "Solver runtime and reliability summary")
        + "<p class='kpi-sub mt-2 text-sm'>"
        "<strong>Hardware &amp; timing method:</strong> Measured with <code>time.perf_counter()</code> "
        "on Windows 11 (AMD64, 12 logical cores), Python 3.14.10, SciPy 1.18.1 (HiGHS MILP). "
        "P2/P3 values are per-scenario means across 72 hourly solves (2,000 ms limit per step); "
        "P4 is one full 72h MILP solve per scenario."
        "</p>"
    )


def build_failure_breakdown_html(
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

    p1b_info = strategy_meta(p1b_name)
    spec = [
        ("Grid Electricity Cost (BDT)", "grid_cost_bdt", False, ""),
        (
            "Diesel Fuel Cost (BDT)",
            "diesel_cost_bdt",
            False,
            f"{r1b['fuel_litres']:.2f} L vs {r3['fuel_litres']:.2f} L",
        ),
        (
            "Battery Wear Cost (BDT)",
            "degradation_cost_bdt",
            False,
            f"{r1b['batt_throughput_kwh']:.1f} vs {r3['batt_throughput_kwh']:.1f} kWh throughput",
        ),
        (
            "Generator Start Fees (BDT)",
            "gen_start_cost_bdt",
            False,
            f"{int(r1b['gen_starts'])} vs {int(r3['gen_starts'])} starts",
        ),
        ("Raw Operating Cost (BDT)", "operating_cost_bdt", True, "Sum of 4 items above"),
        (
            "Terminal Battery Valuation (BDT)",
            "terminal_soc_adjustment_bdt",
            False,
            "Ending SOC vs 70% start",
        ),
        (
            "Adjusted Operating Cost (BDT)",
            "adjusted_operating_cost_bdt",
            True,
            "Raw + terminal valuation",
        ),
        (
            "Unserved-Energy Penalty (BDT)",
            "unserved_penalty_bdt",
            False,
            f"{r1b['noncritical_ens_kwh']:.2f} vs {r3['noncritical_ens_kwh']:.2f} kWh non-crit; 0.000 crit",
        ),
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
        "<td>Physical Operations Summary"
        "<div class='sub-code'>Not directly in BDT (explains costs above)</div></td>"
        f"<td class='num'>{int(r1b['gen_starts'])} starts · {int(r1b['gen_runtime_hours'])} h · {r1b['fuel_litres']:.1f} L</td>"
        f"<td class='num'>{int(r3['gen_starts'])} starts · {int(r3['gen_runtime_hours'])} h · {r3['fuel_litres']:.1f} L</td>"
        f"<td class='num val-bad'><strong>+{int(r3['gen_starts']) - int(r1b['gen_starts'])} starts · +{int(r3['gen_runtime_hours']) - int(r1b['gen_runtime_hours'])} h</strong></td>"
        f"<td class='num'>{int(r4['gen_starts'])} starts · {int(r4['gen_runtime_hours'])} h · {r4['fuel_litres']:.1f} L</td>"
        "</tr>"
    )
    table_html = (
        "<table><caption class='sr-only'>Cost-component breakdown for the worst P3 failure scenario</caption>"
        "<thead><tr>"
        "<th scope='col'>Component</th>"
        f"<th scope='col'>{html.escape(p1b_info['name'])} ({html.escape(p1b_info['code'])})</th>"
        "<th scope='col'>Uncertainty-Aware Planner (P3)</th>"
        "<th scope='col'>Delta (P3 − P1b)</th>"
        "<th scope='col'>Hindsight Best (P4 · LB)</th>"
        "</tr></thead><tbody>" + "".join(tr_html) + ops_row + "</tbody></table>"
    )
    return (
        f"<h3 class='subhead'>Cost-Component Breakdown: Where the {float(r3['total_objective_bdt']) - float(r1b['total_objective_bdt']):+.2f} BDT Came From</h3>"
        + _wrap_table(table_html, "Cost-component breakdown for the worst P3 failure scenario")
        + "<p class='kpi-sub mt-2'>"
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


def build_strategy_guide_cards(summary_df: pd.DataFrame, n_sc: int) -> str:
    cards = []
    for _, row in summary_df.iterrows():
        pid = str(row["policy_name"])
        info = strategy_meta(pid)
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
            f"<span class='strat-dot {info['dot_cls']}'></span>"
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


def build_scenario_options(timelines: dict[str, Any]) -> str:
    opts = [
        '<option value="example_high_stress">'
        "Favorable Case for Uncertainty-Aware Planner: Long Outage</option>",
        '<option value="p3_failure_case">'
        "Failure Case: Back-to-Back Outages (Where Uncertainty-Aware Planner Lost)</option>",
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


def build_v1_3_addendum_html(
    repo_root: Path,
    fig11_src: str,
    fig11_dims: tuple[int, int],
    prereg_v13_url: str,
    sources_url: str,
    addendum_report_url: str,
) -> str:
    """Render the separate v1.3 Exploratory Addendum section if artifacts exist."""
    v13_dir = repo_root / "reports" / "experiment_results" / "v1_3_exploratory"
    meta_path = v13_dir / "metadata.json"
    if not meta_path.exists():
        return ""
    vmeta = json.loads(meta_path.read_text(encoding="utf-8"))
    val_df = pd.read_csv(v13_dir / "val_tuning_summary.csv")
    pa = pd.read_csv(v13_dir / "exp_a_paired_cis.csv")
    pb = pd.read_csv(v13_dir / "exp_b_paired_cis.csv")
    pc = pd.read_csv(v13_dir / "exp_c_24kwh_54_paired_cis.csv")
    w, h = fig11_dims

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
        tag = (
            " (Selected)"
            if pn == "P3_base"
            else (
                " (Lowest obj., 2nd-lowest P95 among P3; missed ENS guardrail by 0.0015 kWh)"
                if pn == "P3_h24_cvar25"
                else ""
            )
        )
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

    paired_table = (
        "<table><caption class='sr-only'>Fresh-seed follow-up paired comparisons</caption>"
        "<thead><tr>"
        "<th scope='col'>Scenario Test</th><th scope='col'>Comparison (A − B)</th>"
        "<th scope='col'>Mean Diff (BDT)</th><th scope='col'>95% CI</th>"
        "<th scope='col'>A Won (%)</th><th scope='col'>25 BDT Threshold</th>"
        "</tr></thead><tbody>"
        + _pair_obj_rows(pa, "Baseline Prices (13 BDT/kWh, 105 BDT/L)")
        + _pair_obj_rows(pb, "Real Dec 2026 Prices (16.13 BDT/kWh, 135 BDT/L)")
        + _pair_obj_rows(pc, "24 kWh Battery Check (N = 54)")
        + "</tbody></table>"
    )
    val_table = (
        "<table><caption class='sr-only'>Validation tuning summary</caption>"
        "<thead><tr>"
        "<th scope='col'>Candidate Policy</th><th scope='col'>Mean Total Obj. (BDT)</th>"
        "<th scope='col'>P95 (BDT)</th><th scope='col'>Crit. ENS (kWh)</th>"
        "<th scope='col'>Mean Gen Starts</th><th scope='col'>Mean Solve</th>"
        "</tr></thead><tbody>" + "".join(val_rows) + "</tbody></table>"
    )

    return f"""
  <section class="card card-lazy" id="addendum">
    <div class="sec-head">
      <div>
        <h2>Real Dec 2026 Prices, Longer Lookahead &amp; 24 kWh Follow-Up</h2>
        <p class="sec-desc">Independent follow-up tests run on fresh scenarios so the primary 135-scenario benchmark stays untouched. Solver failures across all 4 stages: <strong>{int(vmeta["total_solver_failures"])}</strong>.</p>
      </div>
      <span class="ev-tag">simulation_result · follow-up</span>
    </div>
    <div class="banner mb-3">
      <strong>Three Takeaways from the Follow-Up Tests:</strong>
      (1) Doubling lookahead + adding risk aversion (<code>P3_h24_cvar25</code>) did <strong>not</strong> close the gap against <code>P1b</code> (<code>−2.06 BDT</code> vs <code>P3_base</code>, 95% CI <code>[−21.08, +15.39]</code>).
      (2) Under <strong>cited Dec 2026 Bangladesh prices</strong> (<code>16.13 BDT/kWh</code> incl. 5% VAT + <code>135.00 BDT/L</code> diesel), <code>P1b</code>'s lead <strong>widened</strong> to <code>+45.22 BDT</code>.
      (3) At <strong>3× larger sample (<code>N = 54</code>) for <code>24 kWh</code> battery</strong>, the direction reversed and became statistically significant in <code>P1b</code>'s favor: <code>P3_base − P1b = +32.91 BDT</code> (95% CI <code>[+8.63, +61.42]</code>; lower bound remains below the 25 BDT practical bar).
    </div>
    <figure class="mb-4">
      <button type="button" class="fig-zoom" data-action="zoom" aria-label="Zoom chart: Follow-Up Tests 3-Panel Summary">
        <img src="{fig11_src}" alt="Follow-Up Tests 3-Panel Summary" width="{w}" height="{h}" loading="lazy" decoding="async" />
      </button>
      <figcaption>Panel A: Validation tuning (N=27). Panel B: Fresh tests under baseline vs. real Dec 2026 Bangladesh prices (N=54). Panel C: Larger 24 kWh sweep with 95% CIs (N=54). Click to zoom. <span class="fig-ev">simulation_result</span></figcaption>
    </figure>

    <h3 class="subhead-sm">Fresh-Scenario Paired Comparisons (Total Objective, N = 54 Each, 2,000 Bootstrap Resamples)</h3>
    {_wrap_table(paired_table, "Fresh-seed follow-up paired comparisons")}

    <details class="repro-box mt-3">
      <summary>Validation Tuning Table &amp; Technical Provenance</summary>
      <p class="kpi-sub mt-2">Pre-registered at commit <code>{html.escape(str(vmeta["prereg_git_commit"]))}</code> · fresh seeds <code>202701</code> (val, N=27), <code>202703</code> (prices, N=54), <code>202704</code> (24 kWh, N=54) · frozen <code>run_b160db1a</code> untouched.</p>
      <div class="mt-2">{_wrap_table(val_table, "Validation tuning summary")}</div>
    </details>
    <p class="kpi-sub mt-2">
      <strong>References:</strong>
      <a href="{addendum_report_url}" target="_blank" rel="noopener">V1_3_ADDENDUM_REPORT.md</a> ·
      <a href="{prereg_v13_url}" target="_blank" rel="noopener">PREREGISTRATION_V1_3_ADDENDUM.md</a> ·
      <a href="{sources_url}" target="_blank" rel="noopener">PRICE_AND_EQUIPMENT_SOURCES.md</a>
      (dated BERC LT-E &amp; BPC gazettes, 186F generator curve, LiFePO4 pack cost/cycle-life, VoLL rationale).
    </p>
  </section>
"""


def _compute_capex_conservative_row(
    row: pd.Series, v15_cfg: dict[str, Any], base_cfg: dict[str, Any]
) -> dict[str, float]:
    """Compute conservative (−20 pp battery-coverage share) formula estimate for Study 8."""
    cf = v15_cfg["capex_and_financing"]
    incremental_capex = float(cf["battery_12kwh_capex_bdt"]["value"]) + float(
        cf["inverter_5kw_capex_bdt"]["value"]
    )
    annual_om = float(cf["annual_om_bdt"]["value"])
    r = float(cf["discount_rate"]["value"])
    life = int(cf["project_life_years"]["value"])
    rep_yr = int(cf["battery_replacement_year"]["value"])
    rep_cost = float(cf["battery_replacement_bdt"]["value"])

    grid_rate = float(v15_cfg["prices_dec_2026"]["grid_tariff_bdt_per_kwh"]["value"])
    diesel_price = float(v15_cfg["prices_dec_2026"]["diesel_price_bdt_per_litre"]["value"])
    idle = float(base_cfg["generator"]["fuel_idle_litres_per_hour"]["value"])
    slope = float(base_cfg["generator"]["fuel_litres_per_kwh"]["value"])
    start_cost = float(base_cfg["generator"]["start_cost_bdt"]["value"])
    eta_ch = float(base_cfg["battery"]["charge_efficiency"]["value"])
    eta_dis = float(base_cfg["battery"]["discharge_efficiency"]["value"])

    avg_outage_load_kw = 2.6
    gen_cost_per_h = (idle + avg_outage_load_kw * slope) * diesel_price
    batt_recharge_per_h = (avg_outage_load_kw / (eta_ch * eta_dis)) * grid_rate
    hourly_savings_bdt = gen_cost_per_h - batt_recharge_per_h

    hrs_per_day = float(row["outage_hours_per_day"])
    base_share = float(row["bess_displaced_share"])
    low_share = max(0.25, base_share - 0.20)
    displaced_hrs_yr = hrs_per_day * low_share * 365.0
    starts_saved_yr = 365.0 * min(1.0, hrs_per_day * low_share / 2.0) * 0.5
    net_cf_yr = displaced_hrs_yr * hourly_savings_bdt + starts_saved_yr * start_cost - annual_om
    payback = incremental_capex / net_cf_yr if net_cf_yr > 0 else float("inf")
    npv = -incremental_capex
    for y in range(1, life + 1):
        npv += (net_cf_yr - (rep_cost if y == rep_yr else 0.0)) / ((1.0 + r) ** y)
    return {
        "low_share": low_share,
        "low_payback": payback,
        "low_npv": npv,
    }


def build_v1_5_research_html(
    repo_root: Path,
    fig12_src: str,
    fig12_dims: tuple[int, int],
    prereg_v15_url: str,
    research_report_url: str,
) -> str:
    """Render the separate v1.5 Research & Modeling section when artifacts exist."""
    v15_dir = repo_root / "reports" / "experiment_results" / "v1_5_research"
    meta_path = v15_dir / "metadata.json"
    if not meta_path.exists():
        return ""
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    v15_cfg = load_yaml_config(repo_root / "configs" / "v1_5_research.yaml")
    base_cfg = load_yaml_config(repo_root / "configs" / "base_case.yaml")
    s2 = pd.read_csv(v15_dir / "study2_integrality_gap.csv")
    s5_ci = pd.read_csv(v15_dir / "study5_hybrid_paired_cis.csv")
    s6 = pd.read_csv(v15_dir / "study6_n54_sensitivities.csv")
    s7 = pd.read_csv(v15_dir / "study7_archetypes_horizons.csv")
    s8 = pd.read_csv(v15_dir / "study8_capex_payback.csv")
    s5_sum = pd.read_csv(v15_dir / "study5_hybrid_test_summary.csv")
    w, h = fig12_dims

    s2_gap = float(s2["gap_relaxed_minus_exact_bdt"].mean())
    s2_ratio = float(s2["solve_ms_exact"].mean() / max(s2["solve_ms_relaxed"].mean(), 1e-6))

    comb_rows = []
    for _, r in s5_ci[
        (s5_ci["metric"] == "total_objective_bdt") & (s5_ci["policy_b"] == "P1b_tuned_30")
    ].iterrows():
        md = float(r["mean_diff"])
        tone = "val-good" if md < 0 else "val-warn"
        ci_txt = f"[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]"
        p_reg = str(r["price_regime"])
        pol_a = str(r["policy_a"])
        e1b = s5_sum[(s5_sum["price_regime"] == p_reg) & (s5_sum["policy_name"] == "P1b_tuned_30")]
        ea = s5_sum[(s5_sum["price_regime"] == p_reg) & (s5_sum["policy_name"] == pol_a)]
        ens_txt = (
            f"{float(e1b.iloc[0]['mean_crit_ens_kwh']):.4f} → {float(ea.iloc[0]['mean_crit_ens_kwh']):.4f}"
            if (not e1b.empty and not ea.empty)
            else "—"
        )
        comb_rows.append(
            "<tr>"
            f"<td><strong>Hybrid Controller · {html.escape(p_reg)} Prices</strong></td>"
            f"<td>{html.escape(pol_a)} − P1b</td>"
            f"<td class='num'>{int(r['n_scenarios'])}</td>"
            f"<td class='num {tone}'><strong>{md:+.2f}</strong></td>"
            f"<td class='num'>{html.escape(ci_txt)}</td>"
            f"<td class='num'>{html.escape(ens_txt)}</td>"
            f"<td class='num'>{html.escape(str(r['practical_label']))}</td>"
            "</tr>"
        )
    for _, r in s6.iterrows():
        md = float(r["mean_diff"])
        tone = "val-good" if md < 0 else "val-warn"
        ci_txt = f"[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]"
        ens_txt = (
            f"{float(r['p1b_mean_crit_ens_kwh']):.4f} → {float(r['p3_mean_crit_ens_kwh']):.4f}"
        )
        comb_rows.append(
            "<tr>"
            f"<td><strong>54-Run Sweep · {html.escape(str(r['case_label']))}</strong></td>"
            "<td>P3_base − P1b</td>"
            f"<td class='num'>{int(r['n_scenarios'])}</td>"
            f"<td class='num {tone}'><strong>{md:+.2f}</strong></td>"
            f"<td class='num'>{html.escape(ci_txt)}</td>"
            f"<td class='num'>{html.escape(ens_txt)}</td>"
            f"<td class='num'>{html.escape(str(r['practical_label']))}</td>"
            "</tr>"
        )
    for _, r in s7.iterrows():
        md = float(r["mean_diff"])
        tone = "val-good" if md < 0 else "val-warn"
        ci_txt = f"[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]"
        ens_txt = (
            f"{float(r['p1b_mean_crit_ens_kwh']):.4f} → {float(r['p3_mean_crit_ens_kwh']):.4f}"
        )
        comb_rows.append(
            "<tr>"
            f"<td><strong>Generalization · {html.escape(str(r['case_label']))}</strong></td>"
            "<td>P3_base − P1b</td>"
            f"<td class='num'>{int(r['n_scenarios'])}</td>"
            f"<td class='num {tone}'><strong>{md:+.2f}</strong></td>"
            f"<td class='num'>{html.escape(ci_txt)}</td>"
            f"<td class='num'>{html.escape(ens_txt)}</td>"
            f"<td class='num'>{int(r['hours'])}h</td>"
            "</tr>"
        )

    main_tbl = (
        "<table><caption class='sr-only'>Extended research paired comparisons with critical ENS</caption>"
        "<thead><tr>"
        "<th scope='col'>Study / Case</th><th scope='col'>Comparison</th>"
        "<th scope='col'>N</th><th scope='col'>Mean Diff (BDT)</th>"
        "<th scope='col'>95% CI</th><th scope='col'>Crit. ENS (P1b → Alt)</th>"
        "<th scope='col'>Note</th>"
        "</tr></thead><tbody>" + "".join(comb_rows) + "</tbody></table>"
    )

    capex_rows = []
    for _, r in s8.iterrows():
        cons = _compute_capex_conservative_row(r, v15_cfg, base_cfg)
        npv = float(r["npv_10yr_bdt"])
        low_npv = cons["low_npv"]
        tone = "val-good" if low_npv >= 0 else ("val-warn" if npv >= 0 else "val-bad")
        base_share_pct = int(round(float(r["bess_displaced_share"]) * 100))
        low_share_pct = int(round(cons["low_share"] * 100))
        pb = float(r["simple_payback_years"])
        low_pb = cons["low_payback"]
        pb_txt = f"{pb:.1f} → {low_pb:.1f} yr" if low_pb < 50 else "N/A"
        capex_rows.append(
            "<tr>"
            f"<td>{html.escape(str(r['regime']))}</td>"
            f"<td class='num'>{base_share_pct}% → {low_share_pct}%</td>"
            f"<td class='num'>{float(r['annual_net_savings_bdt']):,.0f}</td>"
            f"<td class='num'>{pb_txt}</td>"
            f"<td class='num {tone}'><strong>{npv:+,.0f} → {low_npv:+,.0f}</strong></td>"
            "</tr>"
        )
    capex_tbl = (
        "<table><caption class='sr-only'>Analytical formula estimate for 10-year CAPEX payback and NPV with share sensitivity</caption>"
        "<thead><tr>"
        "<th scope='col'>Outage Intensity</th><th scope='col'>Assumed BESS Share</th>"
        "<th scope='col'>Annual Savings (Base)</th>"
        "<th scope='col'>Simple Payback (Base → −20 pp share)</th>"
        "<th scope='col'>10-yr NPV (Base → −20 pp share)</th>"
        "</tr></thead><tbody>" + "".join(capex_rows) + "</tbody></table>"
    )

    return f"""
  <section class="card card-lazy" id="v15">
    <div class="sec-head">
      <div>
        <h2>Hybrid Controller, Other Shop Types &amp; Hardware Payback</h2>
        <p class="sec-desc">Extended follow-up tests on fresh scenarios: tail-guarded hybrid dispatch (<strong>post-hoc follow-up designed after seeing <code>P3_base</code> lose to <code>P1b</code></strong>), alternative shop profiles, 24h vs. 7-day horizons, solver gap diagnostics (<strong>{s2_gap:+.2f} BDT</strong>, {s2_ratio:.1f}× faster), and an analytical payback formula estimate. Core solver failures: <strong>{int(meta["core_solver_failures"])}</strong>.</p>
      </div>
      <span class="ev-tag">simulation_result · extended</span>
    </div>
    <figure class="mb-4">
      <button type="button" class="fig-zoom" data-action="zoom" aria-label="Zoom chart: Extended Research Summary 4-Panel Figure">
        <img src="{fig12_src}" alt="Extended Research Summary 4-Panel Figure" width="{w}" height="{h}" loading="lazy" decoding="async" />
      </button>
      <figcaption>Panel A: Terminal SOC value-to-go sweep. Panel B: 5-seed P1b threshold stability. Panel C: Post-hoc hybrid controller &amp; 54-run sweeps with 95% CIs. Panel D: Analytical formula estimate for 10-yr BESS+Diesel NPV (hand-set BESS shares, not simulator output). <span class="fig-ev">simulation_result</span></figcaption>
    </figure>
    <h3 class="subhead-sm">Paired Comparisons: Hybrid Controller, 54-Run Sweeps, Shop Profiles &amp; Horizons</h3>
    {_wrap_table(main_tbl, "Extended research paired comparisons")}
    <div class="caveat-box mt-3">
      <strong>Why the 7-Day (<code>168h</code>) Gap Widens (<code>+162.04 BDT</code> vs. <code>+32.74 BDT</code> in 3-Day):</strong>
      Outage intensity in the 7-day set is nearly identical to Study 7's 72h set (<code>3.74 h/day</code> vs. <code>3.58 h/day</code>), yet <code>P3 − P1b</code> nearly doubles per day (<strong><code>+23.15 BDT/day</code></strong> vs. <code>+10.91–13.76 BDT/day</code>), <code>P3</code>'s win rate falls from <code>55.6%</code> to <code>29.6%</code>, and median diff flips from <code>−4.88</code> to <code>+96.64 BDT</code>. Diagnostic breakdown shows <strong><code>+0.93</code> extra generator starts (<code>+46.30 BDT</code>)</strong>, <strong><code>+2.52 h</code> extra diesel runtime</strong>, and <strong><code>+12.54 BDT</code> extra unserved penalty</strong> — concentrated in severe and repeated outage families (<code>+212</code> to <code>+391 BDT</code>) once the initial <code>70%</code> starting SOC buffer wears off across multi-day cycling.
    </div>
    <details class="repro-box mt-3">
      <summary>Hardware CAPEX, Payback &amp; 10-Year NPV — Formula Estimate (not simulator output)</summary>
      <p class="kpi-sub mt-2"><strong>Formula Estimate (not simulator output):</strong> Uses hand-set battery-coverage shares (<code>95%</code> down to <code>50%</code>) at <code>2.6 kW</code> average outage load and Dec 2026 prices. One full <code>20%–90%</code> charge (<code>8.4 kWh</code>) covers <strong><code>3.23 h/day</code></strong>, so <em>High</em> (<code>3.25 h/day</code>) and <em>Severe</em> (<code>3.50 h/day</code>) assume partial grid recharging between outages. Lowering coverage shares by 20 percentage points stretches payback from <code>2.4–6.0 yr</code> to <code>3.7–7.8 yr</code> (positive 10-yr NPV remains for ≥3 h/day). Pre-registered v1.5 research suite · fresh seeds <code>202801–202815</code> · frozen <code>run_b160db1a</code> untouched.</p>
      <div class="mt-2">{_wrap_table(capex_tbl, "Formula estimate for 10-year CAPEX payback and NPV with share sensitivity")}</div>
    </details>
    <p class="kpi-sub mt-2">
      <strong>References:</strong>
      <a href="{research_report_url}" target="_blank" rel="noopener">V1_5_RESEARCH_REPORT.md</a> ·
      <a href="{prereg_v15_url}" target="_blank" rel="noopener">PREREGISTRATION_V1_5_RESEARCH.md</a>
    </p>
  </section>
"""


def build_v1_5_highlight_html(
    claims: dict[str, Any],
    fig12_src: str,
    fig12_dims: tuple[int, int],
    details_href: str = "./research.html#v15",
) -> str:
    """Compact highlight card for the streamlined main page linking to full research details."""
    w, h = fig12_dims
    return f"""
  <section class="card card-lazy" id="v15">
    <div class="sec-head">
      <div>
        <h2>Hybrid Controller &amp; Real-Price Highlights</h2>
        <p class="sec-desc">A <strong>post-hoc follow-up designed after seeing <code>P3_base</code> lose to <code>P1b</code></strong>: adding a causal guard (switch to <code>P1b</code> during high grid stress or SOC ≤ 30%) keeps <code>P3_hybrid</code> <strong>close to P1b, not better</strong> — <strong>{html.escape(str(claims["v15_hybrid_dec26_diff"]))} BDT</strong> (95% CI <code>[{html.escape(str(claims["v15_hybrid_dec26_ci_low"]))}, {html.escape(str(claims["v15_hybrid_dec26_ci_high"]))}]</code>) on fresh Dec 2026 scenarios (N=54).</p>
      </div>
      <span class="ev-tag">simulation_result · extended</span>
    </div>
    <div class="guide-grid">
      <div class="guide-card pick-p3">
        <div class="guide-pick val-good">Close to P1b (Not Better)</div>
        <h3>Post-Hoc Hybrid (P3_hybrid)</h3>
        <p>Designed after diagnosing <code>P3_base</code>'s loss and tested on fresh seeds (N=54, Dec 2026 prices): <code>P3_hybrid</code> trimmed <code>P3_base</code>'s loss by <strong>{html.escape(str(claims["v15_hybrid_vs_p3_dec26"]))} BDT</strong>, narrowing the gap vs. <code>P1b</code> to <strong>{html.escape(str(claims["v15_hybrid_dec26_diff"]))} BDT</strong> (CI includes zero).</p>
      </div>
      <div class="guide-card pick-p1b">
        <div class="guide-pick val-warn">6 kWh Small Battery (N = {claims["v15_6kwh_n"]})</div>
        <h3>Reliability Gain, Uncertain Cost</h3>
        <p>At 6 kWh, <code>P3_base</code> cut unmet critical load by <strong>{html.escape(str(claims["v15_6kwh_ens_cut_pct"]))}%</strong> (<code>{html.escape(str(claims["v15_6kwh_p1b_ens"]))} → {html.escape(str(claims["v15_6kwh_p3_ens"]))} kWh</code>), while objective diff was <strong>{html.escape(str(claims["v15_6kwh_diff"]))} BDT</strong> (95% CI <code>[{html.escape(str(claims["v15_6kwh_ci_low"]))}, {html.escape(str(claims["v15_6kwh_ci_high"]))}]</code> crosses zero).</p>
      </div>
    </div>
    <figure class="mt-4">
      <button type="button" class="fig-zoom" data-action="zoom" aria-label="Zoom chart: Extended Research Summary 4-Panel Figure">
        <img src="{fig12_src}" alt="Extended Research Summary 4-Panel Figure" width="{w}" height="{h}" loading="lazy" decoding="async" />
      </button>
      <figcaption>Summary of terminal SOC check, 5-seed P1b stability, post-hoc hybrid &amp; 54-run sweeps, and an analytical payback formula estimate (hand-set BESS shares, not simulator output). <span class="fig-ev">simulation_result</span></figcaption>
    </figure>
    <div class="details-cta-row">
      <a class="cta-secondary" href="{html.escape(details_href)}">View all 8 studies, 7-day breakdown &amp; payback formula estimate →</a>
    </div>
  </section>
"""
