"""Generate the complete A-to-Z Bangla Master Guide PDF for GridForge (v1.5.0).

Uses headless Chrome (HarfBuzz shaping with Nirmala UI / Kalpurush) to render
publication-grade Bangla typography, custom SVG architecture diagrams, live
website screenshots, and all 7 benchmark charts into:
    docs/GridForge_Complete_Guide_Bangla.pdf

Run from repository root:
    python src/build_bangla_guide.py
"""

from __future__ import annotations

import base64
import html
import json
import math
import subprocess
from pathlib import Path

import pandas as pd

from dashboard.tables import _compute_capex_conservative_row
from gridforge import __version__
from gridforge.config import load_yaml_config

REPO_ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = REPO_ROOT / "site"
FIG_DIR = REPO_ROOT / "reports" / "figures"
EXP_DIR = REPO_ROOT / "reports" / "experiment_results"
OUT_PDF = REPO_ROOT / "docs" / "GridForge_Complete_Guide_Bangla.pdf"

CHROME_CANDIDATES = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)

DEFAULT_SHOT_DIR = Path(
    r"C:\Users\Lenovo\.gemini\antigravity\brain\05271c90-e344-4376-8f37-9906d430f154\scratch\bangla_guide_shots"
)

POLICY_BN = {
    "P1_fixed_25": ("সাধারণ ফিক্সড রুল (25%)", "P1"),
    "P1b_tuned_30": ("টিউনড থ্রেশহোল্ড রুল (30%)", "P1b · Default"),
    "P1c_time_aware": ("সন্ধ্যাকালীন রিজার্ভ রুল", "P1c"),
    "P2_det_mpc": ("সিঙ্গেল-ফোরকাস্ট প্ল্যানার", "P2"),
    "P3_stoch_mpc": ("আনসার্টেইনটি-অ্যাওয়ার প্ল্যানার", "P3 · Research"),
    "P3_misspec_low": ("ভুল-ধারণা টেস্ট প্ল্যানার", "P3-Mis"),
    "P4_oracle": ("ভবিষ্যৎ-জানা তাত্ত্বিক সেরা", "P4 · Lower Bound"),
}


def _find_browser() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("No Chromium/Chrome/Edge executable found for PDF rendering.")


def _b64_img(path: Path) -> str:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/webp"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def _capture_ui_screenshots(shot_dir: Path, *, force_refresh: bool = True) -> dict[str, Path]:
    """Capture 5 fresh Light-Mode UI screenshots of the live 2-page site (index.html & research.html)."""
    import functools
    import http.server
    import socketserver
    import threading

    shot_dir.mkdir(parents=True, exist_ok=True)
    browser = _find_browser()
    targets = [
        ("hero", "ui_01_hero.png", "index.html", None, "1280,860"),
        ("explorer", "ui_02_explorer.png", "index.html", "explorer", "1280,980"),
        ("guide", "ui_03_guide.png", "index.html", "guide", "1280,860"),
        ("benchmark", "ui_04_benchmark.png", "research.html", "benchmark", "1280,900"),
        ("v15", "ui_05_v15.png", "index.html", "v15", "1280,1320"),
    ]
    paths: dict[str, Path] = {}
    to_capture = (
        targets if force_refresh else [t for t in targets if not (shot_dir / t[1]).exists()]
    )
    if to_capture:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE_DIR))
        with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                for key, fname, page_file, sec_id, win_sz in to_capture:
                    txt = (SITE_DIR / page_file).read_text(encoding="utf-8")
                    txt = txt.replace(
                        "<head>", f'<head><base href="http://127.0.0.1:{port}/" />', 1
                    )
                    if sec_id:
                        css_override = (
                            f"<style>main > section:not(#{sec_id}) {{ display: none !important; }} "
                            f"main {{ padding-top: 24px !important; }} "
                            f"#{sec_id} {{ margin-top: 0 !important; }} "
                            f".card-lazy {{ content-visibility: visible !important; }} "
                            f"footer, .back-to-top {{ display: none !important; }}</style>"
                        )
                        txt = txt.replace("</head>", css_override + "</head>")
                    if page_file == "index.html":
                        # Inline timelines synchronously so #timelineSvg renders on frame 1
                        tl_files = list((SITE_DIR / "assets").glob("timelines.*.json"))
                        if tl_files:
                            tl_json = tl_files[0].read_text(encoding="utf-8")
                            txt = txt.replace(
                                f'"timelinesUrl":"./assets/{tl_files[0].name}"',
                                f'"timelines":{tl_json}',
                            )
                    tmp_html = shot_dir / f"_tmp_{fname}.html"
                    tmp_html.write_text(txt, encoding="utf-8")
                    out_png = shot_dir / fname
                    subprocess.run(
                        [
                            str(browser),
                            "--headless=new",
                            "--disable-gpu",
                            "--hide-scrollbars",
                            "--virtual-time-budget=4000",
                            f"--window-size={win_sz}",
                            f"--screenshot={out_png}",
                            tmp_html.as_uri(),
                        ],
                        capture_output=True,
                        check=True,
                        timeout=60,
                    )
                    tmp_html.unlink(missing_ok=True)
                    paths[key] = out_png
            finally:
                httpd.shutdown()
    for key, fname, _, _, _ in targets:
        paths[key] = shot_dir / fname
    return paths


def _cvar95(values: pd.Series) -> float:
    arr = sorted((float(v) for v in values), reverse=True)
    if not arr:
        return 0.0
    k = max(1, math.ceil(0.05 * len(arr)))
    return float(sum(arr[:k]) / k)


def _architecture_svg() -> str:
    return """
<svg viewBox="0 0 920 230" width="100%" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GridForge সম্পূর্ণ পাইপলাইন ডায়াগ্রাম">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="#1d4ed8"/>
    </marker>
  </defs>
  <rect x="0" y="0" width="920" height="230" rx="14" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.2"/>

  <!-- Row 1: 4 stages -->
  <g transform="translate(22,26)">
    <rect width="194" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="194" height="6" rx="3" fill="#1d4ed8"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#1e40af">১. ডেটা অডিট (Data Audit)</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">৯২,৬৫০ ঘণ্টা PGCB ডেটা</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">UCI ID 1175 · গ্যাপ ফিল ছাড়া</text>
  </g>
  <line x1="216" y1="63" x2="246" y2="63" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <g transform="translate(248,26)">
    <rect width="194" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="194" height="6" rx="3" fill="#0f766e"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#0f766e">২. স্ট্রেস ফিচার (Causal)</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">রোলিং ২৪ ঘণ্টার স্ট্রেস স্কোর</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">শুধু train স্প্লিট থেকে ফিট</text>
  </g>
  <line x1="442" y1="63" x2="472" y2="63" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <g transform="translate(474,26)">
    <rect width="194" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="194" height="6" rx="3" fill="#b45309"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#a64b07">৩. সিন্থেটিক সিনারিও</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">৯ ফ্যামিলি × ১৫ = ১৩৫টি রান</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">২০০টি ইউনিক হেল্ড-আউট দিন</text>
  </g>
  <line x1="668" y1="63" x2="698" y2="63" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <g transform="translate(700,26)">
    <rect width="198" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="198" height="6" rx="3" fill="#047857"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#047857">৪. ফিজিক্স সিমুলেটর</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">একক step() ভ্যালিডেশন</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">Willans-line + ২h min-on</text>
  </g>

  <!-- Connector down -->
  <path d="M 799 100 L 799 116 L 119 116 L 119 130" fill="none" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <!-- Row 2: 3 stages -->
  <g transform="translate(22,132)">
    <rect width="268" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="268" height="6" rx="3" fill="#4338ca"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#4338ca">৫. ৭টি মূল + Hybrid স্ট্র্যাটেজি</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">P1, P1b, P1c, P2, P3, P3-Mis, P4, P3_hybrid</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">একই সিনারিও, একই ফিজিক্স, কোনো future leakage নেই</text>
  </g>
  <line x1="290" y1="169" x2="324" y2="169" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <g transform="translate(326,132)">
    <rect width="268" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="268" height="6" rx="3" fill="#dc2626"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#b91c1c">৬. স্ট্যাটিস্টিক্যাল ও অডিট চেক</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">২,০০০ Paired ও Block-Aware বুটস্ট্র্যাপ</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">95% CI, CVaR 95%, SHA256SUMS, ৩৬টি Pytest</text>
  </g>
  <line x1="594" y1="169" x2="628" y2="169" stroke="#1d4ed8" stroke-width="2" marker-end="url(#arr)"/>

  <g transform="translate(630,132)">
    <rect width="268" height="74" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.2"/>
    <rect width="268" height="6" rx="3" fill="#1d4ed8"/>
    <text x="12" y="28" font-size="12" font-weight="700" fill="#1e40af">৭. ওয়েব ড্যাশবোর্ড ও রিপোর্ট</text>
    <text x="12" y="47" font-size="10.5" fill="#334155">gridforge-flax.vercel.app (Light/Dark)</text>
    <text x="12" y="63" font-size="9.5" fill="#64748b">claims.json · strict CSP · offline HTML · 5/5 CI</text>
  </g>
</svg>
"""


def _build_html(shots: dict[str, Path]) -> str:
    claims = json.loads((SITE_DIR / "assets" / "claims.json").read_text(encoding="utf-8"))
    run_dir = EXP_DIR / "run_b160db1a"
    v13_dir = EXP_DIR / "v1_3_exploratory"
    v15_dir = EXP_DIR / "v1_5_research"

    summary_df = pd.read_csv(run_dir / "summary_metrics.csv")
    scen_df = pd.read_csv(run_dir / "scenario_results.csv")
    paired_df = pd.read_csv(run_dir / "paired_comparisons.csv")
    blk_df = pd.read_csv(run_dir / "block_bootstrap_check.csv")
    sens_df = pd.read_csv(run_dir / "sensitivity_results.csv")

    v13_a = pd.read_csv(v13_dir / "exp_a_paired_cis.csv")
    v13_b = pd.read_csv(v13_dir / "exp_b_paired_cis.csv")
    v13_c = pd.read_csv(v13_dir / "exp_c_24kwh_54_paired_cis.csv")

    s1 = pd.read_csv(v15_dir / "study1_terminal_soc.csv")
    s2 = pd.read_csv(v15_dir / "study2_integrality_gap.csv")
    s3 = pd.read_csv(v15_dir / "study3_ensemble_k_seed.csv")
    s4 = pd.read_csv(v15_dir / "study4_p1b_validation_stability.csv")
    s5_ci = pd.read_csv(v15_dir / "study5_hybrid_paired_cis.csv")
    s6 = pd.read_csv(v15_dir / "study6_n54_sensitivities.csv")
    s7 = pd.read_csv(v15_dir / "study7_archetypes_horizons.csv")
    s8 = pd.read_csv(v15_dir / "study8_capex_payback.csv")

    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    v15_cfg = load_yaml_config(REPO_ROOT / "configs" / "v1_5_research.yaml")
    cvar_map = (
        scen_df.groupby("policy_name", sort=False)["total_objective_bdt"].apply(_cvar95).to_dict()
    )

    # Embedded images
    ui = {k: _b64_img(p) for k, p in shots.items()}
    fig_names = {
        "f06": "06_cost_vs_ens_pareto.png",
        "f07": "07_policy_metric_distributions.png",
        "f08": "08_regret_distributions.png",
        "f09": "09_sensitivity_tornado.png",
        "f10": "10_p3_failure_case_timeline.png",
        "f11": "11_v1_3_exploratory_summary.png",
        "f12": "12_v1_5_research_summary.png",
    }
    figs = {k: _b64_img(FIG_DIR / fn) for k, fn in fig_names.items()}

    # Build summary table rows
    sum_rows = []
    for _, r in summary_df.iterrows():
        pid = str(r["policy_name"])
        bn, badge = POLICY_BN.get(pid, (pid, pid))
        cvar_v = float(cvar_map.get(pid, 0.0))
        sum_rows.append(
            f"<tr><td><strong>{html.escape(bn)}</strong><div class='sub'>{html.escape(badge)}</div></td>"
            f"<td class='num'>{float(r['mean_total_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['median_total_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['p95_total_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{cvar_v:,.2f}</td>"
            f"<td class='num'>{float(r['mean_adj_op_cost_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['mean_crit_ens_kwh']):.4f}</td>"
            f"<td class='num'>{int(r['crit_ens_pos_scenarios'])}/135</td>"
            f"<td class='num'>{float(r['mean_gen_starts']):.2f}</td>"
            f"<td class='num'>{int(r['total_solver_failures'])}</td></tr>"
        )

    # Paired bootstrap rows (key comparisons)
    pair_rows = []
    for _, r in paired_df.iterrows():
        if str(r["metric"]) == "noncritical_ens_kwh":
            continue
        pa_bn = POLICY_BN.get(str(r["policy_a"]), (str(r["policy_a"]), ""))[1]
        pb_bn = POLICY_BN.get(str(r["policy_b"]), (str(r["policy_b"]), ""))[1]
        md = float(r["mean_diff"])
        m_lbl = {
            "total_objective_bdt": "Total Obj. (BDT)",
            "adjusted_operating_cost_bdt": "Adj. Op Cost (BDT)",
            "critical_ens_kwh": "Crit. ENS (kWh)",
        }.get(str(r["metric"]), str(r["metric"]))
        ci = f"[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]"
        pair_rows.append(
            f"<tr><td>{html.escape(pa_bn)} − {html.escape(pb_bn)}</td>"
            f"<td>{html.escape(m_lbl)}</td>"
            f"<td class='num'><strong>{md:+.2f}</strong></td>"
            f"<td class='num'>{ci}</td>"
            f"<td class='num'>{float(r['pct_a_better']):.1f}%</td>"
            f"<td class='num'>{'হ্যাঁ' if bool(r['excludes_zero']) else 'না'}</td></tr>"
        )

    # Block bootstrap rows
    blk_rows = []
    for _, r in blk_df.iterrows():
        blk_rows.append(
            f"<tr><td>{html.escape(str(r['policy_a']))} − {html.escape(str(r['policy_b']))}</td>"
            f"<td>{html.escape(str(r['metric']))}</td>"
            f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
            f"<td class='num'>[{float(r['scenario_ci_low_95']):+.2f}, {float(r['scenario_ci_high_95']):+.2f}]</td>"
            f"<td class='num'><strong>[{float(r['block_ci_low_95']):+.2f}, {float(r['block_ci_high_95']):+.2f}]</strong></td></tr>"
        )

    # Sensitivity rows
    sens_rows = []
    for _, r in sens_df.iterrows():
        sens_rows.append(
            f"<tr><td>{html.escape(str(r['case_label']))}</td>"
            f"<td class='num'>{int(r['n_scenarios'])}</td>"
            f"<td class='num'>{float(r['p1b_mean_obj_bdt']):,.2f}</td>"
            f"<td class='num'>{float(r['p3_mean_obj_bdt']):,.2f}</td>"
            f"<td class='num'><strong>{float(r['p1b_minus_p3_obj_bdt']):+.2f}</strong></td>"
            f"<td class='num'>{float(r['p1b_mean_crit_ens_kwh']):.4f}</td>"
            f"<td class='num'>{float(r['p3_mean_crit_ens_kwh']):.4f}</td></tr>"
        )

    # v1.3 table rows
    def _v13_rows(df: pd.DataFrame, lbl: str) -> str:
        out = []
        for _, r in df[df["metric"] == "total_objective_bdt"].iterrows():
            out.append(
                f"<tr><td><strong>{html.escape(lbl)}</strong></td>"
                f"<td>{html.escape(str(r['policy_a']))} − {html.escape(str(r['policy_b']))}</td>"
                f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
                f"<td class='num'>[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]</td>"
                f"<td class='num'>{float(r['pct_a_better']):.1f}%</td></tr>"
            )
        return "".join(out)

    v13_tbl_rows = (
        _v13_rows(v13_a, "বেসলাইন দাম (13 BDT, 105 BDT/L)")
        + _v13_rows(v13_b, "ডিসেম্বর ২০২৬ দাম (16.13 BDT, 135 BDT/L)")
        + _v13_rows(v13_c, "24 kWh ব্যাটারি চেক (N=54)")
    )

    # v1.5 table rows
    s1_rows = "".join(
        f"<tr><td class='num'>{float(r['terminal_soc_bdt_per_kwh']):.2f}</td>"
        f"<td class='num'>{float(r['p3_mean_obj_bdt']):,.2f}</td>"
        f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
        f"<td class='num'>[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]</td>"
        f"<td class='num'>{float(r['mean_gen_starts']):.2f}</td></tr>"
        for _, r in s1.iterrows()
    )
    s2_gap = float(s2["gap_relaxed_minus_exact_bdt"].mean())
    s2_ratio = float(s2["solve_ms_exact"].mean() / max(s2["solve_ms_relaxed"].mean(), 1e-6))

    s3_rows = "".join(
        f"<tr><td class='num'>{int(r['ensemble_k'])}</td>"
        f"<td class='num'>{float(r['mean_obj_across_seeds_bdt']):,.2f}</td>"
        f"<td class='num'>{float(r['std_obj_across_seeds_bdt']):.2f}</td>"
        f"<td class='num'>{float(r['mean_solve_ms']):.1f} ms</td></tr>"
        for _, r in s3.iterrows()
    )
    s4_agg = s4.groupby("threshold", as_index=False).agg(
        mean_obj=("mean_total_obj_bdt", "mean"),
        std_obj=("mean_total_obj_bdt", "std"),
        ens=("mean_crit_ens_kwh", "mean"),
    )
    s4_rows = "".join(
        f"<tr><td class='num'><strong>{float(r['threshold']):.2f}</strong></td>"
        f"<td class='num'>{float(r['mean_obj']):,.2f}</td>"
        f"<td class='num'>{float(r['std_obj']):.2f}</td>"
        f"<td class='num'>{float(r['ens']):.4f}</td></tr>"
        for _, r in s4_agg.iterrows()
    )

    s5_rows = "".join(
        f"<tr><td><strong>{html.escape(str(r['price_regime']))}</strong></td>"
        f"<td>{html.escape(str(r['policy_a']))} − {html.escape(str(r['policy_b']))}</td>"
        f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
        f"<td class='num'>[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]</td>"
        f"<td class='num'>{float(r['pct_a_better']):.1f}%</td></tr>"
        for _, r in s5_ci[s5_ci["metric"] == "total_objective_bdt"].iterrows()
    )
    s6_rows = "".join(
        f"<tr><td>{html.escape(str(r['case_label']))}</td>"
        f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
        f"<td class='num'>[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]</td>"
        f"<td class='num'>{float(r['p1b_mean_crit_ens_kwh']):.4f} → {float(r['p3_mean_crit_ens_kwh']):.4f}</td></tr>"
        for _, r in s6.iterrows()
    )
    s7_rows = "".join(
        f"<tr><td>{html.escape(str(r['case_label']))}</td>"
        f"<td class='num'>{int(r['hours'])}h</td>"
        f"<td class='num'><strong>{float(r['mean_diff']):+.2f}</strong></td>"
        f"<td class='num'>[{float(r['ci_low_95']):+.2f}, {float(r['ci_high_95']):+.2f}]</td></tr>"
        for _, r in s7.iterrows()
    )
    s8_parts = []
    for _, r in s8.iterrows():
        cons = _compute_capex_conservative_row(r, v15_cfg, base_cfg)
        b_sh = int(round(float(r["bess_displaced_share"]) * 100))
        l_sh = int(round(cons["low_share"] * 100))
        s8_parts.append(
            f"<tr><td>{html.escape(str(r['regime']))}</td>"
            f"<td class='num'>{b_sh}% → {l_sh}%</td>"
            f"<td class='num'>{float(r['simple_payback_years']):.1f} → {cons['low_payback']:.1f} বছর</td>"
            f"<td class='num'><strong>{float(r['npv_10yr_bdt']):+,.0f} → {cons['low_npv']:+,.0f}</strong></td></tr>"
        )
    s8_rows = "".join(s8_parts)

    gen_idle = base_cfg["generator"]["fuel_idle_litres_per_hour"]["value"]
    gen_slope = base_cfg["generator"]["fuel_litres_per_kwh"]["value"]
    batt_deg = base_cfg["battery"]["degradation_cost_bdt_per_kwh"]["value"]
    gen_start_fee = base_cfg["generator"]["start_cost_bdt"]["value"]

    glossary_items: list[tuple[str, str]] = [
        (
            "SOC (State of Charge — ব্যাটারির চার্জ লেভেল)",
            "ব্যাটারিতে বর্তমানে কত শতাংশ চার্জ জমা আছে। GridForge-এ 12 kWh ব্যাটারি সবসময় 20% থেকে 90% সীমার মধ্যে চালানো হয় যাতে ব্যাটারির আয়ু দীর্ঘ থাকে।",
        ),
        (
            "ENS (Energy Not Served — অপূরণকৃত বিদ্যুৎ চাহিদা)",
            "কোনো ঘণ্টায় দোকানদার যে পরিমাণ বিদ্যুৎ চেয়েছেন কিন্তু গ্রিড, ব্যাটারি বা জেনারেটর দিতে পারেনি (একক: kWh)। ক্রিটিক্যাল ENS মানে ফ্রিজ, আলো বা POS মেশিন বন্ধ থাকা।",
        ),
        (
            "VoLL (Value of Lost Load — বিদ্যুৎ না থাকার ক্ষতির মূল্য)",
            "এক ইউনিট (1 kWh) বিদ্যুৎ না থাকলে দোকানের যে আর্থিক ক্ষতি ও অসুবিধা হয় তার অনুমানমূলক পেনাল্টি। এখানে ক্রিটিক্যাল লোডের জন্য 500 BDT/kWh এবং নন-ক্রিটিক্যালের জন্য 50 BDT/kWh ধরা হয়েছে।",
        ),
        (
            "MPC (Model Predictive Control — রোলিং-হরাইজন প্ল্যানার)",
            "এমন একটি স্মার্ট কন্ট্রোল পদ্ধতি যা প্রতি ঘণ্টায় সামনের ১২ ঘণ্টার (horizon) সম্ভাব্য চাহিদা ও লোডশেডিং অনুমান করে সবচেয়ে সাশ্রয়ী সিদ্ধান্ত নেয়, কিন্তু প্রয়োগ করে শুধু বর্তমান ঘণ্টার সিদ্ধান্ত।",
        ),
        (
            "Stochastic MPC (অনিশ্চয়তা-সচেতন প্ল্যানার — P3)",
            "একটি মাত্র ভবিষ্যদ্বাণীর ওপর ভরসা না করে একসাথে ৬টি ভিন্ন সম্ভাব্য ভবিষ্যৎ (ensemble scenario) বিবেচনা করে সিদ্ধান্ত নেয়। হঠাৎ লোডশেডিং হলে P2-এর চেয়ে অনেক ভালো কাজ করে।",
        ),
        (
            "MILP (Mixed-Integer Linear Programming)",
            "এক ধরনের গাণিতিক অপ্টিমাইজেশন পদ্ধতি যেখানে সাধারণ সংখ্যা (যেমন কত kW বিদ্যুৎ নেব) এবং হ্যাঁ/না সিদ্ধান্ত (যেমন জেনারেটর চালু করব কি না — 0 বা 1) একসাথে সমাধান করা হয়।",
        ),
        (
            "HiGHS Solver",
            "SciPy-এর ভেতরে থাকা একটি দ্রুত ও ওপেন-সোর্স MILP অপ্টিমাইজেশন ইঞ্জিন। GridForge প্রতি ঘণ্টায় এই সলভার দিয়ে P2, P3 এবং P4 সমাধান করে।",
        ),
        (
            "Willans-Line Fuel Curve (ডিজেল খরচের বাস্তব সমীকরণ)",
            "বাস্তব জেনারেটর শূন্য লোডে চালু থাকলেও তেল পোড়ায়। তাই জ্বালানি খরচ ধরা হয়েছে: Fuel = 0.35 L/h (আইডল) + 0.28 L/kWh × Output (kW)।",
        ),
        (
            "Min-On-Time (ন্যূনতম চলার সময়)",
            "একবার ডিজেল জেনারেটর চালু করলে কমপক্ষে ২ ঘণ্টা একটানা চালাতে হয়। এটি বারবার অন-অফ হওয়া (short-cycling) ও ইঞ্জিনের ক্ষতি রোধ করে।",
        ),
        (
            "Battery Throughput (ব্যাটারি থ্রুপুট)",
            "ব্যাটারির ভেতর দিয়ে মোট যত বিদ্যুৎ ঢুকেছে এবং বের হয়েছে তার যোগফল (Charge + Discharge kWh)। ব্যাটারি ক্ষয়ের খরচ (4 BDT/kWh) এই মোট থ্রুপুটের ওপর ধরা হয়।",
        ),
        (
            "Terminal Battery Valuation (শেষ সময়ের ব্যাটারির মূল্য)",
            "৭২ ঘণ্টার শেষে যদি কোনো পলিসি ব্যাটারি খালি করে ফেলে, তবে তাকে বাড়তি সুবিধা না দিতে শুরুর 70% SOC-এর তুলনায় কম বা বেশি চার্জ থাকার আর্থিক সমন্বয় যোগ/বিয়োগ করা হয়।",
        ),
        (
            "Total Objective বনাম Operating Cost",
            "Raw Operating Cost = গ্রিড + ডিজেল + ব্যাটারি ক্ষয় + স্টার্ট ফি। Adjusted Operating Cost = এর সাথে Terminal Battery Valuation যোগ। Total Objective = Adjusted Operating Cost + অপূরণকৃত বিদ্যুতের পেনাল্টি (ENS Penalty)।",
        ),
        (
            "Regret (হাইন্ডসাইট ফ্লোরের চেয়ে বাড়তি খরচ)",
            "একটি বাস্তবসম্মত পলিসির খরচ থেকে ভবিষ্যৎ-জানা তাত্ত্বিক সেরা পলিসির (P4 Oracle) খরচ বাদ দিলে যা থাকে। Regret 0 হওয়া মানে একেবারে নিখুঁত সিদ্ধান্ত।",
        ),
        (
            "P90 / P95 (৯০তম ও ৯৫তম পার্সেন্টাইল)",
            "১৩৫টি রানের মধ্যে ৯০% বা ৯৫% রান এই মানের নিচে থাকে। এটি শুধু গড় (mean) না দেখে খারাপ দিনগুলোতে খরচ কতটা বাড়তে পারে তা দেখায়।",
        ),
        (
            "CVaR 95% (Conditional Value at Risk — সবচেয়ে খারাপ ৫% গড়)",
            "সবচেয়ে খারাপ ৫% রানের গড় খরচ। যেমন: যদি ১টি পলিসির CVaR 95% অনেক বেশি হয়, তবে বিরল খারাপ পরিস্থিতিতে তার বড় লোকসান হওয়ার ঝুঁকি বেশি।",
        ),
        (
            "Paired Bootstrap 95% CI (কনফিডেন্স ইন্টারভাল)",
            "দুটি পলিসিকে ঠিক একই ১৩৫টি সিনারিওতে তুলনা করে ২,০০০ বার রিস্যাম্পলিং করে ৯৫% আস্থার সীমা বের করা। যদি সীমার ভেতরে 0 না থাকে, তবে পার্থক্যটি পরিসংখ্যানগতভাবে তাৎপর্যপূর্ণ (statistically significant)।",
        ),
        (
            "Block-Aware Cluster Bootstrap",
            "যেহেতু ১৩৫ × ৩ = ৪০৫টি ব্লক ড্র এসেছে ২০০টি ইউনিক PGCB দিন থেকে (কিছু দিন একাধিকবার ব্যবহৃত), তাই একই দিনের প্রভাব আলাদাভাবে ধরে রিস্যাম্পল করে শক্তিশালী CI বের করার পদ্ধতি।",
        ),
        (
            "Practical Threshold (বাস্তবিক গুরুত্বের সীমা — ২৫ টাকা)",
            "পরিসংখ্যানগতভাবে পার্থক্য থাকলেই তা বাস্তবে লাভজনক হয় না। তাই টেস্টের আগেই ঠিক করা হয়েছিল যে ৩ দিনে কমপক্ষে 25 BDT পার্থক্য হলে তবেই তাকে বাস্তবে গুরুত্বপূর্ণ ধরা হবে।",
        ),
        (
            "Integrality Gap (রিল্যাক্সেশন ব্যবধান)",
            "দ্রুত সমাধানের জন্য ভবিষ্যতের ধাপগুলোর (k ≥ 1) হ্যাঁ/না বাইনারি ভ্যারিয়েবল রিল্যাক্স করলে আসল exact MILP-এর তুলনায় খরচের যে ব্যবধান তৈরি হয়। আমাদের Study 2-তে এটি +32.19 BDT।",
        ),
        (
            "CAPEX, Simple Payback ও NPV (১০ বছরের বিনিয়োগ হিসাব)",
            "CAPEX = শুরুতে যন্ত্রপাতি কেনার খরচ। Simple Payback = কত বছরে ডিজেল সাশ্রয় দিয়ে সেই বাড়তি খরচ উঠে আসে। NPV (Net Present Value) = ১০% ডিসকাউন্ট রেটে ১০ বছরের মোট বর্তমান লাভ/লোকসান।",
        ),
        (
            "Pre-registration ও Zero Future Leakage (সততা ও পক্ষপাতমুক্ততা)",
            "টেস্ট চালানোর আগেই নিয়ম ও সীমা লিখে রাখা (Pre-registration) এবং P4 ছাড়া কোনো পলিসিকেই ভবিষ্যতের ডেটা দেখতে না দেওয়া (Causality / Zero Leakage)।",
        ),
        (
            "SHA256SUMS ও Strict CSP (রিপ্রোডিউসিবিলিটি ও নিরাপত্তা)",
            "SHA256SUMS প্রতিটি ফ্রোজেন রেজাল্ট ফাইলের ডিজিটাল ফিঙ্গারপ্রিন্ট সংরক্ষণ করে যাতে কেউ গোপনে ফলাফল বদলাতে না পারে। Strict CSP (style-src 'self', script-src 'self') ওয়েবসাইটকে অনিরাপদ ইনলাইন কোড থেকে রক্ষা করে।",
        ),
    ]
    glossary_html = "".join(
        f"<div class='gloss-card'><h4>{html.escape(term)}</h4><p>{html.escape(desc)}</p></div>"
        for term, desc in glossary_items
    )

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8" />
<title>GridForge v{__version__} — সম্পূর্ণ A-to-Z বাংলা গাইড</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 14mm 17mm 14mm;
    @bottom-left {{
      content: "GridForge v{__version__} · সম্পূর্ণ A-to-Z বাংলা গাইড · gridforge-flax.vercel.app";
      font-family: "Nirmala UI", "Kalpurush", sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "পৃষ্ঠা " counter(page) " / " counter(pages);
      font-family: "Nirmala UI", "Kalpurush", sans-serif;
      font-size: 7.5pt;
      color: #334155;
      font-weight: 600;
    }}
  }}
  @page :first {{
    margin: 0;
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Nirmala UI", "Kalpurush", "Segoe UI", sans-serif;
    font-size: 9.8pt;
    line-height: 1.66;
    color: #0f172a;
    background: #ffffff;
  }}

  /* Cover page */
  .cover {{
    width: 210mm;
    min-height: 296mm;
    background: linear-gradient(155deg, #0b1220 0%, #111c35 55%, #1d4ed8 145%);
    color: #f8fafc;
    padding: 26mm 18mm 20mm 18mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
  }}
  .cover-eyebrow {{
    display: inline-block;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #93c5fd;
    background: rgba(59, 130, 246, 0.18);
    border: 1px solid rgba(147, 197, 253, 0.32);
    padding: 5px 12px;
    border-radius: 999px;
    margin-bottom: 18px;
  }}
  .cover h1 {{
    font-size: 30pt;
    line-height: 1.18;
    margin: 0 0 12px 0;
    letter-spacing: -0.02em;
    color: #ffffff;
  }}
  .cover-sub {{
    font-size: 13pt;
    line-height: 1.55;
    color: #cbd5e1;
    max-width: 158mm;
    margin: 0 0 26px 0;
  }}
  .cover-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 14px 0 26px 0;
  }}
  .cover-kpi {{
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 12px;
    padding: 12px 11px;
  }}
  .cover-kpi .big {{
    font-size: 15.5pt;
    font-weight: 800;
    color: #ffffff;
    line-height: 1.15;
  }}
  .cover-kpi .lbl {{
    font-size: 7.7pt;
    color: #cbd5e1;
    margin-top: 4px;
    line-height: 1.35;
  }}
  .cover-toc {{
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 12px;
    padding: 14px 16px;
  }}
  .cover-toc h3 {{
    font-size: 9.5pt;
    margin: 0 0 8px 0;
    color: #93c5fd;
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }}
  .toc-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 18px;
    font-size: 8.6pt;
    color: #e2e8f0;
  }}
  .cover-footer {{
    border-top: 1px solid rgba(255, 255, 255, 0.2);
    padding-top: 12px;
    font-size: 8.4pt;
    color: #cbd5e1;
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }}
  .cover-footer a {{ color: #93c5fd; text-decoration: none; }}
  .cover-footer code {{ background: rgba(255, 255, 255, 0.16); color: #f8fafc; }}

  /* Headings & typography */
  .chapter-start {{ page-break-before: always; }}
  .ch-tag {{
    display: inline-block;
    font-size: 7.5pt;
    font-weight: 700;
    color: #1e40af;
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    padding: 2px 9px;
    border-radius: 999px;
    margin-bottom: 5px;
  }}
  h2 {{
    font-size: 16.5pt;
    line-height: 1.28;
    color: #0b1220;
    margin: 2px 0 9px 0;
    padding-bottom: 5px;
    border-bottom: 2px solid #1d4ed8;
    break-after: avoid;
  }}
  h3 {{
    font-size: 11.4pt;
    color: #1e3a8a;
    margin: 13px 0 5px 0;
    break-after: avoid;
  }}
  h4 {{
    font-size: 9.8pt;
    color: #0b1220;
    margin: 0 0 3px 0;
  }}
  p {{ margin: 0 0 7px 0; }}
  ul, ol {{ margin: 4px 0 8px 0; padding-left: 18px; }}
  li {{ margin-bottom: 3.5px; }}
  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.3pt;
    background: #f1f5f9;
    padding: 1px 4px;
    border-radius: 4px;
    color: #0f172a;
  }}

  /* Boxes & cards */
  .callout {{
    background: #f8fafc;
    border-left: 4px solid #1d4ed8;
    border-radius: 0 8px 8px 0;
    padding: 9px 12px;
    margin: 9px 0;
    font-size: 9.1pt;
    break-inside: avoid;
  }}
  .callout-warn {{
    background: #fffbeb;
    border-left-color: #d97706;
  }}
  .callout-good {{
    background: #ecfdf5;
    border-left-color: #059669;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
    margin: 8px 0;
  }}
  .grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 9px;
    margin: 8px 0;
  }}
  .info-card {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 9px 11px;
    font-size: 8.8pt;
    break-inside: avoid;
  }}
  .info-card h4 {{ color: #1e40af; font-size: 9.5pt; margin-bottom: 4px; }}
  .gloss-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-top: 8px;
  }}
  .gloss-card {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 7px 10px;
    font-size: 8.4pt;
    line-height: 1.5;
    break-inside: avoid;
  }}
  .gloss-card h4 {{ color: #1e3a8a; font-size: 8.8pt; margin-bottom: 2px; }}

  /* Figures & screenshots */
  figure {{
    margin: 9px 0 11px 0;
    padding: 7px;
    border: 1px solid #e2e8f0;
    border-radius: 9px;
    background: #ffffff;
    break-inside: avoid;
  }}
  figure img {{
    width: 100%;
    height: auto;
    display: block;
    border-radius: 5px;
    border: 1px solid #f1f5f9;
  }}
  figcaption {{
    margin-top: 6px;
    font-size: 8.1pt;
    color: #475469;
    line-height: 1.45;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 7px 0 10px 0;
    font-size: 7.9pt;
    break-inside: auto;
  }}
  thead {{ display: table-header-group; }}
  tr {{ break-inside: avoid; }}
  th {{
    background: #eff6ff;
    color: #1e3a8a;
    text-align: left;
    padding: 5px 6px;
    border-bottom: 1.5px solid #93c5fd;
    font-weight: 700;
  }}
  td {{
    padding: 4.5px 6px;
    border-bottom: 1px solid #e2e8f0;
    vertical-align: top;
  }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .sub {{ font-size: 6.9pt; color: #64748b; }}

  .grid-2 > div {{ break-inside: avoid; }}
  .grid-2 table {{ break-inside: avoid; }}
  .sw-row {{
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 8px;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    font-size: 8.4pt;
    margin-bottom: 4px;
    break-inside: avoid;
  }}
  .sw-box {{
    width: 24px;
    height: 10px;
    border-radius: 2px;
    flex-shrink: 0;
  }}
  pre {{
    background: #0f172a;
    color: #e2e8f0;
    padding: 9px 12px;
    border-radius: 8px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 8pt;
    line-height: 1.5;
    overflow-x: hidden;
    white-space: pre-wrap;
    break-inside: avoid;
  }}
  .qa-card {{
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 8px 11px;
    margin-bottom: 7px;
    background: #ffffff;
    break-inside: avoid;
    font-size: 8.9pt;
  }}
  .qa-card .q {{ font-weight: 700; color: #1e40af; margin-bottom: 3px; }}
</style>
</head>
<body>

<!-- COVER PAGE -->
<section class="cover">
  <div>
    <div class="cover-eyebrow">OPEN-SOURCE BACKUP-POWER BENCHMARK · BANGLADESH · v{__version__}</div>
    <h1>GridForge — সম্পূর্ণ<br/>A-to-Z বাংলা গাইড</h1>
    <p class="cover-sub">
      বাংলাদেশের একটি ছোট ব্যবসার জন্য গ্রিড বিদ্যুৎ, ব্যাটারি এবং ডিজেল জেনারেটর কীভাবে সবচেয়ে সাশ্রয়ী ও নির্ভরযোগ্যভাবে পরিচালনা করা যায় — তার সম্পূর্ণ কাজের পদ্ধতি, লাইভ ওয়েবসাইটের প্রতিটি সেকশন, সব ৭টি গ্রাফ এবং প্রতিটি টেকনিক্যাল টার্মের সহজ বাংলা ব্যাখ্যা।
    </p>

    <div class="cover-kpi-grid">
      <div class="cover-kpi">
        <div class="big">{claims["p3_vs_p1b_diff"]:+.2f} BDT</div>
        <div class="lbl">টিউনড রুল (P1b) বনাম P3 — সাধারণ রুল গড়ে এগিয়ে (সৎ ফলাফল)</div>
      </div>
      <div class="cover-kpi">
        <div class="big">{claims["v15_hybrid_dec26_diff"]} BDT</div>
        <div class="lbl">ডিসেম্বর ২০২৬ দামে P3_hybrid P1b-এর কাছাকাছি (সেরা নয়)</div>
      </div>
      <div class="cover-kpi">
        <div class="big">{claims["p3_vs_p2_diff"]:+.2f} BDT</div>
        <div class="lbl">সিঙ্গেল-ফোরকাস্ট (P2)-এর তুলনায় P3-এর সাশ্রয় (ফুল CI ≥ 25)</div>
      </div>
      <div class="cover-kpi">
        <div class="big">135 / 0</div>
        <div class="lbl">অদেখা সিনারিও / সলভার ফেইল (92,650 ঘণ্টার PGCB ডেটা ভিত্তিক)</div>
      </div>
    </div>

    <div class="cover-toc">
      <h3>সূচিপত্র (Table of Contents)</h3>
      <div class="toc-grid">
        <div><strong>অধ্যায় ১:</strong> মূল সমস্যা ও প্রোজেক্টের উদ্দেশ্য</div>
        <div><strong>অধ্যায় ৬:</strong> লাইভ ওয়েবসাইটের প্রতিটি সেকশন গাইড</div>
        <div><strong>অধ্যায় ২:</strong> সম্পূর্ণ সিস্টেম আর্কিটেকচার (A-to-Z)</div>
        <div><strong>অধ্যায় ৭:</strong> সব ৭টি গ্রাফ ও ফলাফলের ব্যাখ্যা</div>
        <div><strong>অধ্যায় ৩:</strong> PGCB ডেটা অডিট ও সিন্থেটিক আউটেজ</div>
        <div><strong>অধ্যায় ৮:</strong> সম্পূর্ণ বাংলা গ্লসারি (২২টি টার্ম)</div>
        <div><strong>অধ্যায় ৪:</strong> ফিজিক্স মডেল, খরচ ও ইকুইপমেন্ট</div>
        <div><strong>অধ্যায় ৯:</strong> রান করার ধাপ ও হ্যাকাথন জাজ Q&amp;A</div>
        <div><strong>অধ্যায় ৫:</strong> ৭টি মূল স্ট্র্যাটেজি + Hybrid কন্ট্রোলার</div>
        <div><strong>লিংক:</strong> gridforge-flax.vercel.app</div>
      </div>
    </div>
  </div>

  <div class="cover-footer">
    <div><strong>প্রস্তুতকারক:</strong> Ashikur Rahman · MIT License · Run <code>{html.escape(str(claims["run_id"]))}</code></div>
    <div>
      লাইভ সাইট: <a href="https://gridforge-flax.vercel.app/">gridforge-flax.vercel.app</a> ·
      GitHub: <a href="https://github.com/Ashikur14r/GridForge">github.com/Ashikur14r/GridForge</a>
    </div>
  </div>
</section>

<!-- CHAPTER 1 -->
<section>
  <span class="ch-tag">অধ্যায় ১ · Problem &amp; Motivation</span>
  <h2>মূল সমস্যা, বাস্তবতা ও প্রোজেক্টের উদ্দেশ্য</h2>
  <p>
    বাংলাদেশের ছোট দোকান, ফার্মেসি, রেস্তোরাঁ বা অফিসগুলোতে প্রতিদিন লোডশেডিং একটি সাধারণ সমস্যা। যখন বিদ্যুৎ চলে যায়, তখন দোকানদারের সামনে তিনটি শক্তির উৎস থাকে: <strong>ইউটিলিটি গ্রিড (Utility Grid)</strong>, <strong>ব্যাটারি স্টোরেজ (Battery Energy Storage / IPS)</strong>, এবং <strong>ডিজেল জেনারেটর (Diesel Generator)</strong>।
  </p>
  <p>
    ভুল সিদ্ধান্ত নিলে খরচ দ্রুত বেড়ে যায়: যেমন, অপ্রয়োজনে জেনারেটর চালু করলে দামি ডিজেল পোড়ে; আবার ব্যাটারি আগেভাগে খালি করে ফেললে হঠাৎ বড় লোডশেডিংয়ে ফ্রিজ, POS মেশিন বা আলো বন্ধ হয়ে ব্যবসার ক্ষতি হয়।
  </p>
  <div class="callout">
    <strong>GridForge-এর মূল প্রশ্ন:</strong> একজন ছোট ব্যবসায়ী কি <strong>সাধারণ নিয়ম (Rule-based threshold)</strong> ব্যবহার করে বেশি লাভবান হবেন, নাকি <strong>ভবিষ্যতের লোডশেডিং অনিশ্চয়তা-সচেতন স্মার্ট প্ল্যানার (Stochastic MPC)</strong> ব্যবহার করে?
  </div>
  <div class="grid-2">
    <div class="info-card">
      <h4>GridForge যা প্রমাণ করে (What it DOES show)</h4>
      <ul>
        <li>একই সিমুলেটর, একই খরচ ও একই ১৩৫টি অদেখা (held-out) সিনারিওতে ৭টি মূল কৌশলের নিরপেক্ষ তুলনা।</li>
        <li>অনিশ্চয়তা-সচেতন প্ল্যানার (<code>P3</code>) কীভাবে সিঙ্গেল-ফোরকাস্ট প্ল্যানারকে (<code>P2</code>) <strong>−189.21 BDT</strong> ব্যবধানে স্পষ্টভাবে হারায়।</li>
        <li>মূল বেঞ্চমার্কে সাধারণ রুল তিনটিই — <code>P1b</code> (+32.74 BDT), <code>P1c</code> (+23.95 BDT) এবং <code>P1</code> (+19.24 BDT) — গড়ে <code>P3</code>-কে হারিয়েছে; তবে <code>P3</code> আনটিউনড <code>P1</code>-এর ক্রিটিক্যাল ENS কমিয়েছে (0.0080 বনাম 0.0408 kWh)।</li>
        <li>ডিসেম্বর ২০২৬ দামে <strong>P3_hybrid</strong> ঘাটতি কমিয়ে <code>P1b</code>-এর কাছাকাছি (<strong>+4.58 BDT</strong>, CI শূন্য অতিক্রম করে — <em>কাছাকাছি, সেরা নয়</em>) এসেছে।</li>
      </ul>
    </div>
    <div class="info-card">
      <h4>GridForge যা দাবি করে না (Honest Limits)</h4>
      <ul>
        <li>এটি কোনো বাস্তব ফিডারের লোডশেডিংয়ের পূর্বাভাস (feeder outage prediction) দেয় না।</li>
        <li>এটি কোনো বাস্তব দোকানের মাপা বিদ্যুৎ-বিল বা মিটার ডেটা ব্যবহার করেনি — দোকানের আউটেজগুলো <strong>সিন্থেটিক সিনারিও (synthetic scenarios)</strong>।</li>
        <li>১০-বছরের CAPEX ও পেব্যাক টেবিলটি কেবল অনুমাননির্ভর প্রাথমিক স্ক্রিনিং (<em>illustrative screening</em>), বাস্তব লাভের গ্যারান্টি নয়।</li>
      </ul>
    </div>
  </div>
</section>

<!-- CHAPTER 2 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ২ · Full Architecture</span>
  <h2>সম্পূর্ণ সিস্টেম আর্কিটেকচার ও ওয়ার্কফ্লো (A-to-Z Pipeline)</h2>
  <p>
    GridForge এমনভাবে তৈরি করা হয়েছে যেন প্রতিটি ধাপ আলাদা, পরিষ্কার এবং যে কেউ নিজে চালিয়ে (reproduce) দেখতে পারেন। নিচের ফ্লোচার্টটি পুরো প্রোজেক্টের শুরু থেকে ওয়েবসাইট প্রকাশ হওয়া পর্যন্ত সম্পূর্ণ প্রক্রিয়াটি দেখায়:
  </p>
  <figure>
    {_architecture_svg()}
    <figcaption>চিত্র ২.১ — GridForge-এর সম্পূর্ণ ৭-ধাপের রিপ্রোডিউসিবল পাইপলাইন: PGCB ডেটা অডিট থেকে লাইভ Vercel ড্যাশবোর্ড ও 5/5 CI যাচাইকরণ পর্যন্ত।</figcaption>
  </figure>

  <h3>কোডবেসের প্রতিটি মডিউলের কাজ (<code>src/</code> ফোল্ডার)</h3>
  <table>
    <thead><tr><th>মডিউল / ফাইল</th><th>কাজ সহজ বাংলায়</th></tr></thead>
    <tbody>
      <tr><td><code>src/download_pgcb.py</code> ও <code>audit_pgcb.py</code></td><td>UCI ID 1175 থেকে PGCB ডেটা ডাউনলোড করে ডুপ্লিকেট, মিসিং গ্যাপ এবং অসম্ভব আউটলায়ার চিহ্নিত করে <code>pgcb_audited.csv</code> তৈরি করে।</td></tr>
      <tr><td><code>src/gridforge/features/stress.py</code></td><td>শুধু অতীতের ডেটা ব্যবহার করে (causal) রোলিং ২৪ ঘণ্টার জাতীয় গ্রিড-স্ট্রেস স্কোর ও ৩টি রেজিম (<code>0=normal, 1=moderate, 2=high</code>) তৈরি করে।</td></tr>
      <tr><td><code>src/gridforge/scenarios/generator.py</code></td><td>ক্রনোলজিক্যাল স্প্লিটের ২৪ ঘণ্টার ব্লক রিস্যাম্পল করে ৯টি ফ্যামিলির ৩-দিনের (72h) সিন্থেটিক আউটেজ ও দোকানের চাহিদা তৈরি করে।</td></tr>
      <tr><td><code>src/gridforge/simulation/simulator.py</code></td><td><strong>একক ফিজিক্স ইঞ্জিন (Single Source of Truth)।</strong> সব পলিসি এই একই <code>step()</code> ফাংশন দিয়ে চলে; অবৈধ অ্যাকশন দিলে সরাসরি <code>InfeasibleActionError</code> ছোড়ে।</td></tr>
      <tr><td><code>src/gridforge/policies/</code></td><td><code>baselines.py</code> (P1, P1b, P1c), <code>forecast.py</code> (causal পূর্বাভাস মডেল), <code>oracle.py</code> (P4), এবং <code>mpc.py</code> (P2, P3, P3_hybrid)।</td></tr>
      <tr><td><code>src/gridforge/evaluation/metrics.py</code></td><td>Paired Bootstrap 95% CI, Block-Aware Cluster Bootstrap, Regret, এবং CVaR/P95/Worst হিসাব করে।</td></tr>
      <tr><td><code>src/run_heldout_experiment.py</code></td><td>মূল ফ্রোজেন বেঞ্চমার্ক <code>run_b160db1a</code> (135 × 7 = 945 রান) সম্পন্ন করে।</td></tr>
      <tr><td><code>src/run_v1_3_exploratory.py</code> ও <code>run_v1_5_research.py</code></td><td>ফ্রোজেন রান স্পর্শ না করে নতুন সিডে (fresh seeds) ফলো-আপ ও ৮টি এক্সটেন্ডেড গবেষণা চালায়।</td></tr>
      <tr><td><code>src/dashboard/</code> ও <code>build_dashboard.py</code></td><td>CSV/JSON থেকে ডেটা নিয়ে <code>site/index.html</code>, <code>claims.json</code>, এবং ইন্টারনেট ছাড়া চলার মতো <code>gridforge_offline.html</code> তৈরি করে।</td></tr>
    </tbody>
  </table>

  <div class="callout callout-good">
    <strong>বড় সুবিধা — "No Silent Clipping":</strong> অনেক সিমুলেটরে পলিসি অবৈধ পাওয়ার চাইলে কোড চুপচাপ সেটি কেটে ঠিক করে দেয়, যা তুলনাকে অসৎ করে। GridForge-এ সব পলিসি একই কঠোর <code>step()</code> চেকার পার হয়।
  </div>
</section>

<!-- CHAPTER 3 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৩ · Data &amp; Scenarios</span>
  <h2>ডেটা সোর্স, অডিট ও সিন্থেটিক আউটেজ তৈরির প্রক্রিয়া</h2>
  <p>
    বৈজ্ঞানিক সততার জন্য GridForge-এ <strong>বাস্তব জাতীয় ডেটা</strong> এবং <strong>সিন্থেটিক দোকানের ডেটা</strong>-কে স্পষ্টভাবে আলাদা করা হয়েছে। প্রোজেক্টের প্রতিটি সংখ্যা ও প্যারামিটার নিচের ৫টি এভিডেন্স লেবেলের একটি বহন করে:
  </p>
  <div class="grid-3">
    <div class="info-card"><h4>observed_source_data</h4>সরাসরি মাপা বা অফিসিয়াল উৎস (যেমন: ৯২,৬৫০ ঘণ্টার PGCB ডেটা, BERC/BPC ট্যারিফ)।</div>
    <div class="info-card"><h4>derived_feature</h4>বাস্তব ডেটা থেকে ফর্মুলা দিয়ে বের করা ফিচার (যেমন: স্ট্রেস স্কোর, P1b-এর টিউনড 0.30 মান)।</div>
    <div class="info-card"><h4>engineering_assumption</h4>প্রকৌশলগত বাস্তব অনুমান (যেমন: ব্যাটারি ক্ষয় ৪ টাকা/kWh, VoLL ৫০০ টাকা/kWh)।</div>
  </div>
  <div class="grid-2">
    <div class="info-card"><h4>scenario_parameter</h4>পরীক্ষার জন্য ঠিক করা কনফিগারযোগ্য ইনপুট (যেমন: ৭২ ঘণ্টার এপিসোড, সিন্থেটিক আউটেজ ম্যাপিং)।</div>
    <div class="info-card"><h4>simulation_result</h4>সিমুলেটর চালিয়ে পাওয়া আউটপুট ফলাফল (সব টেবিল, চার্ট ও খরচ তুলনা)।</div>
  </div>

  <h3>১. PGCB জাতীয় গ্রিড ডেটা অডিট (UCI ID 1175)</h3>
  <ul>
    <li><strong>সময়কাল:</strong> ২০১৫ সালের ১৯ এপ্রিল থেকে ২০২৫ সালের ১৭ জুন পর্যন্ত মোট <strong>92,650 ঘণ্টা</strong> (DOI: <code>10.24432/C59P6V</code>)।</li>
    <li><strong>কেন গ্যাপ ফিল করা হয়নি:</strong> ডেটায় মিসিং ঘণ্টা বা অসম্ভব আউটলায়ার থাকলে আমরা সেগুলো বানিয়ে ভরে দিইনি; বরং আলাদা ফ্ল্যাগ দিয়ে বাদ রেখেছি যাতে ২৪ ঘণ্টার ব্লক কখনো ভাঙা ডেটা পার না করে।</li>
    <li><strong>ক্রনোলজিক্যাল স্প্লিট (ভবিষ্যৎ ফাঁস রোধ করতে):</strong>
      <ul>
        <li><code>train</code> (২০২২-০১-০১ → ২০২৩-০৬-৩০): শুধু স্ট্রেস থ্রেশহোল্ড শেখার জন্য।</li>
        <li><code>val</code> (২০২৩-০৭-০১ → ২০২৪-০৬-৩০): <code>P1b</code> ও <code>P3_hybrid</code> টিউন করার জন্য।</li>
        <li><code>test</code> (২০২৪-০৭-০১ → ২০২৫-০৬-১৭): চূড়ান্ত অদেখা বেঞ্চমার্ক (কখনো টিউনিংয়ে ব্যবহৃত হয়নি)।</li>
      </ul>
    </li>
    <li><strong>338 দিন বনাম 200 ইউনিক দিন:</strong> হেল্ড-আউট টেস্ট স্প্লিটে মোট <strong>338টি বৈধ ২৪ ঘণ্টার দিন</strong> ছিল (199 সাধারণ, 127 মাঝারি, 12 উচ্চ-স্ট্রেস)। ১৩৫টি ৩-দিনের সিনারিওর জন্য <code>135 × 3 = 405</code> বার রিপ্লেসমেন্টসহ দিন টেনে নেওয়ায় ঠিক <strong>200টি আলাদা (distinct) দিন</strong> ব্যবহৃত হয়েছে।</li>
  </ul>

  <h3>২. ৯টি সিনারিও ফ্যামিলি (৯ × ১৫ = ১৩৫টি টেস্ট রান)</h3>
  <table>
    <thead><tr><th>ফ্যামিলি (ইংরেজি আইডি)</th><th>সহজ বাংলা নাম</th><th>কী ধরনের পরিস্থিতি তৈরি করে</th></tr></thead>
    <tbody>
      <tr><td><code>normal_grid</code></td><td>স্বাভাবিক গ্রিড দিন</td><td>খুব কম ও ছোট লোডশেডিং।</td></tr>
      <tr><td><code>moderate_stress</code></td><td>মাঝারি গ্রিড স্ট্রেস</td><td>দিনের বেলা মাঝে মাঝে লোডশেডিং।</td></tr>
      <tr><td><code>high_stress</code></td><td>উচ্চ গ্রিড স্ট্রেস</td><td>জাতীয়ভাবে ভারী ঘাটতি ও ঘন ঘন কাট।</td></tr>
      <tr><td><code>short_outages</code></td><td>ঘন ঘন ছোট কাট</td><td>দ্রুত আসা-যাওয়া করা ১–২ ঘণ্টার আউটেজ।</td></tr>
      <tr><td><code>long_persistent_outages</code></td><td>দীর্ঘস্থায়ী লোডশেডিং</td><td>একটানা ৫–৬ ঘণ্টা বা বেশি বিদ্যুৎ না থাকা।</td></tr>
      <tr><td><code>repeated_outages_short_recovery</code></td><td>বিরতিহীন স্টপ-অ্যান্ড-গো কাট</td><td>অল্প সময়ের বিরতিতে বারবার বিদ্যুৎ যাওয়া।</td></tr>
      <tr><td><code>high_demand</code></td><td>অতিরিক্ত দোকান চাহিদা</td><td>স্বাভাবিকের চেয়ে ২৫% বেশি এসি/কুলিং লোড।</td></tr>
      <tr><td><code>forecast_error_demand_spikes</code></td><td>হঠাৎ চাহিদার স্পাইক</td><td>কাজের সময় হঠাৎ ৩৫%–৬৫% বাড়তি চাহিদা।</td></tr>
      <tr><td><code>combined_high_stress_high_demand</code></td><td>সবচেয়ে কঠিন কম্বো</td><td>উচ্চ গ্রিড স্ট্রেস + ২৫% বাড়তি চাহিদা একসাথে।</td></tr>
    </tbody>
  </table>
</section>

<!-- CHAPTER 4 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৪ · Physics &amp; Cost Model</span>
  <h2>ফিজিক্স মডেল, ইকুইপমেন্ট ও খরচের হিসাব</h2>
  <p>
    GridForge-এ একটি কাল্পনিক ছোট দোকান (সকাল ৯টা থেকে রাত ১০টা খোলা) মডেল করা হয়েছে। ভৌত নিয়ম ও খরচের প্রতিটি অংশ নিচে সহজ টেবিলে দেওয়া হলো:
  </p>

  <div class="grid-2">
    <div class="info-card">
      <h4>দোকানের বিদ্যুৎ চাহিদা ও ব্যাটারি</h4>
      <ul>
        <li><strong>গড় চাহিদা:</strong> <code>3.0 kW</code> (পিক <code>6.0 kW</code>)</li>
        <li><strong>ক্রিটিক্যাল লোড:</strong> <code>1.2 kW</code> (ফ্রিজ, আলো, POS)</li>
        <li><strong>ব্যাটারি (LFP):</strong> <code>12 kWh</code>, ইনভার্টার <code>5 kW</code></li>
        <li><strong>নিরাপদ চার্জ সীমা:</strong> <code>20% – 90%</code> (শুরু <code>70%</code>)</li>
        <li><strong>দক্ষতা:</strong> চার্জ <code>95%</code>, ডিসচার্জ <code>95%</code> (~৯০.২৫% রাউন্ড-ট্রিপ)</li>
        <li><strong>ব্যাটারি ক্ষয়:</strong> <code>{batt_deg} BDT/kWh</code> (চার্জ + ডিসচার্জ থ্রুপুটে; ~২২৫,০০০ টাকা 12 kWh প্যাক, ৩,০০০ সাইকেল × ১৯.২ kWh ≈ <strong>৩.৯১ → ৪.০ টাকা/kWh</strong>)</li>
      </ul>
    </div>
    <div class="info-card">
      <h4>ডিজেল জেনারেটর ও বেসলাইন দাম</h4>
      <ul>
        <li><strong>রেটেড ক্ষমতা:</strong> <code>5.0 kW</code></li>
        <li><strong>Willans-line তেল খরচ:</strong> <code>{gen_idle} L/h</code> (আইডল) + <code>{gen_slope} L/kWh</code></li>
        <li><strong>ন্যূনতম চলার সময়:</strong> <code>2 ঘণ্টা</code> (একবার চালু করলে)</li>
        <li><strong>স্টার্ট ফি:</strong> <code>{gen_start_fee} BDT/start</code> (প্রতিবার চালুর খরচ)</li>
        <li><strong>ফ্রোজেন v1.1 দাম:</strong> গ্রিড <code>13 BDT/kWh</code>, ডিজেল <code>105 BDT/L</code></li>
        <li><strong>ডিসেম্বর ২০২৬ বাস্তব দাম:</strong> গ্রিড <code>16.13 BDT/kWh</code> (+৫% ভ্যাট), ডিজেল <code>135 BDT/L</code></li>
      </ul>
    </div>
  </div>

  <div class="callout callout-warn">
    <strong>কেন v1.0 থেকে v1.1-এ ফিজিক্স আপডেট করা হয়েছিল?</strong><br/>
    প্রথম অডিটে একটি অবাস্তব ফাঁক ধরা পড়ে: শূন্য আইডলিং খরচ থাকায় স্মার্ট প্ল্যানার জেনারেটরকে 0 kW লোডে ২০+ ঘণ্টা চালু রেখে স্টার্ট ফি এড়িয়ে যেত! <strong>v1.1</strong>-এ বাস্তব Willans-line আইডলিং খরচ (<code>0.35 L/h</code>), <code>2 ঘণ্টার</code> min-on-time এবং LFP ব্যাটারি ওয়্যার (<code>4 BDT/kWh</code>) যোগ করে সম্পূর্ণ সৎ ফলাফল প্রকাশ করা হয়েছে।<br/>
    <strong>Erratum (2027-01-01 — ব্যাটারি ক্ষয়ের হিসাব সংশোধন):</strong> ফ্রোজেন <code>configs/base_case.yaml</code> ফাইলের হ্যাশ অক্ষত রাখতে ফাইলটি অপরিবর্তিত রাখা হয়েছে, আর <code>4.0 BDT/kWh</code> মানও অপরিবর্তিত আছে। মূল কমেন্টের <code>~120k BDT</code> সংক্ষিপ্ত হিসাবটি সংশোধন করে <code>docs/PREREGISTRATION.md</code>-এ নথিভুক্ত করা হয়েছে — সঠিক বাংলাদেশের বাজারভিত্তিক হিসাব হলো <code>~225,000 BDT / (3,000 × 19.2 kWh) = 3.91 ≈ 4.0 BDT/kWh</code>।
  </div>

  <h3>সবচেয়ে গুরুত্বপূর্ণ হিসাব: Operating Cost বনাম Total Objective</h3>
  <p>ওয়েবসাইটের মূল সংখ্যাগুলো বুঝতে নিচের ৩-স্তরের সূত্রটি মনে রাখলে আর কোনো বিভ্রান্তি থাকবে না:</p>
  <table>
    <thead><tr><th>খরচের নাম</th><th>ভেতরে কী কী যোগ হয়</th><th>সহজ উদাহরণ / কেন দরকার</th></tr></thead>
    <tbody>
      <tr>
        <td><strong>১. Raw Operating Cost</strong><br/><span class="sub">সরাসরি চালু রাখার খরচ</span></td>
        <td>গ্রিড বিল + ডিজেল খরচ + ব্যাটারি ক্ষয় + জেনারেটর স্টার্ট ফি।</td>
        <td>দোকানদারের আসল পকেট থেকে প্রতি মাসে যা যায়।</td>
      </tr>
      <tr>
        <td><strong>২. Adjusted Operating Cost</strong><br/><span class="sub">সমন্বয়কৃত অপারেটিং খরচ</span></td>
        <td><code>Raw Operating Cost</code> + <strong>Terminal Battery Valuation</strong> (৭২ ঘণ্টার শেষে ব্যাটারি ৭০%-এর কম বা বেশি থাকলে তার দাম)।</td>
        <td>যাতে কোনো পলিসি শেষ মুহূর্তে ব্যাটারি খালি করে "সস্তা" দেখানোর চিটিং করতে না পারে।</td>
      </tr>
      <tr>
        <td><strong>৩. Total Objective (মূল স্কোর)</strong><br/><span class="sub">হেডলাইন তুলনার মান</span></td>
        <td><code>Adjusted Operating Cost</code> + <strong>Unserved-Energy Penalty</strong> (ক্রিটিক্যাল <code>500 BDT/kWh</code>, নন-ক্রিটিক্যাল <code>50 BDT/kWh</code>)।</td>
        <td>টাকা বাঁচাতে গিয়ে ফ্রিজ/আলো বন্ধ রাখলে বড় জরিমানা ধরে ন্যায্য তুলনা নিশ্চিত করে।</td>
      </tr>
    </tbody>
  </table>
</section>

<!-- CHAPTER 5 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৫ · All Dispatch Strategies</span>
  <h2>৭টি মূল ব্যাকআপ স্ট্র্যাটেজি + নতুন Hybrid কন্ট্রোলার</h2>
  <p>ড্যাশবোর্ডে <code>P1b</code> বা <code>P3</code>-এর মতো সংক্ষিপ্ত কোড দেখলে যেন সাথে সাথে বুঝতে পারেন — এখানে প্রতিটি স্ট্র্যাটেজির সহজ বাংলা পরিচয় দেওয়া হলো:</p>

  <table>
    <thead><tr><th>কোড ও বাংলা নাম</th><th>কীভাবে সিদ্ধান্ত নেয়</th><th>মূল সুবিধা / সীমাবদ্ধতা</th></tr></thead>
    <tbody>
      <tr>
        <td><strong>P1 — সাধারণ ফিক্সড রুল</strong><br/><span class="sub">Baseline (25%)</span></td>
        <td>ব্যাটারি ২৫%-এ নামলে তবেই ডিজেল জেনারেটর চালু করে; গ্রিড ফিরলে ৯০% পর্যন্ত চার্জ করে।</td>
        <td>অত্যন্ত সহজ, কিন্তু দেরিতে জেনারেটর চালু হওয়ায় ১৮/১৩৫ রানে ক্রিটিক্যাল লোড বাদ পড়ে।</td>
      </tr>
      <tr>
        <td><strong>P1b — টিউনড থ্রেশহোল্ড রুল</strong><br/><span class="sub">Practical Default (30%)</span></td>
        <td>আলাদা ভ্যালিডেশন ডেটায় টিউন করে ৩০% নির্ধারিত; গ্রিড ফিরলেই ব্যাটারি ৯০% ভরে রাখে।</td>
        <td><strong>গড়ে সেরা বাস্তবসম্মত পলিসি!</strong> মাত্র ২/১৩৫ রানে ক্রিটিক্যাল ENS; কোনো ফোরকাস্টিং হার্ডওয়্যার লাগে না।</td>
      </tr>
      <tr>
        <td><strong>P1c — সন্ধ্যাকালীন রিজার্ভ রুল</strong><br/><span class="sub">Time-Aware Reserve</span></td>
        <td>দুপুর ১টা–রাত ১০টা (পিক সময়) ব্যাটারি ৫০%-এ থাকতেই জেনারেটর চালু করে বাড়তি রিজার্ভ রাখে।</td>
        <td>সবচেয়ে কম ক্রিটিক্যাল ENS (১/১৩৫), তবে বাড়তি ডিজেল জ্বলার কারণে খরচ P1b-এর চেয়ে একটু বেশি।</td>
      </tr>
      <tr>
        <td><strong>P2 — সিঙ্গেল-ফোরকাস্ট প্ল্যানার</strong><br/><span class="sub">Deterministic MPC</span></td>
        <td>সামনের ১২ ঘণ্টার মাত্র <em>একটি</em> গড় অনুমান (point forecast) ধরে অপ্টিমাইজ করে।</td>
        <td><strong>সবচেয়ে দুর্বল পলিসি!</strong> হঠাৎ লোডশেডিং হলেই ভুল করে (২৯/১৩৫ রানে ENS; P3-এর চেয়ে +189.21 BDT বেশি খরচ)।</td>
      </tr>
      <tr>
        <td><strong>P3 — আনসার্টেইনটি-অ্যাওয়ার প্ল্যানার</strong><br/><span class="sub">Research Arm · Stochastic MPC</span></td>
        <td>প্রতি ঘণ্টায় সামনের ১২ ঘণ্টার <strong>৬টি ভিন্ন সম্ভাব্য ভবিষ্যৎ</strong> বিবেচনা করে MILP সমাধান করে।</td>
        <td>৫৫.৬% একক রানে P1b-কে হারায় ও P2-কে −189.21 BDT-তে হারায়; কিন্তু কিছু খারাপ টেইল সিনারিওতে ৬ বার স্টার্ট নিয়ে গড়ে +32.74 BDT পিছিয়ে পড়ে।</td>
      </tr>
      <tr>
        <td><strong>P3-Mis — ভুল-ধারণা টেস্ট</strong><br/><span class="sub">Robustness Test</span></td>
        <td>P3-কে ইচ্ছা করে কম লোডশেডিংয়ের ভুল বিশ্বাস দিয়ে পরীক্ষা করা হয়।</td>
        <td>প্রমাণ করে যে মডেল কিছুটা ভুল হলেও P3 সম্পূর্ণ ভেঙে পড়ে না (গড়ে ২,৫৮৩ BDT, তবুও P2-এর চেয়ে অনেক ভালো)।</td>
      </tr>
      <tr>
        <td><strong>P4 — ভবিষ্যৎ-জানা তাত্ত্বিক সেরা</strong><br/><span class="sub">Oracle Lower Bound Only</span></td>
        <td>পুরো ৭২ ঘণ্টার আসল ভবিষ্যৎ আগে থেকেই জানে (বাস্তবে অসম্ভব)।</td>
        <td>শুধুমাত্র তুলনার "সর্বনিম্ন তাত্ত্বিক সীমা" (floor) হিসেবে ব্যবহৃত; বাস্তবে মোতায়েনযোগ্য নয়।</td>
      </tr>
      <tr>
        <td><strong>P3_hybrid — টেইল-গার্ডেড হাইব্রিড</strong><br/><span class="sub">Post-hoc Follow-up · Causal</span></td>
        <td>সাধারণ সময়ে <code>P3</code> চালায়, কিন্তু <strong>গ্রিড স্ট্রেস বেশি হলে (<code>regime ≥ 2</code>)</strong> বা <strong>ব্যাটারি ≤ ৩০% হলে</strong> সাথে সাথে <code>P1b</code> রুলে সুইচ করে।</td>
        <td><strong>পোস্ট-হক ফলো-আপ (P3 হারার পর ডিজাইনকৃত):</strong> নতুন N=54 টেস্টে মূল P3-কে −25.54 BDT (v1.1) ও −34.59 BDT (Dec 2026) হারায় এবং <code>P1b</code>-এর কাছাকাছি নিয়ে আসে (<strong>+4.58 BDT</strong>, CI শূন্য অতিক্রম করে — কাছাকাছি, সেরা নয়)।</td>
      </tr>
    </tbody>
  </table>
</section>

<!-- CHAPTER 6 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৬ · Full Website Guide</span>
  <h2>লাইভ ওয়েবসাইটের প্রতিটি সেকশন ও ইন্টারঅ্যাক্টিভ গাইড</h2>
  <p>
    লাইভ ড্যাশবোর্ড (<strong>https://gridforge-flax.vercel.app/</strong>) খোলামাত্র একজন দর্শক বা বিচারক কী দেখবেন এবং প্রতিটি বাটন/সেকশনের কাজ কী, তার স্ক্রিনশটসহ সম্পূর্ণ বাংলা গাইড:
  </p>

  <h3>৬.১ টপ ন্যাভিগেশন, দোকানদারের পরামর্শ বক্স ও হিরো সেকশন (<code>#overview</code>)</h3>
  <figure>
    <img src="{ui["hero"]}" alt="GridForge হিরো সেকশন স্ক্রিনশট" />
    <figcaption>চিত্র ৬.১ — ওয়েবসাইটের সংক্ষিপ্ত মূল পেজ (<code>index.html</code>): এক-বাক্যের মূল বার্তা, দোকানদারের জন্য 30% রুল বক্স + সিন্থেটিক-ডেটা সতর্কবার্তা এবং P1b-প্রধান ৩টি KPI কার্ড।</figcaption>
  </figure>
  <ul>
    <li><strong>২-পেজ গঠন (Streamlined Architecture):</strong> মূল পেজ (<code>index.html</code>) এখন সংক্ষিপ্ত ও জাজ-ফ্রেন্ডলি (প্রায় ৪৫ KB); সব দীর্ঘ টেবিল, ৯ ফ্যামিলি চার্ট, বুটস্ট্র্যাপ CI, সেন্সিটিভিটি ও সম্পূর্ণ প্যারামিটার তালিকা রাখা হয়েছে আলাদা <strong><code>Research Details</code> (<code>research.html</code>)</strong> পেজে।</li>
    <li><strong>টপ ন্যাভবার:</strong> <code>Overview</code>, <code>Explorer</code>, <code>Guide</code>, <code>Trade-off</code>, <code>Failure</code>, <code>Hybrid</code>, <code>Limits</code>, এবং <strong><code>Research Details</code></strong>।</li>
    <li><strong>দোকানদারের জন্য সহজ বক্স:</strong> সিমুলেটেড সেটআপে ৩০% ব্যাটারিতে ডিজেল জেনারেটর চালু করে গ্রিড ফিরলে ৯০%-এ চার্জ করার পরামর্শ — ঠিক পাশেই সিন্থেটিক-ডেটা সতর্কবার্তা।</li>
    <li><strong>৩টি KPI কার্ড (মূল ফলাফল সবার আগে):</strong> প্রথম কার্ডেই স্পষ্টভাবে দেখায় <code>P3</code> গড়ে <code>P1b</code> (+32.74), <code>P1c</code> (+23.95) ও <code>P1</code> (+19.24) তিনটি সাধারণ রুলের চেয়েই বেশি খরচ করেছে, তবে আনটিউনড <code>P1</code>-এর ক্রিটিক্যাল ENS কমিয়েছে। দ্বিতীয় কার্ডে <code>P3_hybrid</code> (+4.58 BDT, <em>Close · Not Better</em>), আর তৃতীয় কার্ডে ক্রিটিক্যাল ENS ও <code>P2</code> তুলনা।</li>
  </ul>

  <h3>৬.২ ইন্টারঅ্যাক্টিভ ৩-দিনের আউটেজ এক্সপ্লোরার (<code>#explorer</code>)</h3>
  <figure>
    <img src="{ui["explorer"]}" alt="Interactive 3-Day Outage Explorer স্ক্রিনশট" />
    <figcaption>চিত্র ৬.২ — ইন্টারঅ্যাক্টিভ আউটেজ এক্সপ্লোরার: উপরে পাওয়ার সাপ্লাই ও চাহিদা (kW), নিচে ব্যাটারির চার্জ লেভেল (SOC %) এবং প্রতিটি আউটেজের আগে চার্জ কত ছিল তার ব্যাজ।</figcaption>
  </figure>
  <p><strong>প্রতিটি রঙ ও রেখার অর্থ (Chart Legend):</strong></p>
  <div class="grid-2">
    <div class="sw-row"><span class="sw-box" style="background:repeating-linear-gradient(-45deg,rgba(220,38,38,.25),rgba(220,38,38,.25) 3px,transparent 3px,transparent 6px);border:1px solid #dc2626"></span><strong>লাল হ্যাচড ব্যান্ড:</strong> গ্রিড আউটেজ (বিদ্যুৎ নেই)</div>
    <div class="sw-row"><span class="sw-box" style="border-top:2.5px dotted #475569;height:0"></span><strong>ডটেড ধূসর রেখা:</strong> দোকানের মোট চাহিদা (kW)</div>
    <div class="sw-row"><span class="sw-box" style="background:#0369a1;height:4px"></span><strong>নীল সলিড রেখা:</strong> ইউটিলিটি গ্রিড থেকে নেওয়া বিদ্যুৎ</div>
    <div class="sw-row"><span class="sw-box" style="border-top:3px dashed #b45309;height:0"></span><strong>কমলা ড্যাশড রেখা:</strong> ডিজেল জেনারেটরের উৎপাদন (kW)</div>
    <div class="sw-row"><span class="sw-box" style="background:#dc2626"></span><strong>লাল বার:</strong> অপূরণকৃত লোড (Unmet Load, kWh)</div>
    <div class="sw-row"><span class="sw-box" style="background:#0f766e;height:4px"></span><strong>টিল (সবুজাভ) রেখা + ডট:</strong> ব্যাটারি SOC % (20%–90%)</div>
  </div>
  <p>
    <strong>কীভাবে ব্যবহার করবেন:</strong> ড্রপডাউন থেকে যেকোনো সিনারিও (যেমন <em>"Failure Case: Back-to-Back Outages"</em>) বাছাই করুন, তারপর <strong>Compare: P1b vs P3</strong> চাপুন। দুটি গ্রাফ পাশাপাশি দেখাবে ও ওপরে কোনটি কত টাকা জিতল তা জানাবে। কিবোর্ডের <code>← / →</code> তীর চেপে ঘণ্টা ধরে ধরে মান পড়া যায়!
  </p>

  <h3>৬.৩ ডিসিশন গাইড ও ৭টি স্ট্র্যাটেজির কার্ড (<code>#guide</code>, <code>#strategies</code>)</h3>
  <figure>
    <img src="{ui["guide"]}" alt="Decision Guide স্ক্রিনশট" />
    <figcaption>চিত্র ৬.৩ — "Which Strategy Should a Shop Actually Pick?" সেকশন: কোন ধরনের লোডশেডিংয়ে কোন স্ট্র্যাটেজি বেছে নেওয়া উচিত তার সরাসরি পরামর্শ।</figcaption>
  </figure>
  <p>
    এই সেকশনটি একজন গবেষণার পাঠক বা দোকানদারকে সরাসরি সিদ্ধান্ত দেয়: <strong>দীর্ঘ/তীব্র লোডশেডিংয়ে</strong> P1b সেরা; <strong>ছোট/মাঝারি কাটে</strong> P3 সামান্য এগিয়ে; <strong>ছোট ব্যাটারিতে (6 kWh, N=54)</strong> P3 ক্রিটিক্যাল ENS <strong>99.6%</strong> কমায় (<code>0.0936 → 0.0004 kWh</code>, যদিও খরচের ৯৫% CI শূন্য অতিক্রম করে — আগের N=18 এর 97% ফলাফলটি ছিল প্রাথমিক); এবং <strong>P2 কখনোই ব্যবহার করা উচিত নয়</strong>।
  </p>

  <h3>৬.৪ Research Details পেজ: ফুল হেড-টু-হেড রেজাল্ট ও স্ট্যাটিস্টিক্যাল চেক (<code>research.html#benchmark</code>)</h3>
  <figure>
    <img src="{ui["benchmark"]}" alt="Research Details Full Results স্ক্রিনশট" />
    <figcaption>চিত্র ৬.৪ — আলাদা <code>research.html</code> পেজ: ১৮-কলামের পূর্ণ বেঞ্চমার্ক টেবিল, Paired ও Block-Aware বুটস্ট্র্যাপ, সেন্সিটিভিটি ও সম্পূর্ণ প্রোভেন্যান্স।</figcaption>
  </figure>
  <p>
    <strong>মোট ১৩৫টি অদেখা সিনারিওর মূল টেবিল (<code>run_b160db1a</code>, ০ সলভার ফেইল):</strong>
  </p>
  <table>
    <thead>
      <tr>
        <th>স্ট্র্যাটেজি</th><th class="num">গড় Obj.</th><th class="num">Median</th><th class="num">P95</th>
        <th class="num">CVaR 95%</th><th class="num">Adj. Op</th><th class="num">Crit ENS</th>
        <th class="num">ENS রান</th><th class="num">স্টার্ট</th><th class="num">ফেইল</th>
      </tr>
    </thead>
    <tbody>{"".join(sum_rows)}</tbody>
  </table>
  <p>
    এর নিচে আছে <strong>৯টি আউটেজ টাইপের বার চার্ট</strong> (<code>#families</code> — ছোট পার্থক্য স্পষ্ট করতে ৮৫% বেসলাইন জুম ব্যবহার করা হয়েছে, প্রতিটি বারের ওপর আসল BDT মান লেখা আছে), <strong>২,০০০ বুটস্ট্র্যাপ Paired Comparison টেবিল</strong>, <strong>Block-Aware Cluster Bootstrap</strong>, এবং <strong>Solver Runtime</strong> টেবিল।
  </p>

  <h3>৬.৫ হাইব্রিড ও রিয়েল-প্রাইস হাইলাইট (<code>#v15</code>), FAQ ও Footer</h3>
  <figure>
    <img src="{ui["v15"]}" alt="Hybrid Controller ও 6 kWh হাইলাইট সেকশন স্ক্রিনশট" />
    <figcaption>চিত্র ৬.৫ — মূল পেজের সংক্ষিপ্ত <code>#v15</code> হাইলাইট কার্ড: পোস্ট-হক হাইব্রিড কন্ট্রোলার ও 6 kWh ফলাফল, ৪-প্যানেল সারসংক্ষেপ চার্ট, এবং <code>research.html#v15</code>-এ যাওয়ার লিংক (যেখানে সব ৮টি স্টাডি ও ফর্মুলা-এস্টিমেট পেব্যাক ড্রয়ার রয়েছে)।</figcaption>
  </figure>
  <p>
    ওয়েবসাইটের একদম নিচে রয়েছে <strong>Assumptions &amp; FAQ</strong> সেকশন (যেখানে বাটন ক্লিক করে Engineering Assumptions, Scenario Parameters ও Derived Features আলাদা ফিল্টার করা যায়), এবং <strong>Footer</strong>-এ সরাসরি GitHub, রিপোর্টসমূহ, প্রি-রেজিস্ট্রেশন, দামের উৎস এবং PGCB ডেটাসেটের লিংক।
  </p>
</section>

<!-- CHAPTER 7 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৭ · Every Graph Explained</span>
  <h2>ওয়েবসাইটের প্রতিটি গ্রাফের বিস্তারিত ব্যাখ্যা (সব ৭টি চার্ট)</h2>
  <p>এই অধ্যায়ে ওয়েবসাইটে থাকা ৭টি মূল গ্রাফের প্রতিটি এম্বেড করে তার X-অক্ষ, Y-অক্ষ এবং মূল শিক্ষা সহজ বাংলায় ব্যাখ্যা করা হয়েছে:</p>

  <h3>৭.১ Cost vs. Unmet Critical Load Pareto (<code>Fig 06</code>)</h3>
  <figure>
    <img src="{figs["f06"]}" alt="Cost vs Critical ENS Pareto" />
    <figcaption><strong>কী দেখবেন:</strong> X-অক্ষ = গড় অপূরণকৃত ক্রিটিক্যাল বিদ্যুৎ (kWh, বামদিকে মানে ভালো)। Y-অক্ষ = গড় সমন্বয়কৃত অপারেটিং খরচ (BDT, নিচে মানে সস্তা)। <strong>মূল শিক্ষা:</strong> <code>P4_oracle</code> (তারা চিহ্ন) তাত্ত্বিক নিচের সীমা। বাস্তব পলিসিগুলোর মধ্যে <strong><code>P1b</code> ও <code>P1c</code> বামদিকে (প্রায় ০ ENS) এবং নিচের দিকে</strong> সবচেয়ে ভারসাম্যপূর্ণ অবস্থানে আছে, আর <code>P2</code> ডানে ও ওপরে (সবচেয়ে খারাপ)।</figcaption>
  </figure>

  <h3>৭.২ Policy Metric Distributions (<code>Fig 07</code>)</h3>
  <figure>
    <img src="{figs["f07"]}" alt="Policy Metric Distributions" />
    <figcaption><strong>কী দেখবেন:</strong> বাম বক্সপ্লট = ১৩৫টি রানে Total Objective-এর বিস্তার; ডান বক্সপ্লট = শুধু Adjusted Operating Cost-এর বিস্তার। বাক্সের মাঝখানের দাগ = Median, ত্রিভুজ = Mean, আর ওপরের বিন্দুগুলো = চরম খারাপ দিন (outliers)। <strong>মূল শিক্ষা:</strong> <code>P2</code>-এর বিস্তার ও ওপরের টেইল সবচেয়ে বেশি; <code>P1b</code> ও <code>P3</code>-এর মধ্যম মান প্রায় কাছাকাছি হলেও <code>P3</code>-এর কয়েকটি খারাপ আউটলায়ার তার গড়কে উপরে ঠেলে দেয়।</figcaption>
  </figure>

  <h3>৭.৩ Regret Distributions vs. Oracle Floor (<code>Fig 08</code>)</h3>
  <figure>
    <img src="{figs["f08"]}" alt="Regret Distributions" />
    <figcaption><strong>কী দেখবেন:</strong> X-অক্ষ = ৬টি বাস্তব পলিসি, Y-অক্ষ = ভবিষ্যৎ-জানা <code>P4</code>-এর তুলনায় অতিরিক্ত খরচ (BDT)। ড্যাশড <code>0</code> রেখা হলো নিখুঁত সীমা। <strong>মূল শিক্ষা:</strong> কোনো পলিসিই ০-এর নিচে যায় না (সিমুলেটর সঠিক থাকার প্রমাণ!)। <code>P1b</code>-এর গড় Regret সবচেয়ে কম (<strong>74.99 BDT</strong>), আর <code>P2</code>-এর গড় Regret প্রায় চার গুণ (<strong>296.93 BDT</strong>)।</figcaption>
  </figure>

  <h3>৭.৪ What-If Sensitivity Tornado Chart (<code>Fig 09</code>)</h3>
  <figure>
    <img src="{figs["f09"]}" alt="Sensitivity Tornado Chart" />
    <figcaption><strong>কী দেখবেন:</strong> প্রতিটি আনুভূমিক বার দেখায় <code>P1b − P3</code> পার্থক্য (ডানে সবুজ = P3 এগিয়ে, বামে লাল = P1b এগিয়ে; N=18 ছোট সোয়াইপ)। <strong>মূল শিক্ষা:</strong> ডিজেল দাম বাড়লে (140 BDT/L) ও আউটেজ বেশি হলে <code>P1b</code> আরও এগিয়ে যায়। তবে <code>24 kWh</code> ব্যাটারিতে যে <code>+17.0 BDT</code> সবুজ বার দেখা যাচ্ছে, তা পরে বড় N=54 টেস্টে উল্টে গিয়ে <code>P1b</code>-এর পক্ষে গেছে (নিচে Fig 11 দেখুন)।</figcaption>
  </figure>

  <h3>৭.৫ Worst P3 Failure Case Timeline (<code>Fig 10</code>)</h3>
  <figure>
    <img src="{figs["f10"]}" alt="Worst Failure Case Timeline" />
    <figcaption><strong>কী দেখবেন:</strong> এটি পুরো ১৩৫টি রানের মধ্যে সেই একটি নির্দিষ্ট সিনারিও যেখানে <code>P3</code>, <code>P1b</code>-এর চেয়ে সবচেয়ে বেশি পিছিয়ে ছিল (<strong>+775.01 BDT</strong>)। লাল ছায়া = আউটেজ, নীল = গ্রিড, কমলা = ডিজেল, সবুজ ড্যাশড = ব্যাটারি SOC %। <strong>মূল শিক্ষা:</strong> হঠাৎ পরপর লোডশেডিং ১২ ঘণ্টার লুকঅ্যাহেডের বাইরে আসায় <code>P3</code>-এর ব্যাটারি আগেই নিচে নেমে যায় এবং তাকে <strong>৬ বার জেনারেটর স্টার্ট</strong> করতে হয় (যেখানে <code>P1b</code> মাত্র ২ বার স্টার্ট নেয়!)।</figcaption>
  </figure>

  <h3>৭.৬ ফলো-আপ টেস্টের ৩-প্যানেল চার্ট (<code>Fig 11</code> — Follow-Up)</h3>
  <figure>
    <img src="{figs["f11"]}" alt="Follow-Up Tests 3-Panel Summary" />
    <figcaption><strong>প্যানেল A:</strong> ভ্যালিডেশন টিউনিং (N=27) — 24h ও CVaR যোগ করেও ক্রিটিক্যাল ENS গার্ডরেইল অতিক্রম না করায় <code>P3_base</code> নির্বাচিত হয়। <strong>প্যানেল B:</strong> আসল ডিসেম্বর ২০২৬ দামে (16.13 BDT/kWh, 135 BDT/L) <code>P1b</code>-এর লিড আরও বেড়ে +45.22 BDT হয়। <strong>প্যানেল C:</strong> ৩× বড় নমুনায় (N=54) <code>24 kWh</code> ব্যাটারিতে আগের +17.02 BDT ধারণা ভুল প্রমাণিত হয়ে <code>P1b</code> এগিয়ে থাকে <strong>+32.91 BDT</strong> ব্যবধানে।</figcaption>
  </figure>
  <table>
    <thead><tr><th>পরীক্ষা (N = 54)</th><th>তুলনা (A − B)</th><th class="num">গড় পার্থক্য (BDT)</th><th class="num">95% CI</th><th class="num">A জয় (%)</th></tr></thead>
    <tbody>{v13_tbl_rows}</tbody>
  </table>

  <h3>৭.৭ এক্সটেন্ডেড রিসার্চের ৪-প্যানেল চার্ট (<code>Fig 12</code> — Hybrid &amp; Payback Formula)</h3>
  <figure>
    <img src="{figs["f12"]}" alt="Extended Research 4-Panel Summary" />
    <figcaption><strong>প্যানেল A (Terminal SOC):</strong> শেষ-সময়ের ব্যাটারি মূল্য 0 → 24 BDT/kWh বাড়ালে <code>P3 − P1b</code> ব্যবধান কমে +59.04 BDT-তে স্থির হয় (16.13 ও 24.00 হুবহু একই!)। <strong>প্যানেল B (5-Seed Stability):</strong> ৫টি আলাদা ভ্যালিডেশন সিডে (135 রান) <code>0.30</code> থ্রেশহোল্ডই একদম সর্বনিম্ন খরচ দেয়। <strong>প্যানেল C (Post-Hoc Hybrid &amp; N=54):</strong> সবুজ বার মানে P3/Hybrid এগিয়ে, কমলা মানে P1b এগিয়ে। <strong>প্যানেল D (10-Yr NPV ফর্মুলা এস্টিমেট):</strong> এটি হাতে ধরা ব্যাটারি শেয়ার দিয়ে তৈরি বিশ্লেষণমূলক <em>ফর্মুলা এস্টিমেট (সিমুলেটর আউটপুট নয়)</em>।</figcaption>
  </figure>

  <div class="grid-2">
    <div>
      <h4>স্টাডি ১ — Terminal SOC (val N=27)</h4>
      <table><thead><tr><th class="num">BDT/kWh</th><th class="num">P3 Obj</th><th class="num">P3−P1b</th><th class="num">95% CI</th><th class="num">স্টার্ট</th></tr></thead><tbody>{s1_rows}</tbody></table>
    </div>
    <div>
      <h4>স্টাডি ৩ — Ensemble Size K ও Seed স্থিতি</h4>
      <table><thead><tr><th class="num">K</th><th class="num">গড় Obj</th><th class="num">Seed Std</th><th class="num">সময়/স্টেপ</th></tr></thead><tbody>{s3_rows}</tbody></table>
      <p class="sub">স্টাডি ২ (Integrality Gap, N=18): রিল্যাক্সড − exact ব্যবধান <strong>{s2_gap:+.2f} BDT</strong> ({s2_ratio:.1f}× দ্রুত, ০ ফেইল)।</p>
    </div>
  </div>

  <div class="grid-2">
    <div>
      <h4>স্টাডি ৪ — ৫-সিডে P1b থ্রেশহোল্ড স্থিতি (135 রান)</h4>
      <table><thead><tr><th class="num">Threshold</th><th class="num">গড় Obj</th><th class="num">Std</th><th class="num">Crit ENS</th></tr></thead><tbody>{s4_rows}</tbody></table>
    </div>
    <div>
      <h4>স্টাডি ৬ — বড় N=54 সোয়াইপ (95% CI সহ)</h4>
      <table><thead><tr><th>কেস</th><th class="num">P3−P1b</th><th class="num">95% CI</th><th class="num">ENS (P1b→P3)</th></tr></thead><tbody>{s6_rows}</tbody></table>
    </div>
  </div>

  <h4>স্টাডি ৫ — পোস্ট-হক টেইল-গার্ডেড Hybrid কন্ট্রোলার (নতুন টেস্ট, N=54, গার্ড SOC ≤ 0.30)</h4>
  <p class="sub"><em>নোট: <code>run_b160db1a</code>-এ P3 হারতে দেখার পর <code>P3_hybrid</code> ডিজাইন করা হয়েছে; নতুন সিডে যাচাই হলেও এটি একটি ফলো-আপ ফলাফল।</em></p>
  <table><thead><tr><th>দামের রেজিম</th><th>তুলনা</th><th class="num">গড় পার্থক্য (BDT)</th><th class="num">95% CI</th><th class="num">A জয় (%)</th></tr></thead><tbody>{s5_rows}</tbody></table>

  <div class="grid-2">
    <div>
      <h4>স্টাডি ৭ — অন্য দোকান ও সময়কাল (N=27)</h4>
      <table><thead><tr><th>কেস</th><th class="num">সময়</th><th class="num">P3−P1b</th><th class="num">95% CI</th></tr></thead><tbody>{s7_rows}</tbody></table>
      <p class="sub"><strong>কেন ৭ দিনে (+162.04 BDT) ব্যবধান বাড়ে?</strong> লোডশেডিংয়ের মাত্রা প্রায় সমান (<code>3.74</code> বনাম <code>3.58 h/day</code>), তবুও প্রতিদিনের ক্ষতি প্রায় দ্বিগুণ (<strong><code>+23.15 BDT/day</code></strong>; P3 জয় মাত্র 29.6%, Median +96.64 BDT)। ৭০% শুরুর ব্যাটারি বাফার শেষ হয়ে গেলে <code>P3</code> গড়ে <code>+0.93</code> বাড়তি স্টার্ট (<code>+46.30 BDT</code>), <code>+2.52 h</code> বেশি ডিজেল রানটাইম এবং <code>+12.54 BDT</code> বাড়তি পেনাল্টি দেয়।</p>
    </div>
    <div>
      <h4>স্টাডি ৮ — ফর্মুলা এস্টিমেট (সিমুলেটর আউটপুট নয়): পেব্যাক ও NPV</h4>
      <table><thead><tr><th>লোডশেডিং</th><th class="num">BESS শেয়ার</th><th class="num">পেব্যাক (Base→−20pp)</th><th class="num">১০-বছরের NPV</th></tr></thead><tbody>{s8_rows}</tbody></table>
      <p class="sub"><em>ফর্মুলা এস্টিমেট (সিমুলেটর আউটপুট নয়): হাতে ধরা ব্যাটারি শেয়ার (৯৫%–৫০%) ও 2.6 kW লোডে ১ চার্জে (8.4 kWh) চলে <strong>3.23 h/day</strong>; তাই High/Severe কেসে মাঝখানে গ্রিড রিচার্জ ধরা হয়েছে। শেয়ার ২০% পয়েন্ট কমালে পেব্যাক ২.৪–৬.০ থেকে বেড়ে ৩.৭–৭.৮ বছর হয়।</em></p>
    </div>
  </div>

  <h3>৭.৮ স্ট্যাটিস্টিক্যাল বুটস্ট্র্যাপ সারসংক্ষেপ (মূল রান <code>run_b160db1a</code>)</h3>
  <table><thead><tr><th>তুলনা</th><th>মেট্রিক</th><th class="num">গড় পার্থক্য</th><th class="num">95% CI</th><th class="num">A জয় %</th><th class="num">0 বাদ?</th></tr></thead><tbody>{"".join(pair_rows)}</tbody></table>
  <table><thead><tr><th>Block-Aware চেক (২০০ ইউনিক দিন)</th><th>মেট্রিক</th><th class="num">গড়</th><th class="num">Scenario CI</th><th class="num">Block-Aware CI</th></tr></thead><tbody>{"".join(blk_rows)}</tbody></table>
  <table><thead><tr><th>Sensitivity কেস (N=18 মূল সুইপ)</th><th class="num">N</th><th class="num">P1b Obj</th><th class="num">P3 Obj</th><th class="num">P1b−P3</th><th class="num">P1b ENS</th><th class="num">P3 ENS</th></tr></thead><tbody>{"".join(sens_rows)}</tbody></table>
</section>

<!-- CHAPTER 8 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৮ · A-to-Z Glossary</span>
  <h2>প্রতিটি টেকনিক্যাল টার্মের সম্পূর্ণ বাংলা গ্লসারি</h2>
  <p>ড্যাশবোর্ড বা রিপোর্ট পড়তে গিয়ে কোনো ইংরেজি শব্দ অপরিচিত মনে হলে নিচের সহজ বাংলা সংজ্ঞাগুলো দেখে নিন:</p>
  <div class="gloss-grid">
    {glossary_html}
  </div>
</section>

<!-- CHAPTER 9 -->
<section class="chapter-start">
  <span class="ch-tag">অধ্যায় ৯ · Run &amp; Judge Q&amp;A</span>
  <h2>কীভাবে নিজে রান করবেন ও হ্যাকাথন জাজ Q&amp;A</h2>

  <h3>৯.১ নিজে প্রোজেক্ট রান ও যাচাই করার কমান্ড</h3>
  <pre># ১. রিপোজিটরি ক্লোন ও ভার্চুয়াল এনভায়রনমেন্ট সেটআপ
git clone https://github.com/Ashikur14r/GridForge.git
cd GridForge
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\\.venv\\Scripts\\Activate.ps1
pip install -r requirements-dev.txt
pip install -e . --no-deps

# ২. টেস্ট ও কোড কোয়ালিটি যাচাই (সম্পূর্ণ Pytest স্যুট, ৫টি CI গেট)
ruff check .
ruff format --check .
pytest -v

# ৩. ড্যাশবোর্ড, স্টাইলগাইড ও এই বাংলা PDF পুনরায় তৈরি
python src/build_dashboard.py
python src/build_styleguide.py
python src/build_bangla_guide.py</pre>

  <h3>৯.২ ডেমো শুরুর সেরা এক লাইন ও জাজদের কঠিন প্রশ্নোত্তর</h3>
  <div class="callout callout-good" style="margin-bottom:10px">
    <strong>৬০-সেকেন্ড ডেমোর ওপেনিং লাইন:</strong> <em>“একটি সাধারণ টিউনড রুল গড়ে আমাদের স্টোকাস্টিক প্ল্যানারকে হারিয়ে দিয়েছে — আর এই হলো সেই কেস যেখানে প্ল্যানার সবচেয়ে খারাপ হেরেছে।”</em> — এরপর সরাসরি এক্সপ্লোরারে <strong>Failure Case (P1b vs P3)</strong> ১ মিনিট দেখিয়ে থামুন।
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ১: “সাধারণ রুল (P1b) যদি গড়ে জিতে যায়, তবে স্মার্ট অপ্টিমাইজেশন (Stochastic MPC) বানানোর মানে কী?”</div>
    <div><strong>উত্তর:</strong> এটাই আমাদের সবচেয়ে বড় বৈজ্ঞানিক শক্তি! আমরা শুধু "AI জিতেছে" দেখানোর জন্য রেজাল্ট বদলাইনি। বরং দেখিয়েছি <strong>কেন</strong> P3 হেরেছে (১২h লুকঅ্যাহেড সীমা + +32.19 BDT রিল্যাক্সেশন গ্যাপ), এবং তারপর P3 হারতে দেখার পর পোস্ট-হক ফলো-আপ হিসেবে একটি সহজ কজাল <strong>P3_hybrid</strong> (স্ট্রেস/লো-SOC গার্ড) বানিয়ে নতুন সিডে সেই ঘাটতি +39.17 থেকে নামিয়ে মাত্র <strong>+4.58 BDT</strong>-তে নিয়ে এসেছি (কাছাকাছি, সেরা নয়)।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ১খ: “৭ দিনের (168h) পরীক্ষায় ব্যবধান +33 থেকে বেড়ে +162 BDT হলো কেন?”</div>
    <div><strong>উত্তর:</strong> লোডশেডিংয়ের হার প্রায় সমান (৩.৭৪ বনাম ৩.৫৮ ঘণ্টা/দিন), তবুও প্রতিদিনের ক্ষতি প্রায় দ্বিগুণ (+23.15 BDT/দিন)। কারণ ৭০% শুরুর ব্যাটারি বাফার ৭ দিনে ফিকে হয়ে গেলে <code>P3</code> গড়ে +0.93 বাড়তি জেনারেটর স্টার্ট (+46.30 BDT), +2.52 ঘণ্টা বেশি ডিজেল এবং +12.54 BDT বেশি পেনাল্টি দেয়।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ২: “আপনাদের আউটেজ ডেটা কি বাস্তব দোকানের?”</div>
    <div><strong>উত্তর:</strong> না, আর আমরা সেটি ওয়েবসাইটের একদম ওপরেই স্পষ্টভাবে লিখে রেখেছি। জাতীয় গ্রিড-স্ট্রেস কনটেক্সট (৯২,৬৫০ ঘণ্টার PGCB ডেটা, UCI ID 1175) সম্পূর্ণ বাস্তব, কিন্তু দোকানের ঘণ্টাভিত্তিক আউটেজ ট্রেসগুলো <strong>সিন্থেটিক সিনারিও</strong>। বাস্তব দোকানে ব্যবহারের আগে ১৫-মিনিটের মিটার ও আউটেজ লগ দিয়ে ভ্যালিডেশন প্রয়োজন।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ৩: “তুলনাটি যে ন্যায্য (fair) এবং কোনো চিটিং নেই তা কীভাবে বুঝব?”</div>
    <div><strong>উত্তর:</strong> সব পলিসি একই <code>simulator.step()</code> ফিজিক্স ইঞ্জিন, একই ১৩৫টি অদেখা সিনারিও এবং একই Willans-line ডিজেল কার্ভে চলেছে। P4 ছাড়া কেউই ভবিষ্যতের ডেটা দেখতে পায় না (Pytest-এ Leakage টেস্ট আছে)। সব ফ্রোজেন আউটপুট <code>SHA256SUMS</code> দিয়ে লক করা এবং প্রি-রেজিস্ট্রেশন ডকুমেন্ট আগে থেকে কমিট করা।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ৪: “P3 কি ৫৫.৬% রানে জিতেও গড়ে হারল কীভাবে?”</div>
    <div><strong>উত্তর:</strong> ঠিক এটাই টেইল-রিস্ক (tail risk)! ছোট বা মাঝারি লোডশেডিংয়ে P3 সামান্য সাশ্রয় করে বেশি বার জেতে (Median পার্থক্য নেগেটিভ/P3-এর পক্ষে)। কিন্তু কিছু কঠিন ব্যাক-টু-ব্যাক লোডশেডিংয়ে (যেমন Fig 10-এর +775.01 BDT ফেলিওর কেস) ৬ বার জেনারেটর স্টার্ট করায় বড় ক্ষতি হয়ে গড় খরচ বেড়ে যায়। তাই আমরা শুধু Mean না দেখিয়ে Median, P90, P95 ও CVaR 95% সবই দেখাই।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ৫: “বাংলাদেশের বর্তমান দাম ও পেব্যাক কি সিমুলেটর থেকে এসেছে?”</div>
    <div><strong>উত্তর:</strong> দামের ফলো-আপ টেস্ট (BERC/BPC ডিসেম্বর ২০২৬: <strong>১৬.১৩ টাকা/kWh</strong> ও <strong>১৩৫ টাকা/লিটার ডিজেল</strong>) সিমুলেটরে চালানো হয়েছে, যেখানে P1b-এর সুবিধা আরও বেড়েছে। তবে ১০-বছরের পেব্যাক ও NPV টেবিলটি একটি <strong>ফর্মুলা এস্টিমেট (সিমুলেটর আউটপুট নয়)</strong> — এতে হাতে ধরা ব্যাটারি শেয়ার ব্যবহার করা হয়েছে এবং −২০% পয়েন্ট কম শেয়ারের সেন্সিটিভিটিও দেখানো আছে।</div>
  </div>
  <div class="qa-card">
    <div class="q">প্রশ্ন ৬: “প্রোজেক্টটি কতটা প্রোডাকশন-রেডি এবং রিপ্রোডিউসিবল?”</div>
    <div><strong>উত্তর:</strong> লাইভ ড্যাশবোর্ডে কঠোর CSP (<code>style-src 'self'</code>, কোনো <code>unsafe-inline</code> নেই), HSTS, <code>axe=0</code> অ্যাক্সেসিবিলিটি (Light/Dark/Mobile), 320px পর্যন্ত ওভারফ্লো-মুক্ত ডিজাইন, এবং GitHub Actions-এ ৫টি অটোমেটেড CI গেট (<code>lint-and-test 3.12/3.14</code> + coverage, <code>build-freshness</code>, Playwright <code>browser-audit</code>, <code>dependency-audit</code>) চালু আছে।</div>
  </div>

  <div class="callout callout-good" style="margin-top:16px">
    <strong>গুরুত্বপূর্ণ লিংকসমূহ:</strong><br/>
    লাইভ ওয়েবসাইট: <strong>https://gridforge-flax.vercel.app/</strong><br/>
    GitHub রিপোজিটরি: <strong>https://github.com/Ashikur14r/GridForge</strong><br/>
    রিলিজ পেজ (v1.5.0): <strong>https://github.com/Ashikur14r/GridForge/releases/tag/v1.5.0</strong><br/>
    মূল ডেটাসেট (PGCB UCI ID 1175): <strong>https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)</strong>
  </div>
</section>

</body>
</html>
"""


def build_bangla_guide(out_pdf: Path = OUT_PDF, shot_dir: Path = DEFAULT_SHOT_DIR) -> Path:
    shots = _capture_ui_screenshots(shot_dir)
    html_text = _build_html(shots)
    tmp_html = shot_dir / "_gridforge_bangla_guide.html"
    tmp_html.write_text(html_text, encoding="utf-8")

    browser = _find_browser()
    out_pdf = out_pdf.resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    tmp_pdf = out_pdf.with_name(f".{out_pdf.name}.tmp")
    tmp_pdf.unlink(missing_ok=True)
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--print-to-pdf-no-header",
        f"--print-to-pdf={tmp_pdf}",
        tmp_html.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if res.returncode != 0 or not tmp_pdf.exists():
        raise RuntimeError(f"PDF export failed (rc={res.returncode}): {res.stderr}")
    tmp_pdf.replace(out_pdf)
    tmp_html.unlink(missing_ok=True)
    return out_pdf


def main() -> None:
    pdf_path = build_bangla_guide()
    print(f"Built Bangla Master Guide PDF -> {pdf_path} ({pdf_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
