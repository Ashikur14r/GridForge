"""Generate ``docs/styleguide.html`` — a standalone visual gallery of the design system.

The page reuses the real dashboard stylesheet (with the Geist font inlined as a
data URI) so the gallery can never drift from the production UI.  Re-run after
changing ``src/dashboard/assets/dashboard.css``:

    python src/build_styleguide.py
"""

from __future__ import annotations

import base64
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = REPO_ROOT / "src" / "dashboard" / "assets" / "dashboard.css"
FONT_PATH = REPO_ROOT / "src" / "dashboard" / "assets" / "fonts" / "geist-sans-latin-variable.woff2"
OUT_PATH = REPO_ROOT / "docs" / "styleguide.html"

TOKEN_GROUPS: list[tuple[str, list[str]]] = [
    (
        "Surfaces & borders",
        [
            "--bg",
            "--card",
            "--card-2",
            "--card-3",
            "--chart-bg",
            "--border",
            "--border-soft",
            "--border-strong",
        ],
    ),
    (
        "Ink & accent",
        [
            "--text",
            "--muted",
            "--subtle",
            "--accent",
            "--accent-hover",
            "--accent-ink",
            "--accent-soft",
            "--accent-2",
            "--accent-2-soft",
            "--focus",
        ],
    ),
    (
        "Semantic (meaning only)",
        [
            "--good",
            "--good-soft",
            "--warn",
            "--warn-soft",
            "--bad",
            "--bad-soft",
            "--banner-bg",
            "--banner-border",
            "--banner-text",
        ],
    ),
    (
        "Evidence badges",
        [
            "--badge-eng-bg",
            "--badge-eng-fg",
            "--badge-scn-bg",
            "--badge-scn-fg",
            "--badge-der-bg",
            "--badge-der-fg",
        ],
    ),
    (
        "Data visualisation (read by dashboard.js)",
        [
            "--c-grid",
            "--c-gen",
            "--c-soc",
            "--c-load",
            "--c-unmet",
            "--c-outage-bg",
            "--c-outage-stroke",
            "--c-gridline",
            "--c-axis-text",
            "--c-chart-title",
            "--swatch-bookmark",
        ],
    ),
    ("Tooltip & code", ["--tooltip-bg", "--tooltip-fg", "--code-bg", "--code-fg"]),
]

TYPE_ROWS: list[tuple[str, str, str]] = [
    ("--text-xs", "12px", "Eyebrow label · table header · badge"),
    ("--text-sm", "14px", "Dense data, captions, helper copy"),
    ("--text-base", "16px", "Body copy and section description"),
    ("--text-md", "18px", "Lead paragraph, card titles"),
    ("--text-lg", "20px", "Sub-headings, policy values"),
    ("--text-xl", "24px", "Policy values, small display"),
    ("--text-2xl", "28–38px", "Section title (fluid)"),
]


def _lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _parse_tokens(css: str, selector: str) -> dict[str, str]:
    start = css.find(selector)
    if start < 0:
        return {}
    open_idx = css.find("{", start)
    close_idx = css.find("}", open_idx)
    block = css[open_idx + 1 : close_idx]
    tokens: dict[str, str] = {}
    for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block):
        tokens[name] = " ".join(value.split())
    return tokens


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _build_tokens_html(light: dict[str, str], dark: dict[str, str]) -> str:
    parts: list[str] = []
    for title, names in TOKEN_GROUPS:
        cards: list[str] = []
        for name in names:
            if name not in light:
                continue
            lv = light[name]
            dv = dark.get(name, lv)
            cards.append(
                '<div class="sg-swatch">'
                '<div class="sg-swatch-colors">'
                f'<span class="sg-chip" style="background:{_esc(lv)}"></span>'
                f'<span class="sg-chip" style="background:{_esc(dv)}"></span>'
                "</div>"
                f"<code>{_esc(name)}</code>"
                f'<span class="sg-swatch-vals">{_esc(lv)} · {_esc(dv)}</span>'
                "</div>"
            )
        parts.append(
            f'<h3 class="sg-sub">{title}</h3><div class="sg-swatches">{"".join(cards)}</div>'
        )
    return "\n".join(parts)


def _build_type_html() -> str:
    rows: list[str] = []
    for token, px, sample in TYPE_ROWS:
        rows.append(
            '<div class="sg-type-row">'
            f'<span class="sg-type-spec">{token}<br>{px}</span>'
            f'<span style="font-size:var({token});line-height:1.25">{sample}</span>'
            "</div>"
        )
    rows.append(
        '<div class="sg-type-row">'
        '<span class="sg-type-spec">--text-display<br>clamp 40–64px</span>'
        '<span style="font-size:var(--text-display);font-weight:660;letter-spacing:-0.045em;'
        'line-height:1.04;text-wrap:balance">How Should a Small Shop Manage Backup Power?</span>'
        "</div>"
    )
    return '<div class="sg-types">' + "".join(rows) + "</div>"


def _figure_html() -> str:
    return (
        '<div class="sg-fig">'
        "<figure>"
        '<button type="button" class="fig-zoom" aria-label="Zoom chart: PGCB audit overview">'
        '<img src="../reports/figures/01_pgcb_audit_overview.png" '
        'alt="Example baked chart used to demonstrate the figure frame" loading="lazy" '
        'decoding="async" width="640" height="360">'
        "</button>"
        "<figcaption>Figure frame: charts keep a white sheet in both themes, sitting in a soft inset "
        "tile. Hover reveals the Zoom pill. "
        '<span class="fig-ev">simulation_result</span></figcaption>'
        "</figure>"
        "</div>"
    )


def _table_html() -> str:
    return (
        '<p class="scroll-hint has-overflow">Scroll horizontally to view all columns</p>'
        '<div class="table-wrap" tabindex="0" role="region" aria-label="Example results table">'
        "<table>"
        '<caption class="sr-only">Example benchmark results table</caption>'
        "<thead><tr>"
        '<th scope="col">Strategy</th><th scope="col" class="num">Mean objective (BDT)</th>'
        '<th scope="col" class="num">Adjusted op. cost (BDT)</th>'
        '<th scope="col">Verdict</th>'
        "</tr></thead><tbody>"
        '<tr class="row-highlight"><td>Uncertainty-Aware Planner <span class="badge badge-accent">P3</span>'
        '<div class="sub-code">p3_base</div></td><td class="num">2,553.27</td>'
        '<td class="num">2,493.35</td><td><span class="badge badge-good">Featured</span></td></tr>'
        '<tr class="row-oracle"><td>Hindsight Theoretical Best <span class="badge badge-bound">P4</span></td>'
        '<td class="num">2,445.54</td><td class="num">2,379.20</td>'
        '<td><span class="badge badge-neutral">Lower bound</span></td></tr>'
        '<tr class="row-subtotal"><td>Total (all strategies, mean)</td><td class="num">2,591.50</td>'
        '<td class="num">2,529.60</td><td><span class="badge badge-neutral">Subtotal</span></td></tr>'
        '<tr><td><span class="sr-only">Note</span><span class="sub-code">unit: BDT / 72h run</span></td>'
        '<td class="num">—</td><td class="num">—</td><td><span class="badge badge-warn">Mixed</span></td></tr>'
        '<tr class="row-total"><td>Headline comparison <span class="sub-code">p3_vs_p1b</span></td>'
        '<td class="num">+32.74</td><td class="num">+25.20</td>'
        '<td><span class="badge badge-accent">Total</span></td></tr>'
        "</tbody></table></div>"
    )


def _components_html() -> str:
    return f"""
<h3 class="sg-sub">Buttons &amp; controls</h3>
<div class="card sg-compact">
  <div class="sg-stack">
    <a href="#top" class="cta-primary">Explore an Outage <span class="btn-ico ico-arrow-right" aria-hidden="true"></span></a>
    <button type="button" class="cta-secondary"><span class="btn-ico ico-activity" aria-hidden="true"></span>Inspect Failure Case</button>
    <button type="button" class="primary"><span class="btn-ico ico-download" aria-hidden="true"></span>CSV</button>
    <button type="button">Default control</button>
    <button type="button" class="compare-active">Compare active</button>
    <a href="#top" class="btn-link">Text link</a>
  </div>
  <h3 class="sg-sub">Select &amp; pills</h3>
  <div class="controls">
    <label class="ctrl-label" for="sg-select">Scenario:</label>
    <select id="sg-select">
      <option>Favorable Case for Uncertainty-Aware Planner: Long Outage</option>
      <option>Failure Case: Back-to-Back Outages</option>
    </select>
    <button type="button" id="compareToggleBtn" aria-pressed="false">Compare: Tuned Rule (P1b) vs. Uncertainty-Aware Planner (P3)</button>
    <button type="button"><span class="btn-ico ico-undo" aria-hidden="true"></span>Reset</button>
  </div>
  <div class="toggle-group" style="margin-top:12px">
    <button type="button" class="pill-btn active">12 kWh base</button>
    <button type="button" class="pill-btn">24 kWh sweep</button>
    <button type="button" class="pill-btn">All</button>
  </div>
  <h3 class="sg-sub">Stage: back-to-top &amp; winner banner</h3>
  <div class="sg-stage">
    <div class="winner-banner p3"><strong>Winner on this scenario: Uncertainty-Aware Planner (P3) saves 41.2 BDT</strong><span>Objective Δ (P3 − P1b): <strong>−41.2 BDT</strong> · Critical ENS Δ: <strong>+0.000 kWh</strong> · Gen Δ: <strong>+0 starts, +0h</strong></span></div>
    <div class="winner-banner p1b"><strong>Winner on this scenario: Tuned Threshold Rule (P1b) saves 18.6 BDT</strong><span>Objective Δ (P3 − P1b): <strong>+18.6 BDT</strong> · Critical ENS Δ: <strong>+0.000 kWh</strong> · Gen Δ: <strong>+0 starts, +0h</strong></span></div>
    <button type="button" class="back-to-top show"><span class="btn-ico ico-arrow-up" aria-hidden="true"></span>Top</button>
  </div>
  <h3 class="sg-sub">Badges &amp; evidence tags</h3>
  <div class="sg-stack">
    <span class="badge badge-neutral">Neutral</span>
    <span class="badge badge-good">Confirmed</span>
    <span class="badge badge-warn">Honest Finding</span>
    <span class="badge badge-accent">P3</span>
    <span class="badge badge-bound">P4 · Lower Bound</span>
    <span class="badge badge-engineering_assumption">Engineering Assumption</span>
    <span class="badge badge-scenario_parameter">Scenario Parameter</span>
    <span class="badge badge-derived_feature">Derived from Data</span>
    <span class="ev-tag">simulation_result · N=135</span>
    <span class="meta-pill">Run: run_b160db1a</span>
    <span class="soc-chip">D1 06:00 → 70%</span>
  </div>
  <h3 class="sg-sub">Legend &amp; swatches</h3>
  <div class="legend-bar">
    <button type="button" class="legend-item" aria-pressed="true"><span class="swatch swatch-outage" aria-hidden="true"></span>Hatched Band = Grid Outage</button>
    <button type="button" class="legend-item" aria-pressed="true"><span class="swatch swatch-total" aria-hidden="true"></span>Dotted = Shop Demand</button>
    <button type="button" class="legend-item" aria-pressed="true"><span class="swatch swatch-grid" aria-hidden="true"></span>Solid = Utility Grid</button>
    <button type="button" class="legend-item" aria-pressed="true"><span class="swatch swatch-gen" aria-hidden="true"></span>Dashed = Diesel</button>
    <button type="button" class="legend-item" aria-pressed="true"><span class="swatch swatch-unmet" aria-hidden="true"></span>Bar = Unmet Load</button>
    <button type="button" class="legend-item" aria-pressed="false"><span class="swatch swatch-soc" aria-hidden="true"></span>Line + Dots = Battery SOC (off)</button>
  </div>
  <h3 class="sg-sub">Figure frame</h3>
  {_figure_html()}
</div>

<h3 class="sg-sub">KPI cards</h3>
<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-top"><span class="kpi-label">Uncertainty Planning Beat Single-Forecast</span><span class="badge badge-good">Confirmed · ≥25 BDT</span></div>
    <div class="kpi-val val-good">−189.21 BDT</div>
    <p class="kpi-sub"><strong>P3 − P2</strong> average total objective (negative = P3 lower; <strong>Full CI ≥ 25 BDT</strong>; P3 won <strong>60.0%</strong> of runs).</p>
  </div>
  <div class="kpi-card">
    <div class="kpi-top"><span class="kpi-label">Tuned Simple Rule Led on Average Objective</span><span class="badge badge-warn">Honest Finding</span></div>
    <div class="kpi-val val-warn">+32.74 BDT</div>
    <p class="kpi-sub"><strong>P3 − P1b</strong> average total objective (positive = P1b lower; +25.20 BDT adj. op cost), despite P3 winning <strong>55.6%</strong> of individual runs.</p>
  </div>
  <div class="kpi-card">
    <div class="kpi-top"><span class="kpi-label">Mean Unmet Critical Load (P3)</span><span class="badge badge-warn">12 / 135 runs affected</span></div>
    <div class="kpi-val">0.0080 <span class="kpi-unit">kWh / run</span></div>
    <p class="kpi-sub">Tuned rule P1b: <strong>0.0006 kWh / run</strong> (2 / 135 runs). 0 solver failures across 135 runs.</p>
  </div>
</div>

<h3 class="sg-sub">Notices, callouts, disclosure &amp; guidance line</h3>
<div class="banner"><strong>Scope &amp; Metric Notice:</strong> All shop-level outages are <strong>synthetic scenarios</strong>. The headline <strong>Total Objective</strong> combines operating cost + terminal battery valuation + unserved-energy penalties — fixed equipment only, not verified real-world savings.</div>
<div class="caveat-box"><strong>Cost vs. Reliability Honesty Note:</strong> P3's advantage against P1b is not buying extra reliability — P1b had fewer runs with unmet critical load.</div>
<div class="formula-box"><strong>Operating Cost vs. Total Objective — What Is Included?</strong>
  <ul>
    <li><strong>Raw Operating Cost:</strong> Grid electricity + Diesel fuel + Battery wear + Generator start fees.</li>
    <li><strong>Total Objective:</strong> Adjusted Operating Cost <em>plus</em> Unserved-Energy Penalties.</li>
  </ul>
</div>
<div class="demo-tip"><strong>Start here:</strong> Choose <em>"Failure Case: Back-to-Back Outages"</em>, then click <strong>Compare: P1b vs P3</strong> — or use the preset button at the top.</div>
<details class="prov-details">
  <summary>Run Provenance &amp; Data Sampling Details (<code>run_b160db1a</code> · 200 / 338 held-out days)</summary>
  <div class="meta-pills">
    <span class="meta-pill">Run: run_b160db1a</span>
    <span class="meta-pill">Commit: f8ab08d</span>
    <span class="meta-pill">Physics: v1.1</span>
    <span class="meta-pill">135 Scenarios (9 families × 15)</span>
  </div>
  <p class="prov-note">From <strong>338 eligible held-out 24h PGCB days</strong>, 135 × 3 draws with replacement touched <strong>200 distinct days</strong>.</p>
</details>
<details open style="margin-top:10px">
  <summary>Open disclosure state (FAQ / reproduction block)</summary>
  <p>Answers use 14px / 1.7 muted copy with <strong>strong ink</strong> for key figures and a soft divider under the summary.</p>
</details>

<h3 class="sg-sub">Nested cards: decision guide &amp; strategy guide</h3>
<div class="guide-grid">
  <div class="guide-card">
    <span class="guide-pick val-good">Uncertainty-aware (P3) edges ahead</span>
    <h3>Short or Moderate Outages</h3>
    <p><strong>2–5 h outages / 72 h (12 kWh battery):</strong> P3 beats P1b by <strong>−15.81 BDT</strong> (86.7% wins) on <code>short_outages</code> and <strong>−3.27 BDT</strong> (60.0% wins) on <code>moderate_stress</code>.</p>
  </div>
  <div class="guide-card">
    <span class="guide-pick val-warn">Pick tuned rule (P1b)</span>
    <h3>Severe, Long, or Back-to-Back Outages</h3>
    <p><strong>15–25 h outages / 72 h:</strong> P1b beats P3 by <strong>+39.9 to +120.5 BDT</strong> on mean objective and delivers <strong>0.0000 kWh</strong> critical ENS.</p>
  </div>
  <div class="guide-card">
    <span class="guide-pick val-bad">Avoid deploying</span>
    <h3>Single-Forecast Planner (P2)</h3>
    <p>Worst policy overall: loses <strong>−189.21 BDT</strong> to P3 on mean objective and suffers the most runs with unmet critical load (<strong>29 / 135</strong>).</p>
  </div>
</div>
<div class="strat-grid" style="margin-top:16px">
  <div class="strat-card">
    <div class="strat-top"><span class="strat-dot" style="background:var(--c-load)"></span><span class="badge badge-neutral">P1</span><span class="strat-tag">heuristic</span></div>
    <h3>Basic Fixed Rule (25%)</h3>
    <p>Starts the generator whenever battery state of charge drops below a fixed threshold.</p>
    <div class="strat-stats"><div>Mean objective: <strong>2,534.02 BDT</strong></div><div>Unmet runs: <strong>18 / 135</strong></div></div>
  </div>
  <div class="strat-card strat-featured">
    <div class="strat-top"><span class="strat-dot" style="background:var(--c-gen)"></span><span class="badge badge-accent">P1b</span><span class="strat-tag">tuned</span></div>
    <h3>Tuned Threshold Rule (30%)</h3>
    <p>Validation-tuned threshold rule; strongest mean objective in the frozen held-out run.</p>
    <div class="strat-stats"><div>Mean objective: <strong>2,520.53 BDT</strong></div><div>Unmet runs: <strong>2 / 135</strong></div></div>
  </div>
  <div class="strat-card strat-oracle">
    <div class="strat-top"><span class="strat-dot" style="background:var(--accent-2)"></span><span class="badge badge-bound">P4</span><span class="strat-tag">lower bound</span></div>
    <h3>Hindsight Theoretical Best</h3>
    <p>Perfect-information reference that knows the future; strictly a lower bound, never deployable.</p>
    <div class="strat-stats"><div>Mean objective: <strong>2,445.54 BDT</strong></div><div>Unmet runs: <strong>0 / 135</strong></div></div>
  </div>
</div>

<h3 class="sg-sub">Policy cards, failure families, limits, glossary &amp; steps</h3>
<div class="pol-cards" style="margin-bottom:16px">
  <button type="button" class="pol-card"><span class="strat-tag">P1b</span><div class="big">2,520.53 BDT</div><div class="pol-state">Click to inspect</div></button>
  <button type="button" class="pol-card active"><span class="strat-tag">P3</span><div class="big">2,553.27 BDT</div><div class="pol-state">Selected · shown above</div></button>
  <button type="button" class="pol-card"><span class="strat-tag">P2</span><div class="big">2,742.47 BDT</div><div class="pol-state">Click to inspect</div></button>
</div>
<div class="fam-grid" style="margin-bottom:16px">
  <div class="fam-card">
    <div class="fam-title"><span>Back-to-Back Outages</span><span class="badge badge-neutral">15 runs</span></div>
    <p class="fam-desc">Multiple long outages on consecutive days with limited recovery time.</p>
    <div class="bar-row"><span>P1b</span><span class="bar-track"><span class="bar-fill" style="width:88%;background:var(--accent)"></span></span><span class="num">88%</span></div>
    <div class="bar-row"><span>P3</span><span class="bar-track"><span class="bar-fill" style="width:67%;background:var(--c-soc)"></span></span><span class="num">67%</span></div>
  </div>
  <div class="fam-card">
    <div class="fam-title"><span>Short Outages</span><span class="badge badge-neutral">15 runs</span></div>
    <p class="fam-desc">Frequent 2–5 hour evening outages where battery cycling dominates.</p>
    <div class="bar-row"><span>P1b</span><span class="bar-track"><span class="bar-fill" style="width:40%;background:var(--accent)"></span></span><span class="num">40%</span></div>
    <div class="bar-row"><span>P3</span><span class="bar-track"><span class="bar-fill" style="width:87%;background:var(--c-soc)"></span></span><span class="num">87%</span></div>
  </div>
</div>
<div class="limits" style="margin-bottom:16px">
  <div class="limit-box"><strong class="val-good">What This Benchmark Shows</strong><p class="kpi-sub">Under stated assumptions, P3 loses to tuned rule P1b by <strong>+32.74 BDT</strong> on average total objective while decisively beating single-forecast P2 (−189.21 BDT).</p></div>
  <div class="limit-box"><strong class="val-bad">What This Does NOT Claim</strong><p class="kpi-sub">GridForge does <strong>not</strong> predict real outages, does <strong>not</strong> use measured blackout logs, and does <strong>not</strong> claim verified real-world savings.</p></div>
</div>
<div class="glossary" style="margin-top:0;padding-top:0;border-top:0;margin-bottom:16px">
  <div class="gloss-item"><strong>Total Objective</strong>Operating cost + terminal battery valuation + unserved-energy penalties.</div>
  <div class="gloss-item"><strong>Critical ENS</strong>Unserved energy for critical loads during an outage (kWh).</div>
  <div class="gloss-item"><strong>Practical Bar</strong>Minimum 25 BDT mean difference for practical significance.</div>
</div>
<div class="how-grid" style="margin-top:0">
  <div class="how-step"><div class="how-num" aria-hidden="true">1</div><div><div class="how-title">Real National Context</div><p>92,650 hours of PGCB national grid records anchor calm vs. high-stress periods.</p></div></div>
  <div class="how-step"><div class="how-num" aria-hidden="true">2</div><div><div class="how-title">One Hypothetical Shop</div><p>12 kWh battery, 5 kW inverter, 5 kW diesel generator, open 9 AM–10 PM.</p></div></div>
  <div class="how-step"><div class="how-num" aria-hidden="true">3</div><div><div class="how-title">Fair Head-to-Head Test</div><p>Identical 135 scenarios, fuel curve, and prices for every policy.</p></div></div>
</div>

<h3 class="sg-sub">Tables</h3>
{_table_html()}
"""


def _dark_preview_html() -> str:
    return """
<h3 class="sg-sub" style="margin-top:34px">Dark theme preview</h3>
<div class="sg-dark" data-theme="dark">
  <section class="hero" aria-label="Dark theme hero preview">
    <div class="hero-box">
      <span class="eyebrow">Open-Source Backup-Power Benchmark · Bangladesh Small Business</span>
      <h1>How Should a Small Shop Manage Grid, Battery &amp; Diesel Backup?</h1>
      <p class="hero-lead">GridForge compares 7 backup-power strategies across <strong>135 unseen 3-day synthetic outage scenarios</strong> built on 92,650 hours of PGCB national grid records.</p>
      <div class="tldr-bar">
        <strong>In short</strong>
        <div class="tldr-facts">
          <span class="tldr-chip tldr-good">−189 BDT vs single-forecast (P2)</span>
          <span class="tldr-chip tldr-warn">+33 BDT vs tuned rule (P1b) (on mean)</span>
          <span class="tldr-chip tldr-neutral">135 scenarios · 0 solver failures</span>
        </div>
      </div>
      <div class="hero-actions">
        <a href="#top" class="cta-primary">Explore an Outage <span class="btn-ico ico-arrow-right" aria-hidden="true"></span></a>
        <button type="button" class="cta-secondary"><span class="btn-ico ico-activity" aria-hidden="true"></span>Inspect Failure Case (P1b vs P3)</button>
      </div>
      <div class="kpi-grid" style="margin-bottom:14px">
        <div class="kpi-card">
          <div class="kpi-top"><span class="kpi-label">Uncertainty Planning Beat Single-Forecast</span><span class="badge badge-good">Confirmed · ≥25 BDT</span></div>
          <div class="kpi-val val-good">−189.21 BDT</div>
          <p class="kpi-sub"><strong>P3 − P2</strong> average total objective; <strong>Full CI ≥ 25 BDT</strong>.</p>
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span class="kpi-label">Tuned Simple Rule Led on Average Objective</span><span class="badge badge-warn">Honest Finding</span></div>
          <div class="kpi-val val-warn">+32.74 BDT</div>
          <p class="kpi-sub"><strong>P3 − P1b</strong> average total objective; +25.20 BDT adjusted operating cost.</p>
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span class="kpi-label">Mean Unmet Critical Load (P3)</span><span class="badge badge-warn">12 / 135 runs affected</span></div>
          <div class="kpi-val">0.0080 <span class="kpi-unit">kWh / run</span></div>
          <p class="kpi-sub">Tuned rule P1b: <strong>0.0006 kWh / run</strong> (2 / 135 runs).</p>
        </div>
      </div>
      <div class="banner"><strong>Scope &amp; Metric Notice:</strong> All shop-level outages are <strong>synthetic scenarios</strong>. Headline <strong>Total Objective</strong> covers fixed equipment only — not verified real-world savings or payback.</div>
      <details class="prov-details">
        <summary>Run Provenance &amp; Data Sampling Details (<code>run_b160db1a</code> · 200 / 338 held-out days)</summary>
        <p class="prov-note">Dark theme swaps paper for ink while keeping the same borderless surfaces, hierarchy and type scale.</p>
      </details>
    </div>
  </section>
</div>
"""


SG_CSS = """
.sg-head .hero-box { padding: 56px 0 10px; }
.sg-head .hero-lead { max-width: 72ch; }
.sg-main { padding-bottom: 56px; }
.sg-sub { margin: 28px 0 12px; font-size: var(--text-md); font-weight: 650; letter-spacing: -0.015em; }
.card > .sg-sub:first-child { margin-top: 0; }
.sg-compact { padding: clamp(18px, 2.4vw, 28px); }
.sg-stack { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.sg-swatches { display: grid; grid-template-columns: repeat(auto-fill, minmax(225px, 1fr)); gap: 10px; }
.sg-swatch { display: flex; flex-direction: column; gap: 6px; padding: 12px; background: var(--card-2);
  border: 0; border-radius: 14px; }
.sg-swatch-colors { display: flex; height: 42px; border-radius: 9px; overflow: hidden; }
.sg-chip { flex: 1 1 50%; display: block; }
.sg-swatch code { background: none; padding: 0; font-size: var(--text-xs); color: var(--text); }
.sg-swatch-vals { font-family: var(--font-mono); font-size: 11px; line-height: 1.5; color: var(--muted); word-break: break-word; }
.sg-types { border-radius: 18px; padding: 4px 20px; background: var(--card-2); }
.sg-type-row { display: grid; grid-template-columns: 110px minmax(0, 1fr); gap: 16px; align-items: baseline;
  padding: 14px 0; border-bottom: 1px solid var(--border-soft); }
.sg-type-row:last-child { border-bottom: 0; }
.sg-type-spec { font-family: var(--font-mono); font-size: var(--text-xs); line-height: 1.6; color: var(--subtle); }
.sg-stage { position: relative; background: var(--card-2); border: 0;
  border-radius: 18px; padding: 16px 16px 64px; }
.sg-stage .winner-banner { display: flex; }
.sg-stage .back-to-top { position: absolute; right: 16px; bottom: 14px; opacity: 1; transform: none; pointer-events: auto; }
.sg-fig { max-width: 560px; margin-top: 4px; }
.sg-fig .fig-zoom img { height: auto; }
.sg-dark { background: var(--bg); color: var(--text); border: 0;
  border-radius: 24px; padding: clamp(20px, 3vw, 40px); }
.sg-dark .hero-box { padding: 0; }
.sg-dark .hero h1 { font-size: clamp(1.8rem, 1.4rem + 1.6vw, 2.6rem); }
.sg-foot { max-width: 1168px; margin: 0 auto; padding: 8px 24px 48px; text-align: center;
  font-size: var(--text-sm); color: var(--subtle); }
@media (max-width: 760px) {
  .sg-type-row { grid-template-columns: 1fr; gap: 4px; }
  .sg-head .hero-box { padding-top: 36px; }
}
"""


def build_styleguide(out_path: Path | None = None) -> Path:
    """Write docs/styleguide.html (or ``out_path``) and return its path."""
    css = _lf(CSS_PATH.read_text(encoding="utf-8"))
    font_b64 = base64.b64encode(FONT_PATH.read_bytes()).decode("ascii")
    css = css.replace("__GEIST_FONT_URL__", f"data:font/woff2;base64,{font_b64}")

    light = _parse_tokens(css, ":root {")
    dark = _parse_tokens(css, '[data-theme="dark"] {')

    sections = [
        (
            "Colour tokens",
            (
                "Each swatch shows the light value (left) and dark value (right). Raw hex values live only in "
                "the token blocks of <code>dashboard.css</code>; components reference the variables."
            ),
            "tokens",
            _build_tokens_html(light, dark),
        ),
        (
            "Typography",
            (
                "Self-hosted Geist variable (100–900). Headings use weight 650 with tight tracking; every "
                "value uses tabular lining numerals."
            ),
            "type",
            _build_type_html(),
        ),
        (
            "Components",
            (
                "Real markup rendered by the production stylesheet. Copy the classes from "
                "<code>template.html</code> / <code>tables.py</code> rather than inventing new ones."
            ),
            "components",
            _components_html(),
        ),
    ]

    body_sections: list[str] = []
    for title, desc, anchor, html in sections:
        body_sections.append(
            f'<section class="card" id="{anchor}">'
            '<div class="sec-head"><div>'
            f'<h2>{title}</h2><p class="sec-desc">{desc}</p>'
            "</div>"
            f'<span class="ev-tag">design_system · {anchor}</span>'
            "</div>"
            f"{html}</section>"
        )

    dark_section = (
        '<section class="card" id="dark">'
        '<div class="sec-head"><div><h2>Dark theme</h2>'
        '<p class="sec-desc">Ink canvas, soft white text, the same cobalt accent and semantic hues. '
        "Compare one to one with the light previews above.</p></div>"
        '<span class="ev-tag">theme · dark</span></div>'
        f"{_dark_preview_html()}</section>"
    )

    page = (
        "<!doctype html>\n"
        '<html lang="en" data-theme="light">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light">\n'
        "<title>GridForge Design System — Quiet Precision</title>\n"
        "<style>\n"
        f"{css}\n{SG_CSS}\n"
        "</style>\n"
        "</head>\n"
        '<body class="sg-body">\n'
        '<header class="sg-head" id="top">\n'
        '<div class="hero-box" style="max-width:1168px;margin:0 auto;padding-left:24px;padding-right:24px">\n'
        '<span class="eyebrow">GridForge Design System</span>\n'
        "<h1>Quiet Precision</h1>\n"
        '<p class="hero-lead">A visual reference for the dashboard\'s tokens, typography, and components — '
        "generated directly from the production stylesheet. Editorial, data-first, calm: a quiet paper "
        "canvas, borderless white cards separated by tone and soft shadow, bold display type, one "
        "cobalt accent, and semantic colour reserved for meaning.</p>\n"
        '<div class="meta-pills">'
        '<span class="meta-pill">source: src/dashboard/assets/dashboard.css</span>'
        '<span class="meta-pill">guide: docs/DESIGN_SYSTEM.md</span>'
        '<span class="meta-pill">Geist variable · OFL 1.1</span>'
        "</div>\n"
        "</div>\n"
        "</header>\n"
        '<main class="sg-main">\n' + "\n".join(body_sections) + "\n" + dark_section + "\n</main>\n"
        '<p class="sg-foot">Regenerate with <code>python src/build_styleguide.py</code> after changing '
        "design tokens or components.</p>\n"
        "</body>\n"
        "</html>\n"
    )

    target = OUT_PATH if out_path is None else out_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(page)
    return target


def main() -> None:
    out = build_styleguide()
    print(f"Built styleguide -> {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
