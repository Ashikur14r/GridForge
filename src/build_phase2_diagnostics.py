"""Generate Phase 2 diagnostic plots (Plots 2, 3, 4 from Appendix H) and verify real-PGCB blocks.

Run offline from repository root:
    python src/build_phase2_diagnostics.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from gridforge.config import load_yaml_config
from gridforge.features.stress import build_stress_dataset
from gridforge.scenarios.generator import (
    extract_contiguous_blocks,
    generate_scenario,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDITED_CSV = REPO_ROOT / "data" / "processed" / "pgcb_audited.csv"
FIGURES_DIR = REPO_ROOT / "reports" / "figures"


def main() -> None:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")

    train_start = str(exp_cfg["splits"]["train_start"]["value"])
    val_start = str(exp_cfg["splits"]["val_start"]["value"])
    test_start = str(exp_cfg["splits"]["test_start"]["value"])
    win_h = int(stress_cfg["stress_feature"]["rolling_window_hours"]["value"])
    hi_q = float(stress_cfg["stress_feature"]["high_regime_quantile"]["value"])
    block_len = int(stress_cfg["scenario_generation"]["block_length_hours"]["value"])

    stress_df, params = build_stress_dataset(
        audited_csv_path=AUDITED_CSV,
        train_start=train_start,
        val_start=val_start,
        test_start=test_start,
        rolling_window_hours=win_h,
        high_regime_quantile=hi_q,
    )

    print("Fitted StressModelParams (TRAIN ONLY):")
    print(f"  shedding_ratio_scale = {params.shedding_ratio_scale:.5f}")
    print(f"  ls_24h_mean_scale_mw = {params.ls_24h_mean_scale_mw:.2f} MW")
    print(f"  moderate_threshold   = {params.moderate_threshold:.4f}")
    print(f"  high_threshold       = {params.high_threshold:.4f}")

    blocks_by_split = {}
    for sp in ("train", "val", "test"):
        blks = extract_contiguous_blocks(stress_df, split=sp, block_length_hours=block_len)
        blocks_by_split[sp] = blks
        reg_counts = {r: sum(1 for b in blks if b.dominant_regime == r) for r in (0, 1, 2)}
        print(
            f"  Split {sp:5s}: {len(blks):3d} contiguous {block_len}h blocks; dominant regimes={reg_counts}"
        )

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # Plot 2: Stress feature & chronological splits over 2022-2025
    study = stress_df[stress_df["split"] != "pre_study"].copy()
    daily_stress = (
        study.set_index("datetime")[["stress_score", "shedding_ratio"]].resample("D").mean()
    )

    fig, ax = plt.subplots(figsize=(13, 4.5))
    ax.plot(
        daily_stress.index,
        daily_stress["stress_score"],
        color="navy",
        lw=0.9,
        label="Daily mean stress score",
    )
    ax.axhline(
        params.moderate_threshold,
        color="orange",
        ls="--",
        lw=1.0,
        label=f"Moderate cutoff ({params.moderate_threshold:.2f}, train-fitted)",
    )
    ax.axhline(
        params.high_threshold,
        color="crimson",
        ls="--",
        lw=1.0,
        label=f"High cutoff ({params.high_threshold:.2f}, train-fitted)",
    )
    ax.axvline(
        np.datetime64(val_start), color="black", ls=":", lw=1.2, label=f"Val start ({val_start})"
    )
    ax.axvline(
        np.datetime64(test_start),
        color="darkgreen",
        ls=":",
        lw=1.2,
        label=f"Test start ({test_start})",
    )
    ax.set_ylabel("Derived Stress Score")
    ax.set_title(
        "PGCB National Grid-Stress Feature & Chronological Splits [Evidence: Derived Feature]"
    )
    ax.legend(loc="upper right", fontsize=8, ncol=2)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "02_stress_feature_over_time.png", dpi=150)
    plt.close(fig)

    # Plot 3: Synthetic grid availability traces (validation split, medium mapping)
    val_blocks = blocks_by_split["val"]
    sample_families = ["normal_grid", "moderate_stress", "high_stress", "long_persistent_outages"]
    fig, axes = plt.subplots(len(sample_families), 1, figsize=(12, 7.5), sharex=True)
    for ax, fam in zip(axes, sample_families, strict=True):
        sc = generate_scenario(
            blocks=val_blocks,
            family=fam,
            split="val",
            mapping_level="medium",
            seed=202601,
            episode_length_hours=72,
            base_cfg=base_cfg,
            stress_cfg=stress_cfg,
        )
        t_arr = np.arange(sc.hours)
        ax.step(
            t_arr,
            sc.grid_available.astype(int),
            where="post",
            color="teal",
            lw=1.5,
            label="Grid UP (1) / DOWN (0)",
        )
        ax.fill_between(
            t_arr,
            0,
            1,
            where=~sc.grid_available,
            step="post",
            color="crimson",
            alpha=0.25,
            label="Synthetic outage",
        )
        ax.set_ylim(-0.1, 1.2)
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["DOWN", "UP"])
        ax.set_title(
            f"Family: {fam} | Outage hours: {int((~sc.grid_available).sum())}/72h | Seed: {sc.seed}"
        )
        ax.grid(True, axis="x", alpha=0.3)
    axes[-1].set_xlabel("Episode Hour (t)")
    fig.suptitle(
        "Synthetic Site Grid-Availability Traces (Val Split, Medium Mapping) [Evidence: Scenario Parameter — Synthetic]",
        fontsize=11,
    )
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "03_synthetic_availability_traces.png", dpi=150)
    plt.close(fig)

    # Plot 4: Synthetic small-business demand profile (critical vs non-critical)
    sc_dem = generate_scenario(
        blocks=val_blocks,
        family="moderate_stress",
        split="val",
        mapping_level="medium",
        seed=202601,
        episode_length_hours=72,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )
    t_arr = np.arange(sc_dem.hours)
    fig, ax = plt.subplots(figsize=(12, 4.2))
    ax.fill_between(
        t_arr,
        0,
        sc_dem.critical_load_kw,
        step="post",
        color="darkorange",
        alpha=0.75,
        label="Critical load (kW)",
    )
    ax.fill_between(
        t_arr,
        sc_dem.critical_load_kw,
        sc_dem.total_load_kw,
        step="post",
        color="steelblue",
        alpha=0.65,
        label="Non-critical load (kW)",
    )
    ax.step(
        t_arr, sc_dem.total_load_kw, where="post", color="black", lw=1.0, label="Total load (kW)"
    )
    ax.set_xlabel("Episode Hour (t)")
    ax.set_ylabel("Power (kW)")
    ax.set_title(
        "Synthetic Small-Business Demand Profile (72h) [Evidence: Engineering Assumption / Scenario Parameter]"
    )
    ax.legend(loc="upper right", fontsize=9)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "04_synthetic_demand_profile.png", dpi=150)
    plt.close(fig)

    print("Saved Phase 2 diagnostic figures to reports/figures/ (02, 03, 04).")


if __name__ == "__main__":
    main()
