"""Rule-based baseline dispatch policies: P1 (fixed), P1b (tuned), P1c (time-aware).

All baseline policies are strictly causal: they observe ONLY the current
`SimState`, current `ExogenousStep`, and `SimParams` (never future values).
"""

from __future__ import annotations

from dataclasses import dataclass

from gridforge.simulation.simulator import (
    ActionRequest,
    ExogenousStep,
    PolicyFn,
    SimParams,
    SimState,
    max_charge_power_kw,
    max_discharge_power_kw,
)


@dataclass(frozen=True)
class ThresholdPolicyConfig:
    """Configuration for fixed-threshold (P1/P1b) and time-aware (P1c) baselines."""

    name: str
    gen_start_soc_fraction: float
    charge_target_soc_fraction: float
    charge_from_gen_when_on: bool = False
    # Optional P1c time-aware evening/peak reserve settings
    peak_start_hour: int | None = None
    peak_end_hour: int | None = None
    peak_gen_start_soc_fraction: float | None = None
    pre_peak_charge_target_fraction: float | None = None


def _effective_thresholds(
    hour_of_day: int,
    cfg: ThresholdPolicyConfig,
) -> tuple[float, float]:
    """Return `(gen_start_soc_fraction, charge_target_soc_fraction)` for `hour_of_day`."""
    gen_thresh = cfg.gen_start_soc_fraction
    charge_target = cfg.charge_target_soc_fraction

    if (
        cfg.peak_start_hour is not None
        and cfg.peak_end_hour is not None
        and cfg.peak_gen_start_soc_fraction is not None
    ):
        if cfg.peak_start_hour <= hour_of_day < cfg.peak_end_hour:
            gen_thresh = cfg.peak_gen_start_soc_fraction
        if cfg.pre_peak_charge_target_fraction is not None and hour_of_day < cfg.peak_end_hour:
            charge_target = max(charge_target, cfg.pre_peak_charge_target_fraction)

    return gen_thresh, charge_target


def make_threshold_policy(cfg: ThresholdPolicyConfig) -> PolicyFn:
    """Create a deterministic, strictly causal threshold dispatch policy."""

    def policy(state: SimState, exog: ExogenousStep, params: SimParams) -> ActionRequest:
        dt = params.dt_hours
        total_load = exog.total_load_kw
        gen_thresh_frac, charge_target_frac = _effective_thresholds(exog.hour_of_day, cfg)
        charge_target_kwh = charge_target_frac * params.batt_capacity_kwh
        must_keep_gen_on = state.gen_on and (state.gen_hours_on < params.gen_min_on_time_hours)

        p_ch_max = max_charge_power_kw(state.soc_kwh, params)
        p_dis_max = max_discharge_power_kw(state.soc_kwh, params)

        if exog.grid_available:
            # Grid is UP: serve load from grid, charge battery toward target, stop generator if allowed
            gen_on = must_keep_gen_on
            p_grid_for_load = min(total_load, params.grid_import_limit_kw)
            shortfall = max(0.0, total_load - p_grid_for_load)

            p_gen = 0.0
            p_dis = 0.0
            p_ch = 0.0

            if shortfall > 1e-9:
                # Rare case: site load exceeds grid import limit
                if gen_on:
                    p_gen = min(shortfall, params.gen_rated_power_kw)
                    shortfall = max(0.0, shortfall - p_gen)
                if shortfall > 1e-9:
                    p_dis = min(shortfall, p_dis_max)
            else:
                # Spare grid import capacity can charge the battery toward charge_target_kwh
                if state.soc_kwh < charge_target_kwh - 1e-9:
                    energy_needed_kwh = charge_target_kwh - state.soc_kwh
                    p_needed_kw = energy_needed_kwh / (dt * params.eta_ch)
                    grid_spare_kw = max(0.0, params.grid_import_limit_kw - p_grid_for_load)
                    p_ch = min(p_needed_kw, p_ch_max, grid_spare_kw)

            p_grid = p_grid_for_load + p_ch
            return ActionRequest(
                grid_import_kw=p_grid,
                gen_on=gen_on,
                gen_power_kw=p_gen,
                batt_charge_kw=p_ch,
                batt_discharge_kw=p_dis,
            )

        # Grid is DOWN
        soc_frac = state.soc_kwh / params.batt_capacity_kwh
        gen_on = must_keep_gen_on or (soc_frac <= gen_thresh_frac + 1e-12)

        if not gen_on:
            # Discharge battery to serve load within inverter and SOC floor limits
            p_dis = min(total_load, p_dis_max)
            return ActionRequest(
                grid_import_kw=0.0,
                gen_on=False,
                gen_power_kw=0.0,
                batt_charge_kw=0.0,
                batt_discharge_kw=p_dis,
            )

        # Generator is ON during outage
        p_gen = min(total_load, params.gen_rated_power_kw)
        rem_load = max(0.0, total_load - p_gen)
        p_dis = 0.0
        p_ch = 0.0

        if rem_load > 1e-9:
            # Load exceeds generator rating: supplement from battery if headroom above floor exists
            p_dis = min(rem_load, p_dis_max)
        elif cfg.charge_from_gen_when_on and params.allow_gen_battery_charging:
            # Optional generator-to-battery charging up to threshold + margin
            gen_spare_kw = max(0.0, params.gen_rated_power_kw - p_gen)
            target_kwh = min(charge_target_kwh, params.soc_max_kwh)
            if state.soc_kwh < target_kwh - 1e-9 and gen_spare_kw > 1e-9:
                p_needed_kw = (target_kwh - state.soc_kwh) / (dt * params.eta_ch)
                p_ch = min(p_needed_kw, p_ch_max, gen_spare_kw)
                p_gen += p_ch

        return ActionRequest(
            grid_import_kw=0.0,
            gen_on=True,
            gen_power_kw=p_gen,
            batt_charge_kw=p_ch,
            batt_discharge_kw=p_dis,
        )

    return policy


def make_p1_default(
    gen_start_soc_fraction: float = 0.25,
    charge_target_soc_fraction: float = 0.90,
) -> tuple[str, PolicyFn]:
    """P1: untuned fixed-threshold baseline (Appendix D)."""
    cfg = ThresholdPolicyConfig(
        name="P1_fixed_25",
        gen_start_soc_fraction=gen_start_soc_fraction,
        charge_target_soc_fraction=charge_target_soc_fraction,
    )
    return cfg.name, make_threshold_policy(cfg)


def make_p1b_tuned(
    gen_start_soc_fraction: float,
    charge_target_soc_fraction: float = 0.90,
) -> tuple[str, PolicyFn]:
    """P1b: validation-tuned fixed-threshold baseline (Section 9 & 30)."""
    cfg = ThresholdPolicyConfig(
        name=f"P1b_tuned_{round(gen_start_soc_fraction * 100)}",
        gen_start_soc_fraction=gen_start_soc_fraction,
        charge_target_soc_fraction=charge_target_soc_fraction,
    )
    return cfg.name, make_threshold_policy(cfg)


def make_p1c_time_aware(
    offpeak_gen_start_soc_fraction: float = 0.30,
    peak_gen_start_soc_fraction: float = 0.50,
    peak_start_hour: int = 13,
    peak_end_hour: int = 22,
    charge_target_soc_fraction: float = 0.90,
) -> tuple[str, PolicyFn]:
    """P1c: time-aware reserve baseline holding extra battery charge during peak hours."""
    cfg = ThresholdPolicyConfig(
        name="P1c_time_aware",
        gen_start_soc_fraction=offpeak_gen_start_soc_fraction,
        charge_target_soc_fraction=charge_target_soc_fraction,
        peak_start_hour=peak_start_hour,
        peak_end_hour=peak_end_hour,
        peak_gen_start_soc_fraction=peak_gen_start_soc_fraction,
        pre_peak_charge_target_fraction=charge_target_soc_fraction,
    )
    return cfg.name, make_threshold_policy(cfg)
