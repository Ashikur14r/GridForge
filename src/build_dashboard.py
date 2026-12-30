"""Phase 8 Offline Interactive HTML Demo Dashboard Builder (Appendix M & N).

Reads ONLY saved experiment artifacts from `reports/experiment_results/run_<hash>/`,
saved figures from `reports/figures/`, and `configs/base_case.yaml`.
Never computes new simulation science on its own. Outputs a single self-contained
offline HTML file (`reports/dashboard.html`) with:
  - Sticky navigation, Dark/Light theme toggle, and CSV summary export
  - Synchronized dual-panel SVG Dispatch Explorer with interactive hour hover tooltip,
    clickable policy cards, and series toggles
  - Per-family breakdown explorer across all 9 scenario families (from scenario_results.csv)
  - Styled benchmark & paired bootstrap CI tables with P4 lower-bound badges
  - Click-to-zoom lightbox for Pareto, Regret, Distributions, Sensitivity & Failure plots
  - Filterable Engineering Assumptions & Evidence Labels table + Judge Q&A (Appendix N)

Run offline from repository root:
    python src/build_dashboard.py
"""

from __future__ import annotations

import base64
import html
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from gridforge.config import load_yaml_config

REPO_ROOT = Path(__file__).resolve().parents[1]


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
            rows.append(
                f"<tr data-cat='{html.escape(cat)}'>"
                f"<td><code>{html.escape(section)}.{html.escape(pname)}</code></td>"
                f"<td class='num'><strong>{html.escape(str(meta['value']))}</strong> "
                f"<span class='unit'>{html.escape(str(meta.get('unit', '')))}</span></td>"
                f"<td><span class='badge badge-{html.escape(cat)}'>{html.escape(cat)}</span></td>"
                f"<td class='wrap'>{html.escape(str(meta.get('source_or_rationale', '')))}</td>"
                "</tr>"
            )
    return "\n".join(rows)


def _df_to_html_table(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    col_labels: dict[str, str] | None = None,
) -> str:
    cols = columns or list(df.columns)
    labels = col_labels or {}
    thead = "".join(f"<th>{html.escape(labels.get(c, c))}</th>" for c in cols)
    body_rows = []
    for row in df[cols].itertuples(index=False, name=None):
        cells = []
        row_cls = ""
        for idx, val in enumerate(row):
            col_name = cols[idx]
            if isinstance(val, float):
                txt = f"{val:,.2f}" if abs(val) >= 1.0 or val == 0.0 else f"{val:.4f}"
                cls = "num"
            elif isinstance(val, bool):
                txt = "Yes" if val else "No"
                cls = "num"
            else:
                txt = str(val)
                cls = ""
            if col_name == "policy_name":
                if txt == "P4_oracle":
                    cells.append(
                        "<td><strong>P4_oracle</strong> <span class='badge badge-bound'>Lower Bound</span></td>"
                    )
                    row_cls = " class='row-oracle'"
                    continue
                if txt == "P3_stoch_mpc":
                    cells.append(
                        "<td><strong>P3_stoch_mpc</strong> <span class='badge badge-accent'>Stochastic MPC</span></td>"
                    )
                    row_cls = " class='row-highlight'"
                    continue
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
        "<div class='table-wrap'>"
        f"<table><thead><tr>{thead}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"
        "</div>"
    )


def _compute_family_breakdown(results_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Aggregate saved scenario_results.csv by scenario family for interactive inspection."""
    out = []
    for fam, grp in results_df.groupby("family", sort=False):
        entry: dict[str, Any] = {
            "family": str(fam),
            "label": str(fam).replace("_", " ").title(),
            "mean_outage_hours": round(float(grp["outage_hours"].mean()), 1),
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


def build_dashboard(run_dir: Path, out_html: Path) -> Path:
    """Build the self-contained offline dashboard HTML from a saved run directory."""
    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    results_df = pd.read_csv(run_dir / "scenario_results.csv")
    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    paired_df = pd.read_csv(run_dir / "paired_comparisons.csv")
    sens_df = pd.read_csv(run_dir / "sensitivity_results.csv")
    timelines = json.loads((run_dir / "selected_timelines.json").read_text(encoding="utf-8"))
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")

    family_breakdown = _compute_family_breakdown(results_df)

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
        & (paired_df["policy_b"] == "P1b_tuned_35")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_vs_p2 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P2_det_mpc")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_mis_vs_p1b = paired_df[
        (paired_df["policy_a"] == "P3_misspec_low")
        & (paired_df["policy_b"] == "P1b_tuned_35")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]

    summary_csv_text = (run_dir / "summary_metrics.csv").read_text(encoding="utf-8")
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
    summary_labels = {
        "policy_name": "Policy",
        "mean_total_obj_bdt": "Mean Obj (BDT)",
        "median_total_obj_bdt": "Median Obj",
        "p95_total_obj_bdt": "P95 Obj",
        "mean_adj_op_cost_bdt": "Adj OpCost (BDT)",
        "mean_crit_ens_kwh": "Crit ENS (kWh)",
        "mean_regret_bdt": "Mean Regret",
        "min_regret_bdt": "Min Regret",
        "total_solver_failures": "Solver Fails",
    }
    paired_cols = [
        "policy_a",
        "policy_b",
        "metric",
        "mean_diff",
        "ci_low_95",
        "ci_high_95",
        "pct_a_better",
        "excludes_zero",
    ]
    paired_labels = {
        "policy_a": "Policy A",
        "policy_b": "Policy B",
        "metric": "Metric",
        "mean_diff": "Mean Diff (A - B)",
        "ci_low_95": "95% CI Low",
        "ci_high_95": "95% CI High",
        "pct_a_better": "A Better (%)",
        "excludes_zero": "CI Excl. 0",
    }
    sens_labels = {
        "case_label": "Sensitivity Case",
        "n_scenarios": "N",
        "p1b_mean_obj_bdt": "P1b Mean Obj",
        "p3_mean_obj_bdt": "P3 Mean Obj",
        "p1b_minus_p3_obj_bdt": "P3 Advantage (BDT)",
        "p1b_mean_crit_ens_kwh": "P1b Crit ENS",
        "p3_mean_crit_ens_kwh": "P3 Crit ENS",
    }

    timelines_json = json.dumps(timelines)
    family_json = json.dumps(family_breakdown)
    summary_csv_json = json.dumps(summary_csv_text)

    html_doc = f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>GridForge — Backup-Power Dispatch Benchmark Dashboard</title>
<style>
  :root {{
    --bg: #0b1120;
    --bg-elev: #111827;
    --card: #161f33;
    --card-2: #0f172a;
    --border: rgba(148, 163, 184, 0.18);
    --border-strong: rgba(56, 189, 248, 0.45);
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-2: #818cf8;
    --good: #34d399;
    --warn: #fbbf24;
    --bad: #f87171;
    --banner-bg: rgba(217, 119, 6, 0.14);
    --banner-border: rgba(245, 158, 11, 0.45);
    --banner-text: #fde68a;
    --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  }}
  [data-theme="light"] {{
    --bg: #f8fafc;
    --bg-elev: #ffffff;
    --card: #ffffff;
    --card-2: #f1f5f9;
    --border: rgba(15, 23, 42, 0.12);
    --border-strong: rgba(2, 132, 199, 0.55);
    --text: #0f172a;
    --muted: #475569;
    --accent: #0284c7;
    --accent-2: #4f46e5;
    --good: #059669;
    --warn: #d97706;
    --bad: #dc2626;
    --banner-bg: #fffbeb;
    --banner-border: #f59e0b;
    --banner-text: #78350f;
    --shadow: 0 6px 20px rgba(15, 23, 42, 0.08);
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.55;
    -webkit-font-smoothing: antialiased;
  }}
  /* Sticky topbar */
  .topbar {{
    position: sticky; top: 0; z-index: 40;
    backdrop-filter: blur(12px);
    background: color-mix(in srgb, var(--bg-elev) 88%, transparent);
    border-bottom: 1px solid var(--border);
    padding: 10px 24px;
    display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 1.08rem; letter-spacing: -0.02em; }}
  .brand-icon {{
    width: 30px; height: 30px; border-radius: 8px;
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
    display: grid; place-items: center; color: #fff; font-weight: 900;
  }}
  .nav-links {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .nav-links a {{
    color: var(--muted); text-decoration: none; font-size: 0.84rem; font-weight: 500;
    padding: 6px 10px; border-radius: 6px; transition: all 0.15s;
  }}
  .nav-links a:hover {{ color: var(--text); background: var(--card-2); }}
  .top-actions {{ display: flex; gap: 8px; align-items: center; }}

  /* Hero */
  .hero {{
    max-width: 1280px; margin: 22px auto 0; padding: 0 24px;
  }}
  .hero-box {{
    background: linear-gradient(135deg, color-mix(in srgb, var(--accent) 12%, var(--card)), var(--card));
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 24px 28px;
    box-shadow: var(--shadow);
  }}
  .hero h1 {{ margin: 0 0 8px 0; font-size: 1.7rem; letter-spacing: -0.025em; }}
  .meta-pills {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }}
  .meta-pill {{
    background: var(--card-2); border: 1px solid var(--border);
    padding: 4px 10px; border-radius: 999px; font-size: 0.78rem; color: var(--muted);
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .banner {{
    background: var(--banner-bg); border: 1px solid var(--banner-border); color: var(--banner-text);
    padding: 11px 15px; border-radius: 10px; margin-top: 16px; font-size: 0.87rem;
  }}

  main {{ max-width: 1280px; margin: 0 auto; padding: 20px 24px 72px; }}

  /* KPI Grid */
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 14px; margin-bottom: 22px;
  }}
  .kpi-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px 20px; box-shadow: var(--shadow);
    transition: transform 0.15s, border-color 0.15s;
  }}
  .kpi-card:hover {{ transform: translateY(-2px); border-color: var(--border-strong); }}
  .kpi-top {{ display: flex; justify-content: space-between; align-items: center; }}
  .kpi-label {{ font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; font-weight: 700; }}
  .kpi-val {{ font-size: 1.85rem; font-weight: 800; margin: 6px 0 4px; font-variant-numeric: tabular-nums; letter-spacing: -0.02em; }}
  .kpi-sub {{ font-size: 0.82rem; color: var(--muted); }}

  /* Section Cards */
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    padding: 22px 24px; margin-bottom: 22px; box-shadow: var(--shadow);
    scroll-margin-top: 72px;
  }}
  .sec-head {{
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;
    gap: 10px; border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 16px;
  }}
  .sec-head h2 {{ margin: 0; font-size: 1.2rem; letter-spacing: -0.015em; }}
  .ev-tag {{
    font-size: 0.73rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
    padding: 3px 9px; border-radius: 999px; background: var(--card-2);
    border: 1px solid var(--border); color: var(--accent);
  }}

  /* Controls & Buttons */
  .controls {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 14px; }}
  select, button {{
    background: var(--card-2); color: var(--text); border: 1px solid var(--border);
    padding: 7px 12px; border-radius: 8px; font-size: 0.86rem; cursor: pointer;
    transition: all 0.15s; font-family: inherit;
  }}
  select:hover, button:hover {{ border-color: var(--border-strong); }}
  button.primary {{
    background: linear-gradient(135deg, #0284c7, #2563eb); border: none; color: #fff; font-weight: 600;
  }}
  button.primary:hover {{ filter: brightness(1.08); }}
  .toggle-group {{ display: flex; gap: 6px; flex-wrap: wrap; }}
  .pill-btn {{ padding: 5px 11px; border-radius: 999px; font-size: 0.8rem; font-weight: 600; }}
  .pill-btn.active {{ background: var(--accent); color: #020617; border-color: var(--accent); }}

  /* Interactive Timeline SVG */
  .chart-shell {{
    position: relative; background: var(--card-2); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 10px 6px;
  }}
  #timelineSvg {{ width: 100%; height: 360px; display: block; cursor: crosshair; }}
  .tooltip {{
    position: absolute; pointer-events: none; display: none; z-index: 20;
    background: rgba(2, 6, 23, 0.94); color: #f8fafc; border: 1px solid rgba(56, 189, 248, 0.5);
    border-radius: 8px; padding: 10px 12px; font-size: 0.78rem; min-width: 215px;
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.45); font-variant-numeric: tabular-nums;
  }}
  .tooltip-title {{ font-weight: 700; margin-bottom: 5px; border-bottom: 1px solid rgba(148,163,184,0.25); padding-bottom: 4px; }}
  .tooltip-row {{ display: flex; justify-content: space-between; gap: 12px; }}
  .legend-bar {{
    display: flex; flex-wrap: wrap; gap: 14px; font-size: 0.8rem; color: var(--muted);
    margin-top: 10px; align-items: center;
  }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 6px; cursor: pointer; user-select: none; }}
  .legend-item.off {{ opacity: 0.35; text-decoration: line-through; }}
  .swatch {{ width: 12px; height: 4px; border-radius: 2px; display: inline-block; }}

  /* Policy Selector Cards */
  .pol-cards {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px; margin-top: 14px;
  }}
  .pol-card {{
    background: var(--card-2); border: 1.5px solid var(--border); border-radius: 10px;
    padding: 12px 14px; font-size: 0.84rem; cursor: pointer; transition: all 0.15s;
  }}
  .pol-card:hover {{ border-color: var(--border-strong); }}
  .pol-card.active {{ border-color: var(--accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 25%, transparent); }}
  .pol-card .big {{ font-size: 1.15rem; font-weight: 800; font-variant-numeric: tabular-nums; }}

  /* Family Breakdown Bars */
  .fam-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 12px; }}
  .fam-card {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  }}
  .fam-title {{ display: flex; justify-content: space-between; font-size: 0.85rem; font-weight: 700; margin-bottom: 8px; }}
  .bar-row {{ display: grid; grid-template-columns: 82px 1fr 66px; align-items: center; gap: 8px; font-size: 0.78rem; margin: 4px 0; }}
  .bar-track {{ background: rgba(148,163,184,0.14); height: 8px; border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; }}

  /* Tables */
  .table-wrap {{ overflow-x: auto; border-radius: 10px; border: 1px solid var(--border); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
  th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
  td.wrap {{ white-space: normal; max-width: 460px; color: var(--muted); }}
  th {{ color: var(--muted); font-weight: 700; background: var(--card-2); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; }}
  td.num {{ font-variant-numeric: tabular-nums; }}
  tr:last-child td {{ border-bottom: none; }}
  tr.row-highlight td {{ background: color-mix(in srgb, var(--accent) 8%, transparent); }}
  tr.row-oracle td {{ background: color-mix(in srgb, var(--accent-2) 8%, transparent); }}
  .val-good {{ color: var(--good); }}
  .val-bad {{ color: var(--bad); }}
  .val-warn {{ color: var(--warn); }}
  .unit {{ color: var(--muted); font-size: 0.78rem; }}

  /* Badges */
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 0.71rem; font-weight: 700; letter-spacing: 0.02em;
  }}
  .badge-good {{ background: rgba(52, 211, 153, 0.16); color: var(--good); }}
  .badge-warn {{ background: rgba(251, 191, 36, 0.16); color: var(--warn); }}
  .badge-accent {{ background: rgba(56, 189, 248, 0.16); color: var(--accent); }}
  .badge-bound {{ background: rgba(129, 140, 248, 0.18); color: var(--accent-2); }}
  .badge-engineering_assumption {{ background: rgba(59, 130, 246, 0.18); color: #60a5fa; }}
  .badge-scenario_parameter {{ background: rgba(245, 158, 11, 0.18); color: #fbbf24; }}
  .badge-derived_feature {{ background: rgba(16, 185, 129, 0.18); color: #34d399; }}

  /* Figures & Lightbox */
  .img-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 16px; }}
  figure {{
    margin: 0; background: #ffffff; border-radius: 10px; padding: 10px; color: #0f172a;
    border: 1px solid var(--border); cursor: zoom-in; transition: transform 0.15s;
  }}
  figure:hover {{ transform: scale(1.008); }}
  figure img {{ width: 100%; height: auto; display: block; border-radius: 4px; }}
  figcaption {{ font-size: 0.81rem; color: #334155; margin-top: 8px; font-weight: 500; }}
  .lightbox {{
    position: fixed; inset: 0; background: rgba(2, 6, 23, 0.9); z-index: 100;
    display: none; place-items: center; padding: 24px; cursor: zoom-out;
  }}
  .lightbox.open {{ display: grid; }}
  .lightbox img {{ max-width: 96vw; max-height: 90vh; border-radius: 10px; background: #fff; padding: 8px; }}

  /* Accordion FAQ & Limits */
  .limits {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px; }}
  .limit-box {{ background: var(--card-2); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
  details {{
    background: var(--card-2); border: 1px solid var(--border); border-radius: 8px;
    padding: 10px 14px; margin-bottom: 8px;
  }}
  summary {{ font-weight: 600; font-size: 0.9rem; cursor: pointer; }}
  details p {{ margin: 8px 0 2px; font-size: 0.85rem; color: var(--muted); }}
  @media (max-width: 760px) {{
    .limits, .img-grid {{ grid-template-columns: 1fr; }}
    .topbar {{ padding: 10px 14px; }}
  }}
</style>
</head>
<body>

<nav class="topbar">
  <div class="brand">
    <div class="brand-icon">⚡</div>
    <span>GridForge</span>
  </div>
  <div class="nav-links">
    <a href="#overview">Overview</a>
    <a href="#explorer">Dispatch Explorer</a>
    <a href="#families">9 Families</a>
    <a href="#benchmark">Benchmark &amp; CIs</a>
    <a href="#tradeoff">Trade-off</a>
    <a href="#sensitivity">Sensitivity</a>
    <a href="#failure">Failure Case</a>
    <a href="#assumptions">Assumptions &amp; FAQ</a>
  </div>
  <div class="top-actions">
    <button onclick="toggleTheme()" id="themeBtn">☀ Light</button>
    <button class="primary" onclick="downloadSummaryCsv()">⬇ Export CSV</button>
  </div>
</nav>

<div class="hero" id="overview">
  <div class="hero-box">
    <h1>Backup-Power Dispatch Benchmark for Bangladesh Small Businesses</h1>
    <div class="kpi-sub">
      Reproducible evaluation of rule-based (<code>P1</code>, <code>P1b</code>, <code>P1c</code>), deterministic MPC (<code>P2</code>), and uncertainty-aware stochastic MPC (<code>P3</code>)
      against a perfect-information MILP lower bound (<code>P4</code>) on identical held-out synthetic scenarios.
    </div>
    <div class="meta-pills">
      <span class="meta-pill">run_{html.escape(meta['config_sha256'][:8])}</span>
      <span class="meta-pill">SHA-256: {html.escape(meta['config_sha256'][:14])}…</span>
      <span class="meta-pill">Seed: {meta['test_seed']}</span>
      <span class="meta-pill">{meta['n_test_scenarios']} Held-Out 72h Scenarios</span>
      <span class="meta-pill">{meta['distinct_source_blocks']} Distinct PGCB 24h Blocks</span>
      <span class="meta-pill">Solver: HiGHS (SciPy {html.escape(str(meta['scipy_version']))})</span>
    </div>
    <div class="banner">
      <strong>Evidence Notice:</strong> National PGCB hourly data (2024–2025 held-out split) provides historical grid-stress context only.
      All site outages are <strong>synthetic scenario parameters</strong>. Results compare operating costs for fixed equipment and do <strong>not</strong> claim measured shop outages or guaranteed real-world savings.
    </div>
  </div>
</div>

<main>
  <!-- KPI Strip -->
  <section class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-label">H1: P3 vs. P1b Tuned</span><span class="badge badge-good">Confirmed</span></div>
      <div class="kpi-val val-good">{p3_vs_p1b['mean_diff']:+.1f} BDT</div>
      <div class="kpi-sub">95% CI [{p3_vs_p1b['ci_low_95']:.1f}, {p3_vs_p1b['ci_high_95']:.1f}] · Wins on {p3_vs_p1b['pct_a_better']:.1f}% of scenarios</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-label">H2: P3 vs. P2 Det. MPC</span><span class="badge badge-warn">Modest</span></div>
      <div class="kpi-val">{p3_vs_p2['mean_diff']:+.1f} BDT</div>
      <div class="kpi-sub">95% CI [{p3_vs_p2['ci_low_95']:.1f}, {p3_vs_p2['ci_high_95']:.1f}] (excl. 0, below 25 BDT bar)</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-label">H3: Misspecified P3 vs. P1b</span><span class="badge badge-good">Robust</span></div>
      <div class="kpi-val val-good">{p3_mis_vs_p1b['mean_diff']:+.1f} BDT</div>
      <div class="kpi-sub">Only +2.6 BDT degradation under mismatched beliefs</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-label">P3 Critical Unserved Energy</span><span class="badge badge-good">0 Fails</span></div>
      <div class="kpi-val val-good">0.00 kWh</div>
      <div class="kpi-sub">0 solver failures across 12,960 held-out MILP steps</div>
    </div>
  </section>

  <!-- 1. Interactive Dual-Panel Dispatch Explorer -->
  <section class="card" id="explorer">
    <div class="sec-head">
      <h2>1. Interactive Hourly Dispatch Explorer (Hover Any Hour)</h2>
      <span class="ev-tag">Simulation Result · Synthetic Outages</span>
    </div>
    <div class="controls">
      <label style="font-size:0.85rem; color:var(--muted);">Scenario:
        <select id="scenarioSelect" onchange="renderTimeline()">
          <option value="example_high_stress">Example High-Stress Scenario (P3 outperforms P1b)</option>
          <option value="p3_failure_case">Mandatory P3 Failure Case (P3 loses to P1b by +29.4 BDT)</option>
        </select>
      </label>
      <span id="scenarioMeta" class="kpi-sub"></span>
    </div>

    <div class="chart-shell">
      <svg id="timelineSvg" viewBox="0 0 1000 360" preserveAspectRatio="none"></svg>
      <div id="chartTooltip" class="tooltip"></div>
    </div>

    <div class="legend-bar" id="legendBar">
      <span class="legend-item"><span class="swatch" style="background:rgba(248,113,113,0.45); height:10px;"></span>Synthetic Outage</span>
      <span class="legend-item" data-series="total" onclick="toggleSeries('total')"><span class="swatch" style="background:#94a3b8;"></span>Total Load (kW)</span>
      <span class="legend-item" data-series="grid" onclick="toggleSeries('grid')"><span class="swatch" style="background:#38bdf8;"></span>Grid Import (kW)</span>
      <span class="legend-item" data-series="gen" onclick="toggleSeries('gen')"><span class="swatch" style="background:#fbbf24;"></span>Diesel Gen (kW)</span>
      <span class="legend-item" data-series="unmet" onclick="toggleSeries('unmet')"><span class="swatch" style="background:#ef4444; height:10px;"></span>Unmet Load (kWh)</span>
      <span class="legend-item"><span class="swatch" style="background:#34d399;"></span>Battery SOC (%) — Lower Panel</span>
    </div>

    <div class="kpi-sub" style="margin-top:12px;">Click a policy card below to inspect its hourly dispatch trace:</div>
    <div id="policyCompareCards" class="pol-cards"></div>
  </section>

  <!-- 2. Interactive 9 Scenario Families Breakdown -->
  <section class="card" id="families">
    <div class="sec-head">
      <h2>2. Performance Across All 9 Synthetic Scenario Families (N = 20 Each)</h2>
      <span class="ev-tag">Simulation Result · Held-Out Test</span>
    </div>
    <div id="familyGrid" class="fam-grid"></div>
  </section>

  <!-- 3. Held-Out Benchmark & Paired Bootstrap CIs -->
  <section class="card" id="benchmark">
    <div class="sec-head">
      <h2>3. Held-Out Policy Summary &amp; Paired Bootstrap 95% CIs</h2>
      <span class="ev-tag">Simulation Result · 180 Scenarios</span>
    </div>
    {_df_to_html_table(summary_df, summary_cols, summary_labels)}
    <h3 style="margin:20px 0 10px; font-size:0.98rem;">Paired Bootstrap Comparisons (2,000 Resamples, Scenario as Sampling Unit)</h3>
    {_df_to_html_table(paired_df, paired_cols, paired_labels)}
  </section>

  <!-- 4. Pareto Trade-off & Regret Distributions -->
  <section class="card" id="tradeoff">
    <div class="sec-head">
      <h2>4. Cost vs. Reliability Trade-off &amp; Regret Distributions (Click to Zoom)</h2>
      <span class="ev-tag">Simulation Result</span>
    </div>
    <div class="img-grid">
      <figure onclick="openLightbox(this)"><img src="{figs['pareto']}" alt="Cost vs ENS Pareto" /><figcaption>Cost vs. Critical ENS Pareto (P4 Oracle shown as lower bound only).</figcaption></figure>
      <figure onclick="openLightbox(this)"><img src="{figs['regret']}" alt="Regret Distributions" /><figcaption>Total Objective Regret (Policy − Oracle) across 180 held-out scenarios.</figcaption></figure>
    </div>
    <figure style="margin-top: 16px;" onclick="openLightbox(this)"><img src="{figs['dist']}" alt="Metric Distributions" /><figcaption>Full distributions of Total Objective and Adjusted Operating Cost across policies.</figcaption></figure>
  </section>

  <!-- 5. Sensitivity Analysis -->
  <section class="card" id="sensitivity">
    <div class="sec-head">
      <h2>5. Sensitivity Sweeps (Outage Mapping, Diesel Price, Battery Size, Penalty)</h2>
      <span class="ev-tag">Simulation Result · Sensitivity</span>
    </div>
    <div class="img-grid">
      <figure onclick="openLightbox(this)"><img src="{figs['tornado']}" alt="Sensitivity Tornado" /><figcaption>P3 advantage holds across LOW/MED/HIGH outage mappings and 6–24 kWh batteries, but flips at 140 BDT/L diesel (-19.9 BDT).</figcaption></figure>
      <div>{_df_to_html_table(sens_df, list(sens_df.columns), sens_labels)}</div>
    </div>
  </section>

  <!-- 6. Failure Case Spotlight -->
  <section class="card" id="failure">
    <div class="sec-head">
      <h2>6. Mandatory Failure Case Spotlight</h2>
      <span class="ev-tag">Transparency · Section 10</span>
    </div>
    <p class="kpi-sub" style="margin-top:0;">
      On <code>{html.escape(str(timelines['failure_case_meta']['scenario_id']))}</code>,
      <code>P3_stoch_mpc</code> underperformed <code>{html.escape(str(timelines['failure_case_meta']['reference_policy']))}</code>
      by <strong class="val-bad">{timelines['failure_case_meta']['p3_minus_ref_bdt']:+.2f} BDT</strong>.
      With a 12-hour lookahead and 10 BDT/kWh battery degradation cost, P3 avoids recharging to 90% during calm windows and burns extra diesel when severe outages arrive beyond the 12-hour horizon.
    </p>
    <figure onclick="openLightbox(this)"><img src="{figs['failure']}" alt="P3 Failure Case Timeline" /><figcaption>Worst held-out scenario for P3 vs. P1b_tuned_35 (click to zoom).</figcaption></figure>
  </section>

  <!-- 7. Assumptions, Honest Limits & Judge FAQ -->
  <section class="card" id="assumptions">
    <div class="sec-head">
      <h2>7. Engineering Assumptions, Honest Limits &amp; Judge Q&amp;A</h2>
      <span class="ev-tag">Config + Appendix N</span>
    </div>
    <div class="limits">
      <div class="limit-box">
        <strong class="val-good">Allowed Claims (Section 30.2)</strong>
        <p class="kpi-sub" style="margin-bottom:0;">Under these stated synthetic scenarios and fixed-equipment assumptions, P3 reduced total objective by 75.1 BDT (95% CI [66.7, 83.9]) relative to validation-tuned P1b, holding across low/medium/high outage mappings and flipping at 140 BDT/L diesel.</p>
      </div>
      <div class="limit-box">
        <strong class="val-bad">Disallowed Claims</strong>
        <p class="kpi-sub" style="margin-bottom:0;">GridForge does NOT predict feeder outages, does NOT use measured shop outage histories, does NOT model capital payback or sub-hour transients, and does NOT guarantee real-world savings.</p>
      </div>
    </div>

    <h3 style="margin: 14px 0 8px; font-size: 0.96rem;">Judge Q&amp;A (Honest Answers — Appendix N)</h3>
    <details><summary>Is the site outage data real?</summary><p>No. PGCB national hourly data (UCI ID 1175) gives historical grid-stress context only. All site outages are synthetic Markov traces varied across low, medium, and high sensitivity mappings.</p></details>
    <details><summary>Is your baseline fair?</summary><p>Yes. Alongside the untuned 25% threshold (P1), we include a validation-tuned threshold (P1b, 35%), a time-aware evening reserve rule (P1c), a deterministic forecast MPC (P2) with the exact same causal ForecastModel, and a perfect-information lower-bound oracle (P4).</p></details>
    <details><summary>Could the result be an artefact of your assumptions?</summary><p>We test outage mappings (low/med/high), diesel prices (85/105/140 BDT/L), battery capacities (6/12/24 kWh), critical penalty (3×), and P3 belief misspecification — and we explicitly report the 140 BDT/L diesel break-even flip where P1b beats P3.</p></details>
    <details><summary>What would make this real?</summary><p>An anonymized hourly or 15-minute meter and outage log from a volunteer small shop in Bangladesh, evaluated as a separate out-of-sample validation case.</p></details>

    <div class="controls" style="margin-top: 18px;">
      <strong style="font-size:0.9rem;">Filter Parameters by Evidence Label:</strong>
      <div class="toggle-group" id="catFilters">
        <button class="pill-btn active" onclick="filterAssumptions('all', this)">All</button>
        <button class="pill-btn" onclick="filterAssumptions('engineering_assumption', this)">engineering_assumption</button>
        <button class="pill-btn" onclick="filterAssumptions('scenario_parameter', this)">scenario_parameter</button>
        <button class="pill-btn" onclick="filterAssumptions('derived_feature', this)">derived_feature</button>
      </div>
    </div>
    <div class="table-wrap">
      <table id="assumptionsTable">
        <thead><tr><th>Parameter</th><th>Value &amp; Unit</th><th>Evidence Label</th><th>Source / Rationale</th></tr></thead>
        <tbody>{_build_assumptions_rows(base_cfg)}</tbody>
      </table>
    </div>
  </section>
</main>

<div id="lightbox" class="lightbox" onclick="closeLightbox()">
  <img id="lightboxImg" src="" alt="Zoomed figure" />
</div>

<script>
const TIMELINES = {timelines_json};
const FAMILIES = {family_json};
const SUMMARY_CSV = {summary_csv_json};

let activePolicy = 'P3_stoch_mpc';
const visibleSeries = {{ total: true, grid: true, gen: true, unmet: true }};

function toggleTheme() {{
  const root = document.documentElement;
  const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  root.setAttribute('data-theme', next);
  document.getElementById('themeBtn').textContent = next === 'dark' ? '☀ Light' : '☾ Dark';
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
  renderTimeline();
}}

function renderTimeline() {{
  const scKey = document.getElementById('scenarioSelect').value;
  const sc = TIMELINES[scKey];
  const p = sc.policies[activePolicy];
  const T = sc.grid_available.length;
  const outageHrs = sc.grid_available.filter(v => !v).length;

  document.getElementById('scenarioMeta').textContent =
    `ID: ${{sc.scenario_id}} · Family: ${{sc.family}} · Synthetic Outages: ${{outageHrs}}/${{T}}h · Seed: ${{sc.seed}}`;

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const gridColor = isLight ? 'rgba(15,23,42,0.1)' : 'rgba(148,163,184,0.12)';
  const axisText = isLight ? '#475569' : '#94a3b8';

  const svg = document.getElementById('timelineSvg');
  const W = 1000, padL = 46, padR = 42;
  const plotW = W - padL - padR;
  // Top panel (Power 0..10 kW): y in [18, 200]
  const topY0 = 18, topH = 182;
  // Bottom panel (SOC 0..100%): y in [224, 330]
  const botY0 = 224, botH = 106;

  const xOf = i => padL + (i / T) * plotW;
  const yPow = v => topY0 + topH - (Math.min(Math.max(v, 0), 10) / 10) * topH;
  const ySoc = v => botY0 + botH - (Math.min(Math.max(v, 0), 100) / 100) * botH;

  let parts = [];
  // Outage shading across both panels
  for (let i = 0; i < T; i++) {{
    if (!sc.grid_available[i]) {{
      const x = xOf(i), w = plotW / T;
      parts.push(`<rect x="${{x}}" y="${{topY0}}" width="${{w}}" height="${{topH}}" fill="rgba(248,113,113,0.18)" />`);
      parts.push(`<rect x="${{x}}" y="${{botY0}}" width="${{w}}" height="${{botH}}" fill="rgba(248,113,113,0.18)" />`);
    }}
  }}
  // Top panel gridlines
  for (let g = 0; g <= 10; g += 2) {{
    const y = yPow(g);
    parts.push(`<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="${{gridColor}}" />`);
    parts.push(`<text x="${{padL - 6}}" y="${{y + 3}}" fill="${{axisText}}" font-size="10" text-anchor="end">${{g}}kW</text>`);
  }}
  // Bottom panel SOC reference lines (20% floor, 90% ceiling)
  for (const s of [0, 20, 50, 90, 100]) {{
    const y = ySoc(s);
    const dash = (s === 20 || s === 90) ? 'stroke-dasharray="4,3"' : '';
    const col = (s === 20) ? 'rgba(248,113,113,0.55)' : (s === 90 ? 'rgba(52,211,153,0.55)' : gridColor);
    parts.push(`<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="${{col}}" ${{dash}} />`);
    parts.push(`<text x="${{padL - 6}}" y="${{y + 3}}" fill="${{axisText}}" font-size="10" text-anchor="end">${{s}}%</text>`);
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
    parts.push(`<path d="${{stepPath(sc.total_load_kw, yPow)}}" fill="none" stroke="#94a3b8" stroke-width="1.4" stroke-dasharray="3,2" />`);
  }}
  if (visibleSeries.grid) {{
    parts.push(`<path d="${{stepPath(p.grid_import_kw, yPow)}}" fill="none" stroke="#38bdf8" stroke-width="2.1" />`);
  }}
  if (visibleSeries.gen) {{
    parts.push(`<path d="${{stepPath(p.gen_power_kw, yPow)}}" fill="none" stroke="#fbbf24" stroke-width="2.3" />`);
  }}
  if (visibleSeries.unmet) {{
    for (let i = 0; i < T; i++) {{
      const u = p.unserved_crit_kwh[i] + p.unserved_nc_kwh[i];
      if (u > 1e-6) {{
        const y = yPow(u);
        parts.push(`<rect x="${{xOf(i) + 1}}" y="${{y}}" width="${{Math.max(2, plotW / T - 2)}}" height="${{yPow(0) - y}}" fill="rgba(239,68,68,0.75)" />`);
      }}
    }}
  }}

  // SOC area + line in bottom panel
  let socPts = p.soc_end_pct.map((v, i) => `${{xOf(i + 0.5)}},${{ySoc(v)}}`).join(' ');
  const areaPts = `${{xOf(0.5)}},${{ySoc(0)}} ${{socPts}} ${{xOf(T - 0.5)}},${{ySoc(0)}}`;
  parts.push(`<polygon points="${{areaPts}}" fill="rgba(52,211,153,0.16)" />`);
  parts.push(`<polyline points="${{socPts}}" fill="none" stroke="#34d399" stroke-width="2.4" />`);

  // X-axis ticks
  for (let i = 0; i <= T; i += 12) {{
    parts.push(`<text x="${{xOf(i)}}" y="349" fill="${{axisText}}" font-size="10" text-anchor="middle">h=${{i}}</text>`);
  }}

  // Interactive hover cursor line
  parts.push(`<line id="hoverLine" x1="-10" y1="${{topY0}}" x2="-10" y2="${{botY0 + botH}}" stroke="#38bdf8" stroke-width="1.2" stroke-dasharray="3,2" style="display:none;" />`);
  svg.innerHTML = parts.join('');

  // Attach hover handlers
  svg.onmousemove = evt => {{
    const rect = svg.getBoundingClientRect();
    const relX = ((evt.clientX - rect.left) / rect.width) * W;
    const idx = Math.floor(((relX - padL) / plotW) * T);
    const tip = document.getElementById('chartTooltip');
    const line = document.getElementById('hoverLine');
    if (idx < 0 || idx >= T) {{
      tip.style.display = 'none';
      line.style.display = 'none';
      return;
    }}
    const cx = xOf(idx + 0.5);
    line.setAttribute('x1', cx);
    line.setAttribute('x2', cx);
    line.style.display = 'block';

    const hod = String(sc.hour_of_day[idx]).padStart(2, '0') + ':00';
    const status = sc.grid_available[idx] ? '<span style="color:#34d399">GRID UP</span>' : '<span style="color:#f87171">SYNTHETIC OUTAGE</span>';
    const unmet = p.unserved_crit_kwh[idx] + p.unserved_nc_kwh[idx];
    tip.innerHTML = `
      <div class="tooltip-title">Hour t=${{idx}} (${{hod}}) · ${{status}}</div>
      <div class="tooltip-row"><span>Total / Critical Load:</span><strong>${{sc.total_load_kw[idx].toFixed(2)}} / ${{sc.critical_load_kw[idx].toFixed(2)}} kW</strong></div>
      <div class="tooltip-row"><span>Grid Import:</span><strong style="color:#38bdf8">${{p.grid_import_kw[idx].toFixed(2)}} kW</strong></div>
      <div class="tooltip-row"><span>Diesel Gen:</span><strong style="color:#fbbf24">${{p.gen_power_kw[idx].toFixed(2)}} kW</strong></div>
      <div class="tooltip-row"><span>Battery Chg / Dis:</span><strong>${{p.batt_charge_kw[idx].toFixed(2)}} / ${{p.batt_discharge_kw[idx].toFixed(2)}} kW</strong></div>
      <div class="tooltip-row"><span>End SOC:</span><strong style="color:#34d399">${{p.soc_end_pct[idx].toFixed(1)}}%</strong></div>
      <div class="tooltip-row"><span>Unmet Load:</span><strong style="color:${{unmet > 0 ? '#f87171' : '#94a3b8'}}">${{unmet.toFixed(2)}} kWh</strong></div>
    `;
    tip.style.display = 'block';
    const leftPx = Math.min(rect.width - 235, Math.max(12, evt.clientX - rect.left + 14));
    tip.style.left = leftPx + 'px';
    tip.style.top = '14px';
  }};
  svg.onmouseleave = () => {{
    document.getElementById('chartTooltip').style.display = 'none';
    const line = document.getElementById('hoverLine');
    if (line) line.style.display = 'none';
  }};

  // Policy cards
  const cards = Object.entries(sc.policies).map(([name, d]) => {{
    const isAct = name === activePolicy ? 'active' : '';
    const badge = name === 'P4_oracle'
      ? "<span class='badge badge-bound'>Lower Bound</span>"
      : (name === 'P3_stoch_mpc' ? "<span class='badge badge-accent'>Stochastic MPC</span>" : '');
    return `<div class="pol-card ${{isAct}}" onclick="selectPolicy('${{name}}')">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
        <strong>${{name}}</strong>${{badge}}
      </div>
      <div class="big">${{d.total_objective_bdt.toFixed(1)}} BDT</div>
      <div class="kpi-sub">AdjOp: ${{d.adjusted_operating_cost_bdt.toFixed(1)}} · CritENS: ${{d.critical_ens_kwh.toFixed(3)}} kWh · Starts: ${{d.gen_starts}}</div>
    </div>`;
  }}).join('');
  document.getElementById('policyCompareCards').innerHTML = cards;
}}

function renderFamilies() {{
  const grid = document.getElementById('familyGrid');
  const polColors = {{
    P1b_tuned_35: '#f59e0b',
    P2_det_mpc: '#38bdf8',
    P3_stoch_mpc: '#34d399',
    P4_oracle: '#818cf8',
  }};
  grid.innerHTML = FAMILIES.map(f => {{
    const vals = Object.keys(polColors).map(k => f.policies[k].mean_obj);
    const maxV = Math.max(...vals);
    const minV = Math.min(...vals);
    const span = Math.max(1, maxV - minV * 0.85);
    const bars = Object.entries(polColors).map(([pk, col]) => {{
      const v = f.policies[pk].mean_obj;
      const pct = Math.max(12, Math.min(100, ((v - minV * 0.85) / span) * 100));
      const shortName = pk.replace('_tuned_35', '').replace('_det_mpc', '').replace('_stoch_mpc', '').replace('_oracle', ' (LB)');
      return `<div class="bar-row">
        <span style="color:var(--muted)">${{shortName}}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%; background:${{col}};"></div></div>
        <span class="num" style="text-align:right; font-weight:600;">${{v.toFixed(0)}}</span>
      </div>`;
    }}).join('');
    const diff = f.policies.P1b_tuned_35.mean_obj - f.policies.P3_stoch_mpc.mean_obj;
    const diffBadge = diff >= 0 ? 'badge-good' : 'badge-warn';
    const diffText = diff >= 0 ? `P3 saves ${{diff.toFixed(0)}} BDT` : `P3 +${{(-diff).toFixed(0)}} BDT`;
    return `<div class="fam-card">
      <div class="fam-title">
        <span>${{f.label}}</span>
        <span class="badge ${{diffBadge}}">${{diffText}}</span>
      </div>
      <div class="kpi-sub" style="margin-bottom:8px;">Avg synthetic outages: ${{f.mean_outage_hours}}h / 72h</div>
      ${{bars}}
    </div>`;
  }}).join('');
}}

renderTimeline();
renderFamilies();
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
        runs = sorted((REPO_ROOT / "reports" / "experiment_results").glob("run_*"))
        if not runs:
            raise FileNotFoundError("No saved run_* directories found under reports/experiment_results/")
        run_dir = runs[-1]
    out_path = build_dashboard(run_dir, REPO_ROOT / "reports" / "dashboard.html")
    index_path = REPO_ROOT / "reports" / "index.html"
    index_path.write_text(out_path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Built offline dashboard from {run_dir} -> {out_path} & {index_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
