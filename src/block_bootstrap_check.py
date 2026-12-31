"""Block-aware paired bootstrap sensitivity check for frozen run_b160db1a.

Reconstructs the exact `source_block_ids` used in `run_b160db1a` deterministically
from `configs/*.yaml` and `data/processed/pgcb_audited.csv`, verifies 100% match
with the 135 scenario IDs saved in `scenario_results.csv`, and writes an additive
summary file `reports/experiment_results/run_b160db1a/block_bootstrap_check.csv`.

Does NOT modify any existing frozen CSV or JSON artifact.

Run offline from repository root:
    python src/block_bootstrap_check.py
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import pandas as pd

from gridforge.config import load_yaml_config
from gridforge.evaluation.metrics import block_aware_paired_bootstrap_diff
from gridforge.features.stress import build_stress_dataset
from gridforge.scenarios.generator import extract_contiguous_blocks, generate_scenario_suite

REPO_ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = REPO_ROOT / "reports" / "experiment_results" / "run_b160db1a"

KEY_PAIRS: list[tuple[str, str, str, float]] = [
    ("P3_stoch_mpc", "P2_det_mpc", "total_objective_bdt", 25.0),
    ("P3_stoch_mpc", "P1b_tuned_30", "total_objective_bdt", 25.0),
    ("P3_stoch_mpc", "P1b_tuned_30", "adjusted_operating_cost_bdt", 25.0),
    ("P3_stoch_mpc", "P1c_time_aware", "total_objective_bdt", 25.0),
    ("P3_stoch_mpc", "P1_fixed_25", "total_objective_bdt", 25.0),
    ("P3_misspec_low", "P3_stoch_mpc", "total_objective_bdt", 25.0),
]


def main() -> None:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")

    stress_df, _ = build_stress_dataset(
        audited_csv_path=REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
        rolling_window_hours=int(stress_cfg["stress_feature"]["rolling_window_hours"]["value"]),
        high_regime_quantile=float(stress_cfg["stress_feature"]["high_regime_quantile"]["value"]),
    )
    block_len = int(stress_cfg["scenario_generation"]["block_length_hours"]["value"])
    test_blocks = extract_contiguous_blocks(stress_df, split="test", block_length_hours=block_len)

    regime_counts = {
        int(k): int(v)
        for k, v in pd.Series([b.dominant_regime for b in test_blocks])
        .value_counts()
        .sort_index()
        .items()
    }

    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]
    test_seed = int(exp_cfg["seeds"]["test_seed"]["value"])
    n_per_fam = int(exp_cfg["evaluation"]["scenarios_per_family"]["value"])
    ep_hours = int(exp_cfg["evaluation"]["episode_length_hours"]["value"])
    n_boot = int(exp_cfg["evaluation"]["bootstrap_resamples"]["value"])

    test_scenarios = generate_scenario_suite(
        blocks=test_blocks,
        families=families,
        split="test",
        mapping_level="medium",
        base_seed=test_seed,
        scenarios_per_family=n_per_fam,
        episode_length_hours=ep_hours,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )

    results_df = pd.read_csv(RUN_DIR / "scenario_results.csv")
    saved_ids = set(results_df["scenario_id"].astype(str).unique())
    recon_ids = {sc.scenario_id for sc in test_scenarios}
    if saved_ids != recon_ids:
        only_saved = sorted(saved_ids - recon_ids)[:5]
        only_recon = sorted(recon_ids - saved_ids)[:5]
        raise RuntimeError(
            f"Scenario ID mismatch! saved={len(saved_ids)} recon={len(recon_ids)} "
            f"only_saved={only_saved} only_recon={only_recon}"
        )

    scenario_blocks = {sc.scenario_id: list(sc.source_block_ids) for sc in test_scenarios}
    distinct_used = len({bid for bids in scenario_blocks.values() for bid in bids})
    total_draws = sum(len(bids) for bids in scenario_blocks.values())
    print(
        f"Matched {len(saved_ids)}/{len(recon_ids)} scenario IDs exactly. "
        f"Eligible held-out 24h blocks: {len(test_blocks)} (regimes {regime_counts}). "
        f"Total block draws: {total_draws} ({len(saved_ids)} x 3), distinct sampled blocks: {distinct_used}."
    )

    rows = []
    for pa, pb, metric, thresh in KEY_PAIRS:
        res = block_aware_paired_bootstrap_diff(
            df=results_df,
            scenario_blocks=scenario_blocks,
            policy_a=pa,
            policy_b=pb,
            metric=metric,
            n_resamples=n_boot,
            seed=test_seed,
            practical_threshold=thresh,
        )
        rows.append(asdict(res))

    out_df = pd.DataFrame(rows)
    out_path = RUN_DIR / "block_bootstrap_check.csv"
    out_df.to_csv(out_path, index=False)
    print(f"Saved block-aware bootstrap check -> {out_path}")
    print(out_df.to_string(index=False))


if __name__ == "__main__":
    main()
