"""Synthetic small-business demand and outage scenario generator (Phase 2).

Evidence labels:
  - All site demand traces and site grid-availability traces are `scenario_parameter`
    (synthetic), NEVER measured Bangladesh shop outages.
  - National PGCB stress regimes are resampled in contiguous historical blocks from
    the requested chronological split (`train`, `val`, or `test`) to preserve
    temporal persistence and prevent cross-split leakage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class HistoricalBlock:
    """A contiguous, gap-free, valid historical slice from one chronological split."""

    block_id: str
    split: str
    start_timestamp: str
    dominant_regime: int
    stress_regime: np.ndarray  # shape (L,), values in {0, 1, 2}
    stress_score: np.ndarray  # shape (L,), float
    hour_of_day: np.ndarray  # shape (L,), int in 0..23


@dataclass(frozen=True)
class Scenario:
    """One complete synthetic episode for fair policy benchmarking."""

    scenario_id: str
    family: str
    split: str
    mapping_level: str
    seed: int
    source_block_ids: tuple[str, ...]
    hours: int
    hour_of_day: np.ndarray  # shape (T,), int
    total_load_kw: np.ndarray  # shape (T,), float >= 0
    critical_load_kw: np.ndarray  # shape (T,), float, 0 <= crit <= total
    noncritical_load_kw: np.ndarray  # shape (T,), float >= 0
    grid_available: np.ndarray  # shape (T,), bool
    stress_regime: np.ndarray  # shape (T,), int in {0, 1, 2}
    stress_score: np.ndarray  # shape (T,), float
    evidence_label: str = "scenario_parameter"


def extract_contiguous_blocks(
    stress_df: pd.DataFrame,
    split: str,
    block_length_hours: int = 24,
) -> list[HistoricalBlock]:
    """Extract all contiguous, gap-free, outlier-free historical blocks from one split.

    Blocks are non-overlapping (stride = block_length_hours) and aligned to hour 0
    when available, or contiguous windows strictly inside `split`.
    """
    sub = stress_df[stress_df["split"] == split].sort_values("datetime").reset_index(drop=True)
    if len(sub) < block_length_hours:
        raise ValueError(
            f"Split {split!r} has only {len(sub)} rows; need >= {block_length_hours}."
        )

    dt = sub["datetime"].to_numpy()
    valid = (sub["stress_regime"].to_numpy() >= 0) & sub["valid_for_stress"].to_numpy(dtype=bool)
    regimes = sub["stress_regime"].to_numpy(dtype=np.int8)
    scores = sub["stress_score"].to_numpy(dtype=np.float64)
    hod = sub["datetime"].dt.hour.to_numpy(dtype=np.int8)

    blocks: list[HistoricalBlock] = []
    i = 0
    n = len(sub)
    align_midnight = block_length_hours % 24 == 0
    while i + block_length_hours <= n:
        if align_midnight and int(hod[i]) != 0:
            i += 1
            continue
        window_valid = valid[i : i + block_length_hours]
        if not np.all(window_valid):
            i += 1
            continue
        # Verify strictly 1-hour spacing across the entire block (no silent gap crossing)
        diffs = np.diff(dt[i : i + block_length_hours])
        one_hour = np.timedelta64(1, "h")
        if not np.all(diffs == one_hour):
            i += 1
            continue

        start_ts = pd.Timestamp(dt[i]).isoformat()
        w_reg = regimes[i : i + block_length_hours].copy()
        w_score = scores[i : i + block_length_hours].copy()
        w_hod = hod[i : i + block_length_hours].copy()
        # A block is classified as high (2) or moderate (1) if >= 15% of its hours
        # (>= 4h in a 24h day) experience that stress level, preventing calm overnight
        # hours from masking severe afternoon/evening stress days.
        min_stress_hours = max(1, int(np.ceil(0.15 * block_length_hours)))
        if int((w_reg == 2).sum()) >= min_stress_hours:
            dom_regime = 2
        elif int((w_reg >= 1).sum()) >= min_stress_hours:
            dom_regime = 1
        else:
            dom_regime = 0

        blocks.append(
            HistoricalBlock(
                block_id=f"{split}_{start_ts}",
                split=split,
                start_timestamp=start_ts,
                dominant_regime=dom_regime,
                stress_regime=w_reg,
                stress_score=w_score,
                hour_of_day=w_hod,
            )
        )
        i += block_length_hours  # non-overlapping blocks

    if not blocks:
        raise ValueError(f"No valid contiguous {block_length_hours}h blocks found in split {split!r}.")
    return blocks


def generate_small_business_demand(
    hour_of_day: np.ndarray,
    rng: np.random.Generator,
    base_cfg: dict[str, Any],
    demand_scale: float = 1.0,
    add_spikes: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate synthetic hourly total, critical, and non-critical load (kW).

    Uses a deterministic diurnal shape for a Bangladesh small shop/office
    (09:00-22:00 operating window, ~3 kW average active load, ~6 kW peak,
    ~1.2 kW critical load) plus seeded AR(1) bounded noise.
    """
    site = base_cfg["site_demand"]
    op_start = int(site["operating_start_hour"]["value"])
    op_end = int(site["operating_end_hour"]["value"])
    avg_load = float(site["average_active_load_kw"]["value"])
    peak_load = float(site["peak_load_kw"]["value"])
    crit_nom = float(site["critical_load_kw"]["value"])

    n = len(hour_of_day)
    base_total = np.empty(n, dtype=np.float64)
    base_crit = np.empty(n, dtype=np.float64)

    for idx, h in enumerate(hour_of_day):
        if op_start <= h < op_end:
            # Diurnal curve: morning ramp, afternoon cooling peak, evening lighting/shop peak
            if 13 <= h <= 16 or 18 <= h <= 20:
                mult = 1.35
            elif h in (op_start, op_end - 1):
                mult = 0.75
            else:
                mult = 0.95
            base_total[idx] = avg_load * mult
            base_crit[idx] = crit_nom
        else:
            # Overnight standby (refrigeration, security lighting, router)
            base_total[idx] = 0.55
            base_crit[idx] = 0.35

    # Seeded AR(1) multiplicative noise (persistent load fluctuations)
    noise = np.zeros(n, dtype=np.float64)
    for t in range(n):
        eps = rng.normal(0.0, 0.08)
        noise[t] = (0.65 * noise[t - 1] + eps) if t > 0 else eps

    total = base_total * demand_scale * np.clip(1.0 + noise, 0.75, 1.35)

    if add_spikes:
        # Inject 2-4 unexpected demand spikes during operating hours
        op_indices = np.where((hour_of_day >= op_start) & (hour_of_day < op_end))[0]
        if len(op_indices) > 0:
            n_spikes = min(len(op_indices), int(rng.integers(2, 5)))
            spike_idx = rng.choice(op_indices, size=n_spikes, replace=False)
            total[spike_idx] *= rng.uniform(1.35, 1.65, size=n_spikes)

    max_cap = peak_load * max(demand_scale, 1.0) * (1.25 if add_spikes else 1.0)
    total = np.clip(total, 0.20, max_cap)

    # Critical load: small noise, strictly <= total_load_kw
    crit_noise = rng.normal(1.0, 0.04, size=n)
    critical = np.clip(base_crit * crit_noise, 0.10, total)
    noncritical = np.maximum(0.0, total - critical)

    return total, critical, noncritical


def simulate_markov_outages(
    stress_regime: np.ndarray,
    rng: np.random.Generator,
    markov_params: dict[int, dict[str, float]],
    fail_mult: float = 1.0,
    persist_override: float | None = None,
) -> np.ndarray:
    """Generate a persistent binary grid-availability trace from national stress regimes.

    Returns boolean array `grid_available` where True = grid UP, False = grid DOWN.
    """
    n = len(stress_regime)
    available = np.ones(n, dtype=bool)
    is_up = True

    for t in range(n):
        reg = int(stress_regime[t])
        params = markov_params[reg]
        p_fail = min(0.95, float(params["p_fail"]) * fail_mult)
        p_persist = (
            float(persist_override)
            if persist_override is not None
            else float(params["p_persist"])
        )
        p_persist = min(0.95, max(0.05, p_persist))

        u = float(rng.random())
        if is_up:
            if u < p_fail:
                is_up = False
        else:
            if u >= p_persist:
                is_up = True
        available[t] = is_up

    return available


def _select_candidate_blocks(
    blocks: list[HistoricalBlock],
    family: str,
) -> list[HistoricalBlock]:
    """Filter historical blocks by scenario family while falling back cleanly if sparse."""
    if family == "normal_grid":
        filt = [b for b in blocks if b.dominant_regime == 0]
    elif family == "moderate_stress":
        filt = [b for b in blocks if b.dominant_regime == 1]
    elif family in ("high_stress", "long_persistent_outages", "combined_high_stress_high_demand"):
        filt = [b for b in blocks if b.dominant_regime == 2]
        if not filt:
            filt = [b for b in blocks if b.dominant_regime >= 1]
    else:
        filt = blocks
    return filt if filt else blocks


def generate_scenario(
    blocks: list[HistoricalBlock],
    family: str,
    split: str,
    mapping_level: str,
    seed: int,
    episode_length_hours: int,
    base_cfg: dict[str, Any],
    stress_cfg: dict[str, Any],
    scenario_index: int = 0,
) -> Scenario:
    """Generate a single reproducible synthetic Scenario from contiguous historical blocks."""
    rng = np.random.default_rng(seed)
    candidates = _select_candidate_blocks(blocks, family)
    block_len = len(candidates[0].stress_regime)
    n_blocks_needed = int(np.ceil(episode_length_hours / block_len))

    chosen_idx = rng.integers(0, len(candidates), size=n_blocks_needed)
    chosen = [candidates[int(idx)] for idx in chosen_idx]

    stress_regime = np.concatenate([b.stress_regime for b in chosen])[:episode_length_hours]
    stress_score = np.concatenate([b.stress_score for b in chosen])[:episode_length_hours]
    hour_of_day = np.concatenate([b.hour_of_day for b in chosen])[:episode_length_hours]
    source_block_ids = tuple(b.block_id for b in chosen)

    raw_mappings = stress_cfg["scenario_generation"]["outage_markov_mappings"]["value"]
    if mapping_level not in raw_mappings:
        raise ValueError(f"Unknown mapping_level {mapping_level!r}; expected one of {list(raw_mappings)}")
    markov_params = {int(k): v for k, v in raw_mappings[mapping_level].items()}

    # Family-specific stress & demand modifiers (all documented scenario parameters)
    demand_scale = 1.0
    add_spikes = False
    fail_mult = 1.0
    persist_override: float | None = None

    if family == "short_outages":
        fail_mult = 1.25
        persist_override = 0.20  # avg ~1.25h outages
    elif family == "long_persistent_outages":
        fail_mult = 1.15
        persist_override = 0.82  # avg ~5.5h outages
    elif family == "repeated_outages_short_recovery":
        fail_mult = 2.00
        persist_override = 0.50  # frequent 2h outages with short recovery
    elif family == "high_demand":
        demand_scale = 1.25
    elif family == "forecast_error_demand_spikes":
        add_spikes = True
    elif family == "combined_high_stress_high_demand":
        demand_scale = 1.25
        fail_mult = 1.35

    total_kw, crit_kw, noncrit_kw = generate_small_business_demand(
        hour_of_day=hour_of_day,
        rng=rng,
        base_cfg=base_cfg,
        demand_scale=demand_scale,
        add_spikes=add_spikes,
    )
    grid_available = simulate_markov_outages(
        stress_regime=stress_regime,
        rng=rng,
        markov_params=markov_params,
        fail_mult=fail_mult,
        persist_override=persist_override,
    )

    scenario_id = f"{split}_{mapping_level}_{family}_{scenario_index:04d}_s{seed}"
    return Scenario(
        scenario_id=scenario_id,
        family=family,
        split=split,
        mapping_level=mapping_level,
        seed=seed,
        source_block_ids=source_block_ids,
        hours=episode_length_hours,
        hour_of_day=hour_of_day,
        total_load_kw=total_kw,
        critical_load_kw=crit_kw,
        noncritical_load_kw=noncrit_kw,
        grid_available=grid_available,
        stress_regime=stress_regime,
        stress_score=stress_score,
    )


def generate_scenario_suite(
    blocks: list[HistoricalBlock],
    families: list[str],
    split: str,
    mapping_level: str,
    base_seed: int,
    scenarios_per_family: int,
    episode_length_hours: int,
    base_cfg: dict[str, Any],
    stress_cfg: dict[str, Any],
) -> list[Scenario]:
    """Generate a deterministic suite of scenarios across families with unique recorded seeds."""
    master_rng = np.random.default_rng(base_seed)
    suite: list[Scenario] = []
    for family in families:
        for idx in range(scenarios_per_family):
            sc_seed = int(master_rng.integers(1, 2**31 - 1))
            suite.append(
                generate_scenario(
                    blocks=blocks,
                    family=family,
                    split=split,
                    mapping_level=mapping_level,
                    seed=sc_seed,
                    episode_length_hours=episode_length_hours,
                    base_cfg=base_cfg,
                    stress_cfg=stress_cfg,
                    scenario_index=idx,
                )
            )
    return suite
