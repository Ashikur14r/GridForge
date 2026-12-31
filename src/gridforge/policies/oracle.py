"""P4 Perfect-Information MILP Oracle using SciPy milp (HiGHS).

IMPORTANT (Handover Note Section 9 & 21.1):
  - P4 sees realized future demand and grid availability over the full episode.
  - It is strictly a LOWER-BOUND reference, NEVER a deployable competitor.
  - Every oracle schedule is executed step-by-step through the exact same
    `simulator.step()` function to guarantee identical physics and accounting.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from gridforge.scenarios.generator import Scenario
from gridforge.simulation.simulator import (
    ActionRequest,
    EpisodeResult,
    ExogenousStep,
    SimParams,
    SimState,
    initial_state,
    step,
    summarize_episode,
)


@dataclass(frozen=True)
class MILPSolveResult:
    """Raw MILP solve diagnostics and extracted action sequence."""

    success: bool
    status: int
    message: str
    objective_bdt: float
    solve_time_seconds: float
    actions: tuple[ActionRequest, ...]


def solve_deterministic_milp(
    init_state: SimState,
    critical_load_kw: np.ndarray,
    noncritical_load_kw: np.ndarray,
    grid_available: np.ndarray,
    params: SimParams,
    include_terminal_soc: bool = True,
    terminal_soc_value_bdt_per_kwh: float | None = None,
    time_limit_seconds: float = 10.0,
) -> MILPSolveResult:
    """Solve a deterministic finite-horizon MILP matching `simulator.step()` physics exactly.

    Reusable for both P4 (full-episode oracle) and P2 (rolling-horizon deterministic MPC).
    """
    t0 = time.perf_counter()
    horizon = len(critical_load_kw)
    if horizon == 0:
        return MILPSolveResult(True, 0, "Empty horizon", 0.0, 0.0, ())

    dt = params.dt_hours

    # Variable layout: 11 variables per step t in 0..H-1, plus 2 terminal SOC slack variables
    # Per step offset:
    #   0: p_grid       (cont >= 0)
    #   1: p_gen        (cont >= 0)
    #   2: p_ch         (cont >= 0)
    #   3: p_dis        (cont >= 0)
    #   4: soc_next     (cont in [soc_min, soc_max])
    #   5: u_crit       (cont in [0, crit_load])
    #   6: u_nc         (cont in [0, nc_load])
    #   7: curt         (cont >= 0)
    #   8: g_on         (binary)
    #   9: g_start      (binary)
    #  10: b_ch_mode    (binary: 1 allows charging, 0 allows discharging)
    n_per_step = 11
    n_term = 2  # idx_shortfall, idx_surplus
    n_vars = horizon * n_per_step + n_term
    idx_short = horizon * n_per_step
    idx_surp = horizon * n_per_step + 1

    def vid(t: int, offset: int) -> int:
        return t * n_per_step + offset

    c = np.zeros(n_vars, dtype=np.float64)
    lb = np.zeros(n_vars, dtype=np.float64)
    ub = np.full(n_vars, np.inf, dtype=np.float64)
    integrality = np.zeros(n_vars, dtype=np.int8)

    diesel_bdt_per_kwh = params.gen_fuel_litres_per_kwh * params.diesel_price_bdt_per_litre
    diesel_idle_bdt_per_step = (
        dt * params.gen_fuel_idle_litres_per_hour * params.diesel_price_bdt_per_litre
    )
    deg_ch_coeff = (
        params.degradation_cost_bdt_per_kwh * dt
        if params.throughput_definition == "charge_plus_discharge"
        else 0.0
    )
    deg_dis_coeff = params.degradation_cost_bdt_per_kwh * dt

    for t in range(horizon):
        # Bounds
        ub[vid(t, 0)] = params.grid_import_limit_kw if bool(grid_available[t]) else 0.0
        ub[vid(t, 1)] = params.gen_rated_power_kw
        ub[vid(t, 2)] = params.inverter_power_kw
        ub[vid(t, 3)] = params.inverter_power_kw
        lb[vid(t, 4)] = params.soc_min_kwh
        ub[vid(t, 4)] = params.soc_max_kwh
        ub[vid(t, 5)] = max(0.0, float(critical_load_kw[t]))
        ub[vid(t, 6)] = max(0.0, float(noncritical_load_kw[t]))
        ub[vid(t, 7)] = (
            params.grid_import_limit_kw + params.gen_rated_power_kw + params.inverter_power_kw
        )
        ub[vid(t, 8)] = 1.0
        ub[vid(t, 9)] = 1.0
        ub[vid(t, 10)] = 1.0
        integrality[vid(t, 8)] = 1
        integrality[vid(t, 9)] = 1
        integrality[vid(t, 10)] = 1

        # Objective coefficients (exact match to simulator.py)
        c[vid(t, 0)] = dt * params.grid_tariff_bdt_per_kwh
        c[vid(t, 1)] = dt * diesel_bdt_per_kwh
        c[vid(t, 2)] = deg_ch_coeff
        c[vid(t, 3)] = deg_dis_coeff
        c[vid(t, 5)] = dt * params.crit_unserved_penalty_bdt_per_kwh
        c[vid(t, 6)] = dt * params.noncrit_unserved_penalty_bdt_per_kwh
        c[vid(t, 8)] = diesel_idle_bdt_per_step
        c[vid(t, 9)] = params.gen_start_cost_bdt

    use_value_to_go = include_terminal_soc and (terminal_soc_value_bdt_per_kwh is not None)
    if use_value_to_go:
        c[vid(horizon - 1, 4)] += -float(terminal_soc_value_bdt_per_kwh)
        ub[idx_short] = 0.0
        ub[idx_surp] = 0.0
    elif include_terminal_soc and params.terminal_soc_rule == "tariff_valuation":
        c[idx_short] = params.grid_tariff_bdt_per_kwh / params.eta_ch
        c[idx_surp] = -params.grid_tariff_bdt_per_kwh * params.eta_dis
    else:
        ub[idx_short] = 0.0
        ub[idx_surp] = 0.0

    # Assemble linear constraints
    rows_a: list[list[tuple[int, float]]] = []
    rows_lb: list[float] = []
    rows_ub: list[float] = []

    def add_row(terms: list[tuple[int, float]], low: float, high: float) -> None:
        rows_a.append(terms)
        rows_lb.append(low)
        rows_ub.append(high)

    # Initial generator min-on-time carryover
    if init_state.gen_on and init_state.gen_hours_on < params.gen_min_on_time_hours:
        rem_min = params.gen_min_on_time_hours - init_state.gen_hours_on
        for k in range(min(horizon, rem_min)):
            lb[vid(k, 8)] = 1.0

    for t in range(horizon):
        tot_load = max(0.0, float(critical_load_kw[t])) + max(0.0, float(noncritical_load_kw[t]))

        # 1. Power balance: p_grid + p_gen + p_dis - p_ch + u_crit + u_nc - curt == tot_load
        add_row(
            [
                (vid(t, 0), 1.0),
                (vid(t, 1), 1.0),
                (vid(t, 3), 1.0),
                (vid(t, 2), -1.0),
                (vid(t, 5), 1.0),
                (vid(t, 6), 1.0),
                (vid(t, 7), -1.0),
            ],
            tot_load,
            tot_load,
        )

        # 2. SOC dynamics: soc[t+1] - soc[t] - dt*eta_ch*p_ch + (dt/eta_dis)*p_dis == 0
        if t == 0:
            add_row(
                [
                    (vid(0, 4), 1.0),
                    (vid(0, 2), -dt * params.eta_ch),
                    (vid(0, 3), dt / params.eta_dis),
                ],
                init_state.soc_kwh,
                init_state.soc_kwh,
            )
        else:
            add_row(
                [
                    (vid(t, 4), 1.0),
                    (vid(t - 1, 4), -1.0),
                    (vid(t, 2), -dt * params.eta_ch),
                    (vid(t, 3), dt / params.eta_dis),
                ],
                0.0,
                0.0,
            )

        # 3. Generator capacity: p_gen - gen_rated * g_on <= 0
        add_row([(vid(t, 1), 1.0), (vid(t, 8), -params.gen_rated_power_kw)], -np.inf, 0.0)

        # 4. Generator startup: g_start[t] - g_on[t] + g_on[t-1] >= 0
        if t == 0:
            init_g = 1.0 if init_state.gen_on else 0.0
            add_row([(vid(0, 9), 1.0), (vid(0, 8), -1.0)], -init_g, np.inf)
        else:
            add_row([(vid(t, 9), 1.0), (vid(t, 8), -1.0), (vid(t - 1, 8), 1.0)], 0.0, np.inf)

        # 5. Generator minimum on-time: if g_start[t]==1 then g_on[k]==1 for k in t+1..t+L-1
        if params.gen_min_on_time_hours > 1:
            for k in range(t + 1, min(horizon, t + params.gen_min_on_time_hours)):
                add_row([(vid(k, 8), 1.0), (vid(t, 9), -1.0)], 0.0, np.inf)

        # 6. Battery mutual exclusion
        add_row([(vid(t, 2), 1.0), (vid(t, 10), -params.inverter_power_kw)], -np.inf, 0.0)
        add_row(
            [(vid(t, 3), 1.0), (vid(t, 10), params.inverter_power_kw)],
            -np.inf,
            params.inverter_power_kw,
        )

        # 7. Net bus supply non-negative (cannot charge more than grid + gen)
        add_row([(vid(t, 2), 1.0), (vid(t, 0), -1.0), (vid(t, 1), -1.0)], -np.inf, 0.0)

        # 8. Optional prohibition on generator-to-battery charging
        if not params.allow_gen_battery_charging:
            add_row([(vid(t, 2), 1.0), (vid(t, 0), -1.0)], -np.inf, 0.0)

    # 9. Terminal SOC balance: soc[H-1] + shortfall - surplus == initial_soc_kwh
    if (
        not use_value_to_go
        and include_terminal_soc
        and params.terminal_soc_rule == "tariff_valuation"
    ):
        add_row(
            [(vid(horizon - 1, 4), 1.0), (idx_short, 1.0), (idx_surp, -1.0)],
            params.initial_soc_kwh,
            params.initial_soc_kwh,
        )

    a_mat = lil_matrix((len(rows_a), n_vars), dtype=np.float64)
    for r_idx, terms in enumerate(rows_a):
        for col_idx, val in terms:
            a_mat[r_idx, col_idx] = val

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(a_mat.tocsc(), np.array(rows_lb), np.array(rows_ub)),
        options={"time_limit": time_limit_seconds, "mip_rel_gap": 1e-6},
    )
    elapsed = time.perf_counter() - t0

    if not res.success or res.x is None:
        return MILPSolveResult(
            success=False,
            status=int(res.status),
            message=str(res.message),
            objective_bdt=float("nan"),
            solve_time_seconds=elapsed,
            actions=(),
        )

    x = res.x
    actions: list[ActionRequest] = []
    for t in range(horizon):
        g_on = bool(x[vid(t, 8)] > 0.5)
        p_grid = float(max(0.0, x[vid(t, 0)]))
        p_gen = float(max(0.0, x[vid(t, 1)])) if g_on else 0.0
        p_ch = float(max(0.0, x[vid(t, 2)]))
        p_dis = float(max(0.0, x[vid(t, 3)]))
        # Clean numerical dust below 1e-9 on inactive battery direction
        if p_ch < 1e-9:
            p_ch = 0.0
        if p_dis < 1e-9:
            p_dis = 0.0
        actions.append(
            ActionRequest(
                grid_import_kw=p_grid,
                gen_on=g_on,
                gen_power_kw=p_gen,
                batt_charge_kw=p_ch,
                batt_discharge_kw=p_dis,
            )
        )

    return MILPSolveResult(
        success=True,
        status=int(res.status),
        message=str(res.message),
        objective_bdt=float(res.fun),
        solve_time_seconds=elapsed,
        actions=tuple(actions),
    )


def run_p4_oracle(
    scenario: Scenario,
    params: SimParams,
    time_limit_seconds: float = 15.0,
) -> tuple[EpisodeResult, MILPSolveResult]:
    """Run the P4 perfect-information MILP oracle and execute its actions in `simulator.step()`."""
    st0 = initial_state(params)
    solve_res = solve_deterministic_milp(
        init_state=st0,
        critical_load_kw=scenario.critical_load_kw,
        noncritical_load_kw=scenario.noncritical_load_kw,
        grid_available=scenario.grid_available,
        params=params,
        include_terminal_soc=True,
        time_limit_seconds=time_limit_seconds,
    )
    if not solve_res.success:
        raise RuntimeError(
            f"P4 oracle MILP failed on {scenario.scenario_id}: status={solve_res.status}, msg={solve_res.message}"
        )

    state = st0
    records = []
    for t, action in enumerate(solve_res.actions):
        exog = ExogenousStep(
            t=t,
            hour_of_day=int(scenario.hour_of_day[t]),
            critical_load_kw=float(scenario.critical_load_kw[t]),
            noncritical_load_kw=float(scenario.noncritical_load_kw[t]),
            grid_available=bool(scenario.grid_available[t]),
            stress_regime=int(scenario.stress_regime[t]),
            stress_score=float(scenario.stress_score[t]),
        )
        state, rec = step(state, action, exog, params)
        records.append(rec)

    ep = summarize_episode(
        scenario_id=scenario.scenario_id,
        policy_name="P4_oracle",
        records=records,
        final_state=state,
        params=params,
    )
    return ep, solve_res
