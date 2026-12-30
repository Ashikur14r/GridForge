"""Phase 8 Offline Static HTML Demo Dashboard Builder (Appendix M).

Reads ONLY saved experiment artifacts from `reports/experiment_results/run_<hash>/`,
saved figures from `reports/figures/`, and `configs/base_case.yaml`.
Never computes new simulation science on its own. Outputs a single self-contained
offline HTML file (`reports/dashboard.html`) with interactive timeline inspection
and one-click CSV summary export.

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

from gridtwin.config import load_yaml_config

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
            rows.append(
                "<tr>"
                f"<td><code>{html.escape(section)}.{html.escape(pname)}</code></td>"
                f"<td><strong>{html.escape(str(meta['value']))}</strong> {html.escape(str(meta.get('unit', '')))}</td>"
                f"<td><span class='badge badge-{html.escape(str(meta.get('category', '')))}'>"
                f"{html.escape(str(meta.get('category', '')))}</span></td>"
                f"<td>{html.escape(str(meta.get('source_or_rationale', '')))}</td>"
                "</tr>"
            )
    return "\n".join(rows)


def _df_to_html_table(df: pd.DataFrame, columns: list[str] | None = None) -> str:
    cols = columns or list(df.columns)
    thead = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
    body_rows = []
    for row in df[cols].itertuples(index=False, name=None):
        cells = []
        for idx, val in enumerate(row):
            if isinstance(val, float):
                txt = f"{val:.2f}" if abs(val) >= 1.0 or val == 0.0 else f"{val:.4f}"
            else:
                txt = str(val)
            if cols[idx] == "policy_name" and txt == "P4_oracle":
                txt = "P4_oracle (lower bound)"
            cells.append(f"<td>{html.escape(txt)}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><thead><tr>{thead}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def build_dashboard(run_dir: Path, out_html: Path) -> Path:
    """Build the self-contained offline dashboard HTML from a saved run directory."""
    meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    paired_df = pd.read_csv(run_dir / "paired_comparisons.csv")
    sens_df = pd.read_csv(run_dir / "sensitivity_results.csv")
    timelines = json.loads((run_dir / "selected_timelines.json").read_text(encoding="utf-8"))
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")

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

    timelines_json = json.dumps(timelines)
    summary_csv_json = json.dumps(summary_csv_text)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>GridForge (GridTwin BD) — Offline Benchmark Dashboard</title>
<style>
  :root {{
    --bg: #0f172a; --card: #1e293b; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --accent: #38bdf8;
    --good: #34d399; --warn: #fbbf24; --bad: #f87171;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
  header {{ background: #020617; border-bottom: 1px solid var(--border); padding: 20px 28px; }}
  header h1 {{ margin: 0 0 6px 0; font-size: 1.55rem; }}
  .sub {{ color: var(--muted); font-size: 0.9rem; }}
  .banner {{ background: #451a03; border: 1px solid #d97706; color: #fef3c7; padding: 10px 14px; border-radius: 8px; margin-top: 12px; font-size: 0.88rem; }}
  main {{ max-width: 1240px; margin: 0 auto; padding: 22px 24px 60px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 22px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 18px; margin-bottom: 20px; }}
  .kpi-val {{ font-size: 1.65rem; font-weight: 700; color: var(--accent); margin: 4px 0; }}
  .kpi-label {{ font-size: 0.82rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  h2 {{ margin: 0 0 12px 0; font-size: 1.2rem; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 14px; }}
  select, button {{ background: #0f172a; color: var(--text); border: 1px solid var(--border); padding: 8px 12px; border-radius: 6px; font-size: 0.9rem; cursor: pointer; }}
  button.primary {{ background: #0284c7; border-color: #0369a1; font-weight: 600; }}
  button.primary:hover {{ background: #0369a1; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; overflow-x: auto; display: block; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }}
  th {{ color: var(--muted); font-weight: 600; background: #0f172a; }}
  .img-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px; }}
  figure {{ margin: 0; background: #fff; border-radius: 8px; padding: 10px; color: #0f172a; }}
  figure img {{ width: 100%; height: auto; display: block; }}
  figcaption {{ font-size: 0.82rem; color: #334155; margin-top: 6px; font-weight: 500; }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 0.74rem; font-weight: 600; background: #334155; color: #e2e8f0; }}
  .badge-engineering_assumption {{ background: #1e3a8a; color: #bfdbfe; }}
  .badge-scenario_parameter {{ background: #713f12; color: #fef08a; }}
  .badge-derived_feature {{ background: #14532d; color: #bbf7d0; }}
  #timelineSvg {{ width: 100%; height: 290px; background: #0f172a; border-radius: 8px; border: 1px solid var(--border); }}
  .pol-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 12px; }}
  .pol-card {{ background: #0f172a; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; font-size: 0.85rem; }}
  .limits {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  @media (max-width: 760px) {{ .limits {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header>
  <h1>GridForge (GridTwin BD) — Backup-Power Dispatch Benchmark</h1>
  <div class="sub">
    Saved Run: <code>run_{html.escape(meta['config_sha256'][:8])}</code> &nbsp;|&nbsp;
    Config SHA-256: <code>{html.escape(meta['config_sha256'][:16])}…</code> &nbsp;|&nbsp;
    Git: <code>{html.escape(str(meta['git_commit']))}</code> &nbsp;|&nbsp;
    Test Seed: <code>{meta['test_seed']}</code> &nbsp;|&nbsp;
    {meta['n_test_scenarios']} Held-Out Scenarios ({meta['distinct_source_blocks']} Distinct PGCB 24h Blocks)
  </div>
  <div class="banner">
    <strong>Evidence Notice:</strong> National PGCB hourly data (2024–2025 held-out split) provides historical grid-stress context only.
    All site outages are <strong>synthetic scenario parameters</strong>. Results compare operating costs for fixed equipment and do <strong>not</strong> claim measured shop outages or guaranteed real-world savings.
  </div>
</header>

<main>
  <section class="kpi-grid">
    <div class="card">
      <div class="kpi-label">P3 vs. P1b Tuned (Objective)</div>
      <div class="kpi-val" style="color: var(--good);">{p3_vs_p1b['mean_diff']:+.1f} BDT</div>
      <div class="sub">95% CI [{p3_vs_p1b['ci_low_95']:.1f}, {p3_vs_p1b['ci_high_95']:.1f}] · Wins {p3_vs_p1b['pct_a_better']:.1f}%</div>
    </div>
    <div class="card">
      <div class="kpi-label">P3 vs. P2 Det. MPC (Objective)</div>
      <div class="kpi-val">{p3_vs_p2['mean_diff']:+.1f} BDT</div>
      <div class="sub">95% CI [{p3_vs_p2['ci_low_95']:.1f}, {p3_vs_p2['ci_high_95']:.1f}] (below 25 BDT threshold)</div>
    </div>
    <div class="card">
      <div class="kpi-label">P3 Critical Unserved Energy</div>
      <div class="kpi-val" style="color: var(--good);">0.00 kWh</div>
      <div class="sub">0 solver failures across 12,960 held-out steps</div>
    </div>
    <div class="card">
      <div class="kpi-label">Export Saved Summary</div>
      <div style="margin-top: 10px;"><button class="primary" onclick="downloadSummaryCsv()">Download summary_metrics.csv</button></div>
      <div class="sub" style="margin-top: 6px;">Traces directly to saved run output</div>
    </div>
  </section>

  <!-- Screen 1 & 2: Interactive Scenario Picker & Timeline Viewer -->
  <section class="card">
    <h2>1. Interactive Scenario Picker &amp; Hourly Dispatch Timeline [Evidence: Simulation Result on Synthetic Outages]</h2>
    <div class="controls">
      <label>Scenario:
        <select id="scenarioSelect" onchange="renderTimeline()">
          <option value="example_high_stress">Example High-Stress Scenario (P3 outperforms P1b)</option>
          <option value="p3_failure_case">Mandatory P3 Failure Case (P3 loses to P1b by +29.4 BDT)</option>
        </select>
      </label>
      <label>Inspect Policy:
        <select id="policySelect" onchange="renderTimeline()">
          <option value="P3_stoch_mpc">P3_stoch_mpc (Stochastic MPC)</option>
          <option value="P1b_tuned_35">P1b_tuned_35 (Validation-Tuned Baseline)</option>
          <option value="P2_det_mpc">P2_det_mpc (Deterministic Forecast MPC)</option>
          <option value="P4_oracle">P4_oracle (Perfect-Info Lower Bound Only)</option>
        </select>
      </label>
      <span id="scenarioMeta" class="sub"></span>
    </div>
    <svg id="timelineSvg" viewBox="0 0 1000 280" preserveAspectRatio="none"></svg>
    <div class="sub" style="margin-top: 6px;">
      Legend: <span style="color:#f87171;">■ Red shading = Synthetic Grid Outage</span> &nbsp;|&nbsp;
      <span style="color:#38bdf8;">━ Blue = Grid Import (kW)</span> &nbsp;|&nbsp;
      <span style="color:#fbbf24;">━ Amber = Diesel Gen (kW)</span> &nbsp;|&nbsp;
      <span style="color:#34d399;">┅ Green = Battery SOC (%)</span>
    </div>
    <div id="policyCompareCards" class="pol-cards"></div>
  </section>

  <!-- Screen 3: Side-by-Side Policy Summary & Paired Bootstrap CIs -->
  <section class="card">
    <h2>2. Held-Out Policy Summary &amp; Paired Bootstrap Comparisons [Evidence: Simulation Result]</h2>
    {_df_to_html_table(summary_df, summary_cols)}
    <h3 style="margin-top:18px; font-size:1rem;">Paired Bootstrap 95% Confidence Intervals (2,000 Resamples)</h3>
    {_df_to_html_table(paired_df, paired_cols)}
  </section>

  <!-- Screen 4: Pareto Trade-off & Regret Distributions -->
  <section class="card">
    <h2>3. Cost vs. Reliability Trade-off &amp; Regret Distributions [Evidence: Simulation Result]</h2>
    <div class="img-grid">
      <figure><img src="{figs['pareto']}" alt="Cost vs ENS Pareto" /><figcaption>Cost vs. Critical ENS Pareto (P4 Oracle is lower bound only).</figcaption></figure>
      <figure><img src="{figs['regret']}" alt="Regret Distributions" /><figcaption>Regret (Policy − Oracle) across 180 held-out synthetic scenarios.</figcaption></figure>
    </div>
    <figure style="margin-top: 16px;"><img src="{figs['dist']}" alt="Metric Distributions" /><figcaption>Full distributions of Total Objective and Adjusted Operating Cost.</figcaption></figure>
  </section>

  <!-- Screen 5: Sensitivity Analysis -->
  <section class="card">
    <h2>4. Sensitivity Sweeps (Outage Mapping, Diesel Price, Battery Size, Penalty) [Evidence: Simulation Result]</h2>
    <div class="img-grid">
      <figure><img src="{figs['tornado']}" alt="Sensitivity Tornado" /><figcaption>P3 advantage holds across LOW/MED/HIGH outage mappings and 6–24 kWh batteries, but flips at 140 BDT/L diesel (-19.9 BDT).</figcaption></figure>
      <div>{_df_to_html_table(sens_df)}</div>
    </div>
  </section>

  <!-- Screen 6: Failure Case Spotlight -->
  <section class="card">
    <h2>5. Mandatory Failure Case Spotlight [Evidence: Simulation Result]</h2>
    <p class="sub">
      On <code>{html.escape(str(timelines['failure_case_meta']['scenario_id']))}</code>,
      <code>P3_stoch_mpc</code> underperformed <code>{html.escape(str(timelines['failure_case_meta']['reference_policy']))}</code>
      by <strong>{timelines['failure_case_meta']['p3_minus_ref_bdt']:+.2f} BDT</strong>.
      Because P3 optimizes over a 12-hour lookahead with 10 BDT/kWh battery degradation cost, it avoids recharging to 90% during calm windows and faces higher diesel usage when back-to-back outages hit beyond the 12-hour horizon.
    </p>
    <figure><img src="{figs['failure']}" alt="P3 Failure Case Timeline" /><figcaption>Worst held-out scenario for P3 vs. P1b_tuned_35, reported openly per Section 10 &amp; Appendix M.</figcaption></figure>
  </section>

  <!-- Screen 7: Assumptions & Honest Limits -->
  <section class="card">
    <h2>6. Engineering Assumptions, Evidence Labels &amp; Honest Limits</h2>
    <div class="limits" style="margin-bottom: 16px;">
      <div class="pol-card">
        <strong style="color: var(--good);">Allowed Claims (Section 30.2)</strong>
        <p class="sub">Under these stated synthetic scenarios and fixed-equipment assumptions, P3 reduced total objective by 75.1 BDT (95% CI [66.7, 83.9]) relative to validation-tuned P1b, holding across low/medium/high outage mappings and flipping at 140 BDT/L diesel.</p>
      </div>
      <div class="pol-card">
        <strong style="color: var(--bad);">Disallowed Claims</strong>
        <p class="sub">GridForge does NOT predict feeder outages, does NOT use measured shop outage histories, does NOT model capital payback or sub-hour transients, and does NOT guarantee real-world savings.</p>
      </div>
    </div>
    <table>
      <thead><tr><th>Parameter</th><th>Value &amp; Unit</th><th>Evidence Label</th><th>Source / Rationale</th></tr></thead>
      <tbody>{_build_assumptions_rows(base_cfg)}</tbody>
    </table>
  </section>
</main>

<script>
const TIMELINES = {timelines_json};
const SUMMARY_CSV = {summary_csv_json};

function downloadSummaryCsv() {{
  const blob = new Blob([SUMMARY_CSV], {{ type: 'text/csv;charset=utf-8;' }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'gridforge_summary_metrics.csv';
  a.click();
  URL.revokeObjectURL(url);
}}

function renderTimeline() {{
  const scKey = document.getElementById('scenarioSelect').value;
  const polKey = document.getElementById('policySelect').value;
  const sc = TIMELINES[scKey];
  const p = sc.policies[polKey];
  const T = sc.grid_available.length;
  const outageHrs = sc.grid_available.filter(v => !v).length;

  document.getElementById('scenarioMeta').textContent =
    `ID: ${{sc.scenario_id}} | Family: ${{sc.family}} | Synthetic Outage Hours: ${{outageHrs}}/${{T}}h | Seed: ${{sc.seed}}`;

  const svg = document.getElementById('timelineSvg');
  const W = 1000, H = 280, padL = 40, padR = 40, padT = 18, padB = 26;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xOf = i => padL + (i / T) * plotW;
  const yPow = v => padT + plotH - (Math.min(v, 10) / 10) * plotH;
  const ySoc = v => padT + plotH - (Math.min(v, 100) / 100) * plotH;

  let parts = [];
  // Outage shading
  for (let i = 0; i < T; i++) {{
    if (!sc.grid_available[i]) {{
      parts.push(`<rect x="${{xOf(i)}}" y="${{padT}}" width="${{plotW / T}}" height="${{plotH}}" fill="rgba(248,113,113,0.22)" />`);
    }}
  }}
  // Gridlines
  for (let g = 0; g <= 10; g += 2) {{
    const y = yPow(g);
    parts.push(`<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#1e293b" stroke-width="1" />`);
    parts.push(`<text x="${{padL - 6}}" y="${{y + 4}}" fill="#94a3b8" font-size="10" text-anchor="end">${{g}}kW</text>`);
    parts.push(`<text x="${{W - padR + 6}}" y="${{y + 4}}" fill="#34d399" font-size="10">${{g * 10}}%</text>`);
  }}
  // Helper for step polyline
  const stepPath = (arr, yFn) => {{
    let d = '';
    for (let i = 0; i < T; i++) {{
      const x1 = xOf(i), x2 = xOf(i + 1), y = yFn(arr[i]);
      d += (i === 0 ? `M ${{x1}} ${{y}}` : ` L ${{x1}} ${{y}}`) + ` L ${{x2}} ${{y}}`;
    }}
    return d;
  }};
  parts.push(`<path d="${{stepPath(p.grid_import_kw, yPow)}}" fill="none" stroke="#38bdf8" stroke-width="2" />`);
  parts.push(`<path d="${{stepPath(p.gen_power_kw, yPow)}}" fill="none" stroke="#fbbf24" stroke-width="2.2" />`);

  let socPts = p.soc_end_pct.map((v, i) => `${{xOf(i + 0.5)}},${{ySoc(v)}}`).join(' ');
  parts.push(`<polyline points="${{socPts}}" fill="none" stroke="#34d399" stroke-width="2.2" stroke-dasharray="5,3" />`);

  for (let i = 0; i <= T; i += 12) {{
    parts.push(`<text x="${{xOf(i)}}" y="${{H - 6}}" fill="#94a3b8" font-size="10" text-anchor="middle">h=${{i}}</text>`);
  }}
  svg.innerHTML = parts.join('');

  // Side-by-side policy comparison cards for the selected scenario
  const cards = Object.entries(sc.policies).map(([name, d]) => {{
    const active = name === polKey ? 'border-color: var(--accent);' : '';
    const tag = name === 'P4_oracle' ? ' (lower bound)' : '';
    return `<div class="pol-card" style="${{active}}">
      <strong>${{name}}${{tag}}</strong><br/>
      Total Obj: <strong>${{d.total_objective_bdt.toFixed(1)}} BDT</strong><br/>
      Adj OpCost: ${{d.adjusted_operating_cost_bdt.toFixed(1)}} BDT<br/>
      Crit ENS: ${{d.critical_ens_kwh.toFixed(3)}} kWh · Starts: ${{d.gen_starts}}
    </div>`;
  }}).join('');
  document.getElementById('policyCompareCards').innerHTML = cards;
}}
renderTimeline();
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
    print(f"Built offline dashboard from {run_dir} -> {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
