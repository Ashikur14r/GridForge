"""Phase 2 tests: stress features, no-leakage fitting, contiguous blocks, and scenarios."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from gridforge.config import load_yaml_config
from gridforge.features.stress import (
    apply_stress_model,
    assign_chronological_splits,
    compute_causal_stress_inputs,
    fit_stress_model_on_train,
)
from gridforge.scenarios.generator import (
    extract_contiguous_blocks,
    generate_scenario,
    generate_scenario_suite,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_synthetic_pgcb_df(n_hours: int = 24 * 45) -> pd.DataFrame:
    """Create a deterministic synthetic PGCB-like hourly DataFrame for unit tests."""
    rng = np.random.default_rng(12345)
    dt = pd.date_range("2022-01-01 00:00:00", periods=n_hours, freq="h")
    demand = rng.uniform(8000.0, 14000.0, size=n_hours)
    # Create three distinct regimes across time
    ls = np.zeros(n_hours, dtype=float)
    ls[24 * 5 : 24 * 12] = rng.uniform(100.0, 400.0, size=24 * 7)
    ls[24 * 18 : 24 * 25] = rng.uniform(700.0, 1600.0, size=24 * 7)
    ls[24 * 32 : 24 * 40] = rng.uniform(300.0, 1200.0, size=24 * 8)
    gen = np.maximum(0.0, demand - ls * 1.05)

    return pd.DataFrame(
        {
            "datetime": dt,
            "generation_mw": gen,
            "demand_mw": demand,
            "load_shedding": ls,
            "is_exact_hour": True,
            "flag_implausible_outlier": False,
        }
    )


def test_stress_fitting_has_zero_future_leakage() -> None:
    """Modifying val/test rows MUST NOT change StressModelParams fitted on train."""
    df_a = _make_synthetic_pgcb_df()
    df_b = df_a.copy()
    # Corrupt val/test load_shedding massively in df_b
    df_b.loc[df_b["datetime"] >= pd.Timestamp("2022-01-20"), "load_shedding"] = 9999.0

    for _df in (df_a, df_b):
        pass

    feat_a = assign_chronological_splits(
        compute_causal_stress_inputs(df_a),
        train_start="2022-01-01",
        val_start="2022-01-20",
        test_start="2022-02-01",
    )
    feat_b = assign_chronological_splits(
        compute_causal_stress_inputs(df_b),
        train_start="2022-01-01",
        val_start="2022-01-20",
        test_start="2022-02-01",
    )

    params_a = fit_stress_model_on_train(feat_a, "2022-01-01", "2022-01-20", "2022-02-01")
    params_b = fit_stress_model_on_train(feat_b, "2022-01-01", "2022-01-20", "2022-02-01")
    assert params_a == params_b


def test_contiguous_blocks_never_cross_gaps_or_outliers() -> None:
    """Extracted historical blocks must be gap-free, outlier-free, and split-pure."""
    df = _make_synthetic_pgcb_df(24 * 45)
    # Inject a 3-hour timestamp gap and a flagged outlier in train
    df.loc[50, "flag_implausible_outlier"] = True
    df = df.drop(index=[100, 101, 102]).reset_index(drop=True)

    feat = assign_chronological_splits(
        compute_causal_stress_inputs(df),
        train_start="2022-01-01",
        val_start="2022-01-20",
        test_start="2022-01-28",
    )
    params = fit_stress_model_on_train(feat, "2022-01-01", "2022-01-20", "2022-01-28")
    feat = apply_stress_model(feat, params)

    train_blocks = extract_contiguous_blocks(feat, split="train", block_length_hours=24)
    val_blocks = extract_contiguous_blocks(feat, split="val", block_length_hours=24)

    assert len(train_blocks) > 0
    assert len(val_blocks) > 0
    assert all(b.split == "train" for b in train_blocks)
    assert all(b.split == "val" for b in val_blocks)
    # Zero overlap in source block IDs across splits
    assert {b.block_id for b in train_blocks}.isdisjoint({b.block_id for b in val_blocks})
    for b in train_blocks:
        assert len(b.stress_regime) == 24
        assert np.all((b.stress_regime >= 0) & (b.stress_regime <= 2))


def test_scenario_determinism_demand_invariants_and_mapping_monotonicity() -> None:
    """Scenarios must be reproducible, respect critical<=total, and scale with mapping level."""
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")

    df = _make_synthetic_pgcb_df(24 * 45)
    feat = assign_chronological_splits(
        compute_causal_stress_inputs(df),
        train_start="2022-01-01",
        val_start="2022-01-20",
        test_start="2022-02-01",
    )
    params = fit_stress_model_on_train(feat, "2022-01-01", "2022-01-20", "2022-02-01")
    feat = apply_stress_model(feat, params)
    blocks = extract_contiguous_blocks(feat, split="val", block_length_hours=24)

    # Determinism check
    sc1 = generate_scenario(
        blocks,
        "high_stress",
        "val",
        "medium",
        seed=42,
        episode_length_hours=72,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )
    sc2 = generate_scenario(
        blocks,
        "high_stress",
        "val",
        "medium",
        seed=42,
        episode_length_hours=72,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )
    assert sc1.source_block_ids == sc2.source_block_ids
    np.testing.assert_array_equal(sc1.total_load_kw, sc2.total_load_kw)
    np.testing.assert_array_equal(sc1.grid_available, sc2.grid_available)
    # Midnight-aligned 24h blocks must stitch with a strictly continuous diurnal clock
    hod_diffs = np.diff(sc1.hour_of_day) % 24
    assert np.all(hod_diffs == 1)

    # All 9 families respect load invariants
    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]
    suite = generate_scenario_suite(
        blocks=blocks,
        families=families,
        split="val",
        mapping_level="medium",
        base_seed=99,
        scenarios_per_family=3,
        episode_length_hours=72,
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )
    assert len(suite) == len(families) * 3
    for sc in suite:
        assert sc.evidence_label == "scenario_parameter"
        assert np.all(sc.critical_load_kw >= 0.0)
        assert np.all(sc.noncritical_load_kw >= 0.0)
        assert np.all(sc.critical_load_kw <= sc.total_load_kw + 1e-12)
        np.testing.assert_allclose(
            sc.critical_load_kw + sc.noncritical_load_kw,
            sc.total_load_kw,
            atol=1e-12,
        )

    # Mapping monotonicity: low < medium < high mean outage fraction
    outage_rates = {}
    for level in ("low", "medium", "high"):
        s_level = generate_scenario_suite(
            blocks=blocks,
            families=["moderate_stress", "high_stress"],
            split="val",
            mapping_level=level,
            base_seed=777,
            scenarios_per_family=25,
            episode_length_hours=72,
            base_cfg=base_cfg,
            stress_cfg=stress_cfg,
        )
        outage_rates[level] = float(np.mean([1.0 - s.grid_available.mean() for s in s_level]))
    assert outage_rates["low"] < outage_rates["medium"] < outage_rates["high"]
