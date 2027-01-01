"""End-to-end synthetic pipeline smoke test and frozen-run prose claims verification."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from gridforge.config import load_yaml_config
from gridforge.policies.baselines import ThresholdPolicyConfig, make_threshold_policy
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import MPCConfig, run_p2_deterministic_mpc, run_p3_stochastic_mpc
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import Scenario
from gridforge.simulation.simulator import SimParams, run_episode

REPO_ROOT = Path(__file__).resolve().parents[1]
FROZEN_DIR = REPO_ROOT / "reports" / "experiment_results" / "run_b160db1a"


def _tiny_scenario(scenario_id: str, grid: list[bool]) -> Scenario:
    n = len(grid)
    crit = np.full(n, 1.0, dtype=np.float64)
    nc = np.full(n, 1.4, dtype=np.float64)
    return Scenario(
        scenario_id=scenario_id,
        family="smoke_test",
        split="val",
        mapping_level="medium",
        seed=101,
        source_block_ids=("smoke_blk_0",),
        hours=n,
        hour_of_day=np.array([(8 + t) % 24 for t in range(n)], dtype=np.int8),
        total_load_kw=crit + nc,
        critical_load_kw=crit,
        noncritical_load_kw=nc,
        grid_available=np.array(grid, dtype=bool),
        stress_regime=np.array([0 if g else 2 for g in grid], dtype=np.int8),
        stress_score=np.array([0.1 if g else 0.9 for g in grid], dtype=np.float64),
    )


def test_end_to_end_synthetic_pipeline_smoke() -> None:
    """2 synthetic 24h scenarios -> P1b/P2/P3/P4 -> verify invariants & non-negative regret."""
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    params = SimParams.from_configs(base_cfg, exp_cfg)
    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")
    p1b_name = "P1b_tuned_30"
    p1b_fn = make_threshold_policy(
        ThresholdPolicyConfig(
            name=p1b_name,
            gen_start_soc_fraction=0.30,
            charge_target_soc_fraction=0.90,
        )
    )

    scenarios = [
        _tiny_scenario(
            "smoke_short_cut",
            [True] * 6 + [False, False, False] + [True] * 15,
        ),
        _tiny_scenario(
            "smoke_double_cut",
            [True] * 4 + [False] * 4 + [True] * 4 + [False] * 3 + [True] * 9,
        ),
    ]

    rows: list[dict[str, float | int | str]] = []
    for sc in scenarios:
        ep_oracle, _ = run_p4_oracle(sc, params)
        ep_p1b = run_episode(sc, p1b_name, p1b_fn, params)
        ep_p2, d2 = run_p2_deterministic_mpc(
            sc, fmodel, params, MPCConfig(name="P2_det_mpc", horizon_hours=6)
        )
        ep_p3, d3 = run_p3_stochastic_mpc(
            sc,
            fmodel,
            params,
            MPCConfig(name="P3_stoch_mpc", horizon_hours=6, n_scenarios=4, policy_seed=11),
        )
        assert d2.solver_failures == 0 and d3.solver_failures == 0
        for pname, ep in (
            (p1b_name, ep_p1b),
            ("P2_det_mpc", ep_p2),
            ("P3_stoch_mpc", ep_p3),
            ("P4_oracle", ep_oracle),
        ):
            regret = ep.total_objective_bdt - ep_oracle.total_objective_bdt
            assert regret >= -1e-4, f"Negative regret {regret} for {pname} on {sc.scenario_id}"
            rows.append(
                {
                    "scenario_id": sc.scenario_id,
                    "policy_name": pname,
                    "total_objective_bdt": ep.total_objective_bdt,
                    "critical_ens_kwh": ep.critical_ens_kwh,
                }
            )

    df = pd.DataFrame(rows)
    assert len(df) == 8
    assert set(df["policy_name"]) == {p1b_name, "P2_det_mpc", "P3_stoch_mpc", "P4_oracle"}


def test_frozen_headline_claims_match_site_and_report() -> None:
    """Recompute key headline figures from frozen CSVs and confirm site HTML + FINAL_REPORT match."""
    summary_df = pd.read_csv(FROZEN_DIR / "summary_metrics.csv")
    paired_df = pd.read_csv(FROZEN_DIR / "paired_comparisons.csv")
    block_df = pd.read_csv(FROZEN_DIR / "block_bootstrap_check.csv")
    scen_df = pd.read_csv(FROZEN_DIR / "scenario_results.csv")

    assert len(scen_df) == 135 * 7
    assert int(scen_df["solver_failures"].sum()) == 0
    assert int(scen_df["fallback_steps"].sum()) == 0

    site_html = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    research_html = (REPO_ROOT / "site" / "research.html").read_text(encoding="utf-8")
    combined_site = site_html + "\n" + research_html
    final_md = (REPO_ROOT / "reports" / "FINAL_REPORT.md").read_text(encoding="utf-8")

    # P3 vs P2 & P3 vs P1b deltas
    p3_p2 = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P2_det_mpc")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    p3_p1b = paired_df[
        (paired_df["policy_a"] == "P3_stoch_mpc")
        & (paired_df["policy_b"] == "P1b_tuned_30")
        & (paired_df["metric"] == "total_objective_bdt")
    ].iloc[0]
    blk_p3_p1b_op = block_df[
        (block_df["policy_a"] == "P3_stoch_mpc")
        & (block_df["policy_b"] == "P1b_tuned_30")
        & (block_df["metric"] == "adjusted_operating_cost_bdt")
    ].iloc[0]
    p3_sum = summary_df[summary_df["policy_name"] == "P3_stoch_mpc"].iloc[0]

    for doc_name, txt in (("site (index+research)", combined_site), ("FINAL_REPORT.md", final_md)):
        assert f"{float(p3_p2['mean_diff']):.2f}" in txt, f"P3-P2 missing in {doc_name}"
        assert f"{float(p3_p1b['mean_diff']):.2f}" in txt, f"P3-P1b missing in {doc_name}"
        assert f"{float(p3_sum['mean_crit_ens_kwh']):.4f}" in txt, f"P3 ENS missing in {doc_name}"
        assert f"{float(blk_p3_p1b_op['block_ci_low_95']):.2f}" in txt, (
            f"Block CI low missing in {doc_name}"
        )
        assert f"{float(blk_p3_p1b_op['block_ci_high_95']):.2f}" in txt, (
            f"Block CI high missing in {doc_name}"
        )

    # Confirm failure-case +775.01 BDT matches scenario_results.csv exactly
    piv = scen_df.pivot(index="scenario_id", columns="policy_name", values="total_objective_bdt")
    worst_gap = float((piv["P3_stoch_mpc"] - piv["P1b_tuned_30"]).max())
    assert f"{worst_gap:+.2f}" in site_html

    # Confirm claims.json exists and matches frozen CSV values + templates have no hardcoded *.XX BDT
    import json
    import re

    claims = json.loads((REPO_ROOT / "site" / "assets" / "claims.json").read_text(encoding="utf-8"))
    assert claims["run_id"] == "run_b160db1a"
    assert claims["p3_vs_p2_diff"] == round(float(p3_p2["mean_diff"]), 2)
    assert claims["p3_vs_p1b_diff"] == round(float(p3_p1b["mean_diff"]), 2)
    assert claims["fail_diff"] == f"{worst_gap:+.2f}"
    for tpl_name in ("template.html", "research_template.html", "offline_template.html"):
        tpl = (REPO_ROOT / "src" / "dashboard" / "assets" / tpl_name).read_text(encoding="utf-8")
        assert re.findall(r"\d+\.\d{2}\s*BDT", tpl) == [], f"Hardcoded *.XX BDT claim in {tpl_name}"
