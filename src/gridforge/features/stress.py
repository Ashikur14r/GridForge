"""Causal national grid-stress feature engineering and chronological splitting.

Evidence labels:
  - Input columns (`demand_mw`, `generation_mw`, `load_shedding`): `observed_source_data`
  - Output columns (`shedding_ratio`, `ls_24h_mean_mw`, `stress_score`, `stress_regime`): `derived_feature`

All regime thresholds and normalization scales are fitted EXCLUSIVELY on the
chronological training split to prevent any validation or test leakage.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class StressModelParams:
    """Parameters fitted strictly on the training split for stress regime classification."""

    rolling_window_hours: int
    high_regime_quantile: float
    shedding_ratio_scale: float
    ls_24h_mean_scale_mw: float
    moderate_threshold: float
    high_threshold: float
    train_start: str
    val_start: str
    test_start: str


def load_audited_hourly_pgcb(path: str | Path) -> pd.DataFrame:
    """Load audited PGCB CSV, keep exact-hour unique rows, and mark invalid outlier rows.

    Gaps are NEVER silently filled. Flagged outlier rows (`flag_implausible_outlier`)
    are preserved with NaN in derived stress columns so contiguous-block sampling
    never crosses corrupted rows.
    """
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Audited PGCB dataset not found: {csv_path}")

    df = pd.read_csv(csv_path, parse_dates=["datetime"])
    if "is_exact_hour" not in df.columns:
        raise ValueError("Audited CSV is missing required `is_exact_hour` column.")

    hourly = (
        df[df["is_exact_hour"].astype(bool)]
        .sort_values("datetime", kind="mergesort")
        .drop_duplicates(subset=["datetime"], keep="first")
        .reset_index(drop=True)
    )
    return hourly


def compute_causal_stress_inputs(
    hourly_df: pd.DataFrame,
    rolling_window_hours: int = 24,
) -> pd.DataFrame:
    """Compute strictly causal (backward-looking) national stress inputs.

    Rows flagged as `flag_implausible_outlier` have NaN stress inputs so entry typos
    do not distort regime thresholds or rolling averages.
    """
    out = hourly_df.copy()
    valid_mask = (~out["flag_implausible_outlier"].astype(bool)) & (out["demand_mw"] > 0)

    clean_ls = out["load_shedding"].where(valid_mask, np.nan).astype(float)
    clean_dem = out["demand_mw"].where(valid_mask, np.nan).astype(float)

    out["shedding_ratio"] = (clean_ls / clean_dem).clip(lower=0.0, upper=1.0)
    out["ls_24h_mean_mw"] = clean_ls.rolling(
        window=rolling_window_hours, min_periods=1
    ).mean()

    # Causal consecutive load-shedding streak (hours)
    ls_pos = (clean_ls.fillna(0.0) > 0.0).to_numpy()
    streak = np.zeros(len(out), dtype=np.int32)
    run = 0
    for i, flag in enumerate(ls_pos):
        run = run + 1 if flag else 0
        streak[i] = run
    out["ls_streak_hours"] = streak
    out["valid_for_stress"] = valid_mask
    return out


def assign_chronological_splits(
    df: pd.DataFrame,
    train_start: str,
    val_start: str,
    test_start: str,
) -> pd.DataFrame:
    """Label rows strictly chronologically as `pre_study`, `train`, `val`, or `test`."""
    t_train = pd.Timestamp(train_start)
    t_val = pd.Timestamp(val_start)
    t_test = pd.Timestamp(test_start)
    if not (t_train < t_val < t_test):
        raise ValueError(
            f"Splits must be strictly chronological: train={train_start}, val={val_start}, test={test_start}"
        )

    out = df.copy()
    dt = out["datetime"]
    split = np.full(len(out), "pre_study", dtype=object)
    split[(dt >= t_train) & (dt < t_val)] = "train"
    split[(dt >= t_val) & (dt < t_test)] = "val"
    split[dt >= t_test] = "test"
    out["split"] = split
    return out


def fit_stress_model_on_train(
    df: pd.DataFrame,
    train_start: str,
    val_start: str,
    test_start: str,
    rolling_window_hours: int = 24,
    high_regime_quantile: float = 0.75,
) -> StressModelParams:
    """Fit normalization scales and regime cutoffs EXCLUSIVELY on the training split."""
    if "split" not in df.columns:
        raise ValueError("DataFrame must have `split` column before fitting.")

    train = df[(df["split"] == "train") & (df["valid_for_stress"].astype(bool))]
    if train.empty:
        raise ValueError("Training split has no valid rows for stress fitting.")

    pos = train[train["load_shedding"] > 0]
    if pos.empty:
        raise ValueError("Training split has no positive load-shedding hours.")

    ratio_scale = float(pos["shedding_ratio"].quantile(0.95))
    ls24_scale = float(pos["ls_24h_mean_mw"].quantile(0.95))
    ratio_scale = max(ratio_scale, 1e-6)
    ls24_scale = max(ls24_scale, 1e-6)

    train_score = 0.5 * (train["shedding_ratio"] / ratio_scale).clip(0.0, 2.0) + 0.5 * (
        train["ls_24h_mean_mw"] / ls24_scale
    ).clip(0.0, 2.0)

    # Normal (0): zero current shedding AND very low trailing 24h mean
    moderate_threshold = 0.05
    pos_scores = train_score[train_score >= moderate_threshold]
    high_threshold = float(pos_scores.quantile(high_regime_quantile))

    return StressModelParams(
        rolling_window_hours=rolling_window_hours,
        high_regime_quantile=high_regime_quantile,
        shedding_ratio_scale=ratio_scale,
        ls_24h_mean_scale_mw=ls24_scale,
        moderate_threshold=moderate_threshold,
        high_threshold=high_threshold,
        train_start=train_start,
        val_start=val_start,
        test_start=test_start,
    )


def apply_stress_model(df: pd.DataFrame, params: StressModelParams) -> pd.DataFrame:
    """Apply training-fitted stress score and 3-level regime labels (0=normal, 1=moderate, 2=high)."""
    out = df.copy()
    score = 0.5 * (out["shedding_ratio"] / params.shedding_ratio_scale).clip(0.0, 2.0) + 0.5 * (
        out["ls_24h_mean_mw"] / params.ls_24h_mean_scale_mw
    ).clip(0.0, 2.0)
    out["stress_score"] = score

    regime = np.full(len(out), -1, dtype=np.int8)
    valid = out["valid_for_stress"].astype(bool).to_numpy()
    score_arr = score.to_numpy()

    regime[valid & (score_arr < params.moderate_threshold)] = 0
    regime[
        valid
        & (score_arr >= params.moderate_threshold)
        & (score_arr < params.high_threshold)
    ] = 1
    regime[valid & (score_arr >= params.high_threshold)] = 2

    out["stress_regime"] = regime
    return out


def build_stress_dataset(
    audited_csv_path: str | Path,
    train_start: str,
    val_start: str,
    test_start: str,
    rolling_window_hours: int = 24,
    high_regime_quantile: float = 0.75,
) -> tuple[pd.DataFrame, StressModelParams]:
    """End-to-end Phase 2 stress pipeline: load -> causal features -> chronological split -> fit on train -> transform."""
    hourly = load_audited_hourly_pgcb(audited_csv_path)
    with_inputs = compute_causal_stress_inputs(hourly, rolling_window_hours=rolling_window_hours)
    with_splits = assign_chronological_splits(
        with_inputs,
        train_start=train_start,
        val_start=val_start,
        test_start=test_start,
    )
    params = fit_stress_model_on_train(
        with_splits,
        train_start=train_start,
        val_start=val_start,
        test_start=test_start,
        rolling_window_hours=rolling_window_hours,
        high_regime_quantile=high_regime_quantile,
    )
    featured = apply_stress_model(with_splits, params)
    return featured, params
