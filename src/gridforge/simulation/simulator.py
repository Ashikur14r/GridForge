"""Physical hourly backup-power simulator (Phase 3 / Level 2).

Architecture contract (Handover Note Section 29.1 & 29.4):
  - Physics lives in ONE place: `step()`.
  - Every policy (P1, P1b, P1c, P2, P3, and P4 oracle) produces `ActionRequest`s
    validated and executed by the exact same `step()` function.
  - Infeasible actions fail loudly with `InfeasibleActionError` (never silently clipped).
  - Battery efficiency losses and curtailed surplus are tracked explicitly.
  - Critical load is always served before non-critical load; unmet energy is always recorded.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from gridforge.scenarios.generator import Scenario

NUMERICAL_TOL = 1e-9


class InfeasibleActionError(ValueError):
    """Raised when a policy submits an action that violates physical constraints."""


@dataclass(frozen=True)
class SimParams:
    """Immutable physical and economic parameters loaded from YAML config."""

    dt_hours: float
    batt_capacity_kwh: float
    soc_min_fraction: float
    soc_max_fraction: float
    initial_soc_fraction: float
    inverter_power_kw: float
    eta_ch: float
    eta_dis: float
    degradation_cost_bdt_per_kwh: float
    throughput_definition: str
    gen_rated_power_kw: float
    gen_min_on_time_hours: int
    gen_fuel_idle_litres_per_hour: float
    gen_fuel_litres_per_kwh: float
    gen_start_cost_bdt: float
    allow_gen_battery_charging: bool
    grid_import_limit_kw: float
    grid_tariff_bdt_per_kwh: float
    diesel_price_bdt_per_litre: float
    crit_unserved_penalty_bdt_per_kwh: float
    noncrit_unserved_penalty_bdt_per_kwh: float
    terminal_soc_rule: str

    @property
    def soc_min_kwh(self) -> float:
        return self.batt_capacity_kwh * self.soc_min_fraction

    @property
    def soc_max_kwh(self) -> float:
        return self.batt_capacity_kwh * self.soc_max_fraction

    @property
    def initial_soc_kwh(self) -> float:
        return self.batt_capacity_kwh * self.initial_soc_fraction

    @classmethod
    def from_configs(
        cls,
        base_cfg: dict[str, Any],
        exp_cfg: dict[str, Any],
    ) -> SimParams:
        """Build validated `SimParams` from `base_case.yaml` and `experiment.yaml`."""
        sim = base_cfg["simulation"]
        batt = base_cfg["battery"]
        gen = base_cfg["generator"]
        gp = base_cfg["grid_and_prices"]
        term = base_cfg["terminal_soc"]
        ev = exp_cfg["evaluation"]

        params = cls(
            dt_hours=float(sim["time_step_hours"]["value"]),
            batt_capacity_kwh=float(batt["capacity_kwh"]["value"]),
            soc_min_fraction=float(batt["soc_min_fraction"]["value"]),
            soc_max_fraction=float(batt["soc_max_fraction"]["value"]),
            initial_soc_fraction=float(batt["initial_soc_fraction"]["value"]),
            inverter_power_kw=float(batt["inverter_power_kw"]["value"]),
            eta_ch=float(batt["charge_efficiency"]["value"]),
            eta_dis=float(batt["discharge_efficiency"]["value"]),
            degradation_cost_bdt_per_kwh=float(batt["degradation_cost_bdt_per_kwh"]["value"]),
            throughput_definition=str(batt["throughput_definition"]["value"]),
            gen_rated_power_kw=float(gen["rated_power_kw"]["value"]),
            gen_min_on_time_hours=int(gen["min_on_time_hours"]["value"]),
            gen_fuel_idle_litres_per_hour=float(gen["fuel_idle_litres_per_hour"]["value"]),
            gen_fuel_litres_per_kwh=float(gen["fuel_litres_per_kwh"]["value"]),
            gen_start_cost_bdt=float(gen["start_cost_bdt"]["value"]),
            allow_gen_battery_charging=bool(gen["allow_gen_battery_charging"]["value"]),
            grid_import_limit_kw=float(gp["grid_import_limit_kw"]["value"]),
            grid_tariff_bdt_per_kwh=float(gp["grid_tariff_bdt_per_kwh"]["value"]),
            diesel_price_bdt_per_litre=float(gp["diesel_price_bdt_per_litre"]["value"]),
            crit_unserved_penalty_bdt_per_kwh=float(
                ev["critical_unserved_penalty_bdt_per_kwh"]["value"]
            ),
            noncrit_unserved_penalty_bdt_per_kwh=float(
                ev["noncritical_unserved_penalty_bdt_per_kwh"]["value"]
            ),
            terminal_soc_rule=str(term["rule"]["value"]),
        )
        params.validate()
        return params

    def validate(self) -> None:
        """Fail loudly if any parameter is physically invalid."""
        if self.dt_hours <= 0:
            raise ValueError("dt_hours must be > 0.")
        if self.batt_capacity_kwh <= 0:
            raise ValueError("batt_capacity_kwh must be > 0.")
        if not (0.0 <= self.soc_min_fraction < self.soc_max_fraction <= 1.0):
            raise ValueError("Require 0 <= soc_min_fraction < soc_max_fraction <= 1.")
        if not (self.soc_min_fraction <= self.initial_soc_fraction <= self.soc_max_fraction):
            raise ValueError("initial_soc_fraction must lie within [soc_min, soc_max].")
        if not (0.0 < self.eta_ch <= 1.0 and 0.0 < self.eta_dis <= 1.0):
            raise ValueError("Battery efficiencies must lie in (0, 1].")
        if (
            self.inverter_power_kw < 0
            or self.gen_rated_power_kw < 0
            or self.grid_import_limit_kw < 0
        ):
            raise ValueError("Power limits must be non-negative.")
        if self.gen_min_on_time_hours < 1:
            raise ValueError("gen_min_on_time_hours must be >= 1.")
        if self.gen_fuel_idle_litres_per_hour < 0 or self.gen_fuel_litres_per_kwh < 0:
            raise ValueError("Generator fuel parameters must be non-negative.")
        if self.throughput_definition not in ("charge_plus_discharge", "discharge_only"):
            raise ValueError(f"Invalid throughput_definition: {self.throughput_definition!r}")
        if self.terminal_soc_rule not in ("tariff_valuation", "none"):
            raise ValueError(f"Invalid terminal_soc_rule: {self.terminal_soc_rule!r}")


@dataclass(frozen=True)
class SimState:
    """Physical state of the backup system at the start of step `t`."""

    t: int
    soc_kwh: float
    gen_on: bool
    gen_hours_on: int  # consecutive hours generator has been on prior to step t


@dataclass(frozen=True)
class ExogenousStep:
    """Realized exogenous inputs at step `t` (no future values)."""

    t: int
    hour_of_day: int
    critical_load_kw: float
    noncritical_load_kw: float
    grid_available: bool
    stress_regime: int
    stress_score: float

    @property
    def total_load_kw(self) -> float:
        return self.critical_load_kw + self.noncritical_load_kw


@dataclass(frozen=True)
class ActionRequest:
    """Dispatch action requested by a policy for step `t`."""

    grid_import_kw: float
    gen_on: bool
    gen_power_kw: float
    batt_charge_kw: float
    batt_discharge_kw: float


@dataclass(frozen=True)
class StepRecord:
    """Complete physical and economic accounting record for step `t`."""

    t: int
    hour_of_day: int
    grid_available: bool
    critical_load_kw: float
    noncritical_load_kw: float
    total_load_kw: float
    grid_import_kw: float
    gen_on: bool
    gen_started: bool
    gen_power_kw: float
    batt_charge_kw: float
    batt_discharge_kw: float
    served_crit_kw: float
    served_nc_kw: float
    unserved_crit_kwh: float
    unserved_nc_kwh: float
    curtailed_kw: float
    batt_loss_kwh: float
    batt_throughput_kwh: float
    soc_start_kwh: float
    soc_end_kwh: float
    fuel_litres: float
    grid_cost_bdt: float
    diesel_cost_bdt: float
    degradation_cost_bdt: float
    gen_start_cost_bdt: float
    unserved_penalty_bdt: float
    operating_cost_bdt: float
    total_cost_with_penalty_bdt: float
    energy_balance_residual_kw: float


@dataclass(frozen=True)
class EpisodeResult:
    """Aggregated physical and economic outcomes for one policy on one scenario."""

    scenario_id: str
    policy_name: str
    records: tuple[StepRecord, ...]
    final_state: SimState
    operating_cost_bdt: float
    terminal_soc_adjustment_bdt: float
    adjusted_operating_cost_bdt: float
    unserved_penalty_bdt: float
    total_objective_bdt: float
    critical_ens_kwh: float
    noncritical_ens_kwh: float
    fuel_litres: float
    gen_runtime_hours: int
    gen_starts: int
    batt_throughput_kwh: float
    batt_loss_kwh: float
    min_soc_fraction: float
    grid_import_kwh: float
    curtailed_kwh: float
    grid_cost_bdt: float
    diesel_cost_bdt: float
    degradation_cost_bdt: float
    gen_start_cost_bdt: float
    solver_failures: int = 0
    fallback_steps: int = 0
    evidence_label: str = "simulation_result"


def initial_state(params: SimParams) -> SimState:
    """Create the canonical initial state at t=0."""
    return SimState(
        t=0,
        soc_kwh=params.initial_soc_kwh,
        gen_on=False,
        gen_hours_on=0,
    )


def max_charge_power_kw(soc_kwh: float, params: SimParams) -> float:
    """Maximum physically feasible battery charging power (kW) at current SOC."""
    headroom_kwh = max(0.0, params.soc_max_kwh - soc_kwh)
    return min(params.inverter_power_kw, headroom_kwh / (params.dt_hours * params.eta_ch))


def max_discharge_power_kw(soc_kwh: float, params: SimParams) -> float:
    """Maximum physically feasible battery discharging power (kW) at current SOC."""
    available_kwh = max(0.0, soc_kwh - params.soc_min_kwh)
    return min(params.inverter_power_kw, available_kwh * params.eta_dis / params.dt_hours)


def step(
    state: SimState,
    action: ActionRequest,
    exog: ExogenousStep,
    params: SimParams,
) -> tuple[SimState, StepRecord]:
    """Advance the physical system by one time step and verify every invariant.

    Raises `InfeasibleActionError` if `action` violates any physical or operational limit.
    """
    # 0. Validate exogenous inputs
    if exog.critical_load_kw < -NUMERICAL_TOL or exog.noncritical_load_kw < -NUMERICAL_TOL:
        raise ValueError("Loads must be non-negative.")

    # 1. Validate action finiteness & non-negativity
    powers = (
        action.grid_import_kw,
        action.gen_power_kw,
        action.batt_charge_kw,
        action.batt_discharge_kw,
    )
    if any(not np.isfinite(p) for p in powers):
        raise InfeasibleActionError(f"Non-finite power in action: {action}")
    if any(p < -NUMERICAL_TOL for p in powers):
        raise InfeasibleActionError(f"Negative power in action: {action}")

    p_grid = max(0.0, float(action.grid_import_kw))
    p_gen = max(0.0, float(action.gen_power_kw))
    p_ch = max(0.0, float(action.batt_charge_kw))
    p_dis = max(0.0, float(action.batt_discharge_kw))

    # 2. Grid availability & import limit
    if not exog.grid_available and p_grid > NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: grid_import_kw={p_grid:.4f} requested while grid is unavailable."
        )
    if p_grid > params.grid_import_limit_kw + NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: grid_import_kw={p_grid:.4f} exceeds limit {params.grid_import_limit_kw}."
        )

    # 3. Generator state, minimum on-time, and rating
    if state.gen_on and state.gen_hours_on < params.gen_min_on_time_hours and not action.gen_on:
        raise InfeasibleActionError(
            f"t={state.t}: cannot stop generator; gen_hours_on={state.gen_hours_on} "
            f"< min_on_time_hours={params.gen_min_on_time_hours}."
        )
    if not action.gen_on and p_gen > NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: gen_power_kw={p_gen:.4f} > 0 while gen_on=False."
        )
    if p_gen > params.gen_rated_power_kw + NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: gen_power_kw={p_gen:.4f} exceeds rated {params.gen_rated_power_kw}."
        )

    # 4. Battery mutual exclusion, inverter limits, and generator-charging rule
    if p_ch > NUMERICAL_TOL and p_dis > NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: simultaneous charge ({p_ch:.4f} kW) and discharge ({p_dis:.4f} kW)."
        )
    if p_ch > params.inverter_power_kw + NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: batt_charge_kw={p_ch:.4f} exceeds inverter {params.inverter_power_kw}."
        )
    if p_dis > params.inverter_power_kw + NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: batt_discharge_kw={p_dis:.4f} exceeds inverter {params.inverter_power_kw}."
        )
    if not params.allow_gen_battery_charging and p_ch > p_grid + NUMERICAL_TOL:
        raise InfeasibleActionError(
            f"t={state.t}: battery charging from generator is disabled in config."
        )

    # 5. Battery SOC update & bounds
    dt = params.dt_hours
    if p_ch > 0.0:
        soc_next = state.soc_kwh + p_ch * dt * params.eta_ch
        batt_loss_kwh = p_ch * dt * (1.0 - params.eta_ch)
    elif p_dis > 0.0:
        soc_next = state.soc_kwh - (p_dis * dt) / params.eta_dis
        batt_loss_kwh = p_dis * dt * (1.0 / params.eta_dis - 1.0)
    else:
        soc_next = state.soc_kwh
        batt_loss_kwh = 0.0

    if soc_next < params.soc_min_kwh - 1e-6 or soc_next > params.soc_max_kwh + 1e-6:
        raise InfeasibleActionError(
            f"t={state.t}: SOC {soc_next:.6f} kWh violates bounds "
            f"[{params.soc_min_kwh:.4f}, {params.soc_max_kwh:.4f}] kWh."
        )
    soc_next = float(np.clip(soc_next, params.soc_min_kwh, params.soc_max_kwh))

    # 6. Supply vs charging feasibility and priority load serving
    net_bus_supply_kw = p_grid + p_gen + p_dis - p_ch
    if net_bus_supply_kw < -1e-6:
        raise InfeasibleActionError(
            f"t={state.t}: battery charging ({p_ch:.4f} kW) exceeds grid+gen supply ({p_grid + p_gen:.4f} kW)."
        )
    net_bus_supply_kw = max(0.0, net_bus_supply_kw)

    crit_kw = max(0.0, float(exog.critical_load_kw))
    nc_kw = max(0.0, float(exog.noncritical_load_kw))

    served_crit_kw = min(crit_kw, net_bus_supply_kw)
    unserved_crit_kw = max(0.0, crit_kw - served_crit_kw)
    rem_after_crit = max(0.0, net_bus_supply_kw - served_crit_kw)

    served_nc_kw = min(nc_kw, rem_after_crit)
    unserved_nc_kw = max(0.0, nc_kw - served_nc_kw)
    curtailed_kw = max(0.0, rem_after_crit - served_nc_kw)

    # 7. Exact energy balance verification
    lhs = p_grid + p_gen + p_dis
    rhs = served_crit_kw + served_nc_kw + p_ch + curtailed_kw
    balance_residual_kw = lhs - rhs
    if abs(balance_residual_kw) > 1e-6:
        raise RuntimeError(
            f"Energy balance invariant failed at t={state.t}: residual={balance_residual_kw:.9f} kW"
        )

    # 8. Costs and fuel accounting (Willans-line fuel curve: idle + incremental)
    gen_started = bool(action.gen_on and not state.gen_on)
    fuel_litres = (
        (params.gen_fuel_idle_litres_per_hour + p_gen * params.gen_fuel_litres_per_kwh) * dt
        if action.gen_on
        else 0.0
    )

    if params.throughput_definition == "charge_plus_discharge":
        batt_throughput_kwh = (p_ch + p_dis) * dt
    else:
        batt_throughput_kwh = p_dis * dt

    grid_cost_bdt = p_grid * dt * params.grid_tariff_bdt_per_kwh
    diesel_cost_bdt = fuel_litres * params.diesel_price_bdt_per_litre
    degradation_cost_bdt = batt_throughput_kwh * params.degradation_cost_bdt_per_kwh
    gen_start_cost_bdt = params.gen_start_cost_bdt if gen_started else 0.0

    unserved_crit_kwh = unserved_crit_kw * dt
    unserved_nc_kwh = unserved_nc_kw * dt
    unserved_penalty_bdt = (
        unserved_crit_kwh * params.crit_unserved_penalty_bdt_per_kwh
        + unserved_nc_kwh * params.noncrit_unserved_penalty_bdt_per_kwh
    )
    operating_cost_bdt = grid_cost_bdt + diesel_cost_bdt + degradation_cost_bdt + gen_start_cost_bdt
    total_cost_with_penalty_bdt = operating_cost_bdt + unserved_penalty_bdt

    next_gen_hours = (state.gen_hours_on + 1) if action.gen_on else 0
    next_state = SimState(
        t=state.t + 1,
        soc_kwh=soc_next,
        gen_on=bool(action.gen_on),
        gen_hours_on=next_gen_hours,
    )
    record = StepRecord(
        t=state.t,
        hour_of_day=exog.hour_of_day,
        grid_available=exog.grid_available,
        critical_load_kw=crit_kw,
        noncritical_load_kw=nc_kw,
        total_load_kw=crit_kw + nc_kw,
        grid_import_kw=p_grid,
        gen_on=bool(action.gen_on),
        gen_started=gen_started,
        gen_power_kw=p_gen,
        batt_charge_kw=p_ch,
        batt_discharge_kw=p_dis,
        served_crit_kw=served_crit_kw,
        served_nc_kw=served_nc_kw,
        unserved_crit_kwh=unserved_crit_kwh,
        unserved_nc_kwh=unserved_nc_kwh,
        curtailed_kw=curtailed_kw,
        batt_loss_kwh=batt_loss_kwh,
        batt_throughput_kwh=batt_throughput_kwh,
        soc_start_kwh=state.soc_kwh,
        soc_end_kwh=soc_next,
        fuel_litres=fuel_litres,
        grid_cost_bdt=grid_cost_bdt,
        diesel_cost_bdt=diesel_cost_bdt,
        degradation_cost_bdt=degradation_cost_bdt,
        gen_start_cost_bdt=gen_start_cost_bdt,
        unserved_penalty_bdt=unserved_penalty_bdt,
        operating_cost_bdt=operating_cost_bdt,
        total_cost_with_penalty_bdt=total_cost_with_penalty_bdt,
        energy_balance_residual_kw=balance_residual_kw,
    )
    return next_state, record


def compute_terminal_soc_adjustment(final_soc_kwh: float, params: SimParams) -> float:
    """Compute transparent terminal SOC cost adjustment relative to initial SOC."""
    if params.terminal_soc_rule == "none":
        return 0.0
    delta_kwh = params.initial_soc_kwh - final_soc_kwh
    if delta_kwh >= 0.0:
        # Shortfall: cost to recharge from grid back to initial SOC
        return (delta_kwh / params.eta_ch) * params.grid_tariff_bdt_per_kwh
    # Surplus: credit at avoided grid import value upon discharge
    return delta_kwh * params.eta_dis * params.grid_tariff_bdt_per_kwh


PolicyFn = Callable[[SimState, ExogenousStep, SimParams], ActionRequest]


def run_episode(
    scenario: Scenario,
    policy_name: str,
    policy_fn: PolicyFn,
    params: SimParams,
) -> EpisodeResult:
    """Run a causal policy step-by-step on `scenario` through the single `step()` function.

    The policy ONLY receives the current `SimState`, the current `ExogenousStep`
    (no future realized load or grid availability), and `SimParams`.
    """
    state = initial_state(params)
    records: list[StepRecord] = []

    for t in range(scenario.hours):
        exog = ExogenousStep(
            t=t,
            hour_of_day=int(scenario.hour_of_day[t]),
            critical_load_kw=float(scenario.critical_load_kw[t]),
            noncritical_load_kw=float(scenario.noncritical_load_kw[t]),
            grid_available=bool(scenario.grid_available[t]),
            stress_regime=int(scenario.stress_regime[t]),
            stress_score=float(scenario.stress_score[t]),
        )
        action = policy_fn(state, exog, params)
        state, rec = step(state, action, exog, params)
        records.append(rec)

    return summarize_episode(
        scenario_id=scenario.scenario_id,
        policy_name=policy_name,
        records=records,
        final_state=state,
        params=params,
    )


def summarize_episode(
    scenario_id: str,
    policy_name: str,
    records: list[StepRecord],
    final_state: SimState,
    params: SimParams,
    solver_failures: int = 0,
    fallback_steps: int = 0,
) -> EpisodeResult:
    """Aggregate step records into an `EpisodeResult`."""
    dt = params.dt_hours
    op_cost = sum(r.operating_cost_bdt for r in records)
    term_adj = compute_terminal_soc_adjustment(final_state.soc_kwh, params)
    unserved_pen = sum(r.unserved_penalty_bdt for r in records)
    min_soc_frac = (
        min(min(r.soc_start_kwh, r.soc_end_kwh) for r in records) / params.batt_capacity_kwh
        if records
        else params.initial_soc_fraction
    )

    return EpisodeResult(
        scenario_id=scenario_id,
        policy_name=policy_name,
        records=tuple(records),
        final_state=final_state,
        operating_cost_bdt=op_cost,
        terminal_soc_adjustment_bdt=term_adj,
        adjusted_operating_cost_bdt=op_cost + term_adj,
        unserved_penalty_bdt=unserved_pen,
        total_objective_bdt=op_cost + term_adj + unserved_pen,
        critical_ens_kwh=sum(r.unserved_crit_kwh for r in records),
        noncritical_ens_kwh=sum(r.unserved_nc_kwh for r in records),
        fuel_litres=sum(r.fuel_litres for r in records),
        gen_runtime_hours=sum(1 for r in records if r.gen_on),
        gen_starts=sum(1 for r in records if r.gen_started),
        batt_throughput_kwh=sum(r.batt_throughput_kwh for r in records),
        batt_loss_kwh=sum(r.batt_loss_kwh for r in records),
        min_soc_fraction=min_soc_frac,
        grid_import_kwh=sum(r.grid_import_kw * dt for r in records),
        curtailed_kwh=sum(r.curtailed_kw * dt for r in records),
        grid_cost_bdt=sum(r.grid_cost_bdt for r in records),
        diesel_cost_bdt=sum(r.diesel_cost_bdt for r in records),
        degradation_cost_bdt=sum(r.degradation_cost_bdt for r in records),
        gen_start_cost_bdt=sum(r.gen_start_cost_bdt for r in records),
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
