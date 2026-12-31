"""P2 (Deterministic Forecast MPC) and P3 (Uncertainty-Aware Stochastic MPC).

Both policies:
  - Use the exact same causal `ForecastModel` and current observation (zero future leakage).
  - Solve a rolling-horizon MILP at every step `t` via SciPy HiGHS.
  - Execute ONLY the first-step action through `simulator.step()`.
  - Log solver runtime, solver failures, and any feasible fallback (P1b) explicitly.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from gridforge.policies.baselines import make_p1b_tuned
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.oracle import solve_deterministic_milp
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
class MPCConfig:
    """Configuration for P2 (deterministic) and P3 (stochastic) rolling-horizon MPC."""

    name: str
    horizon_hours: int = 12
    n_scenarios: int = 6  # used by P3 only
    cvar_weight: float = 0.0  # convex risk weight beta in [0, 1] (P3 only)
    cvar_alpha: float = 0.80  # CVaR confidence level (P3 only)
    terminal_soc_value_bdt_per_kwh: float | None = (
        24.0  # shared backup value-to-go on truncated horizons
    )
    relax_recourse_binaries: bool = True  # exact binaries at k=0, relaxed recourse k>=1
    time_limit_seconds: float = 2.0
    fallback_p1b_threshold: float = 0.30
    policy_seed: int = 1001


@dataclass(frozen=True)
class MPCRunDiagnostics:
    """Solver runtime and reliability metrics for an MPC episode."""

    mean_solve_ms: float
    max_solve_ms: float
    solver_failures: int
    fallback_steps: int


def solve_stochastic_milp_step(
    init_state: SimState,
    crit_scenarios: np.ndarray,  # shape (S, H)
    nc_scenarios: np.ndarray,  # shape (S, H)
    grid_scenarios: np.ndarray,  # shape (S, H), bool
    params: SimParams,
    cvar_weight: float = 0.0,
    cvar_alpha: float = 0.80,
    terminal_soc_value_bdt_per_kwh: float | None = None,
    relax_recourse_binaries: bool = True,
    time_limit_seconds: float = 2.0,
) -> tuple[bool, ActionRequest | None, float]:
    """Solve a 2-stage stochastic rolling-horizon MILP and return `(success, first_action, solve_sec)`.

    First stage (k=0): shared here-and-now action with EXACT binaries (`g_on`, `g_start`, `b_ch_mode`).
    Second stage (k=1..H-1): per-scenario recourse with terminal SOC valuation and optional CVaR term.
    """
    t0 = time.perf_counter()
    n_scen, horizon = crit_scenarios.shape
    dt = params.dt_hours

    # Variables:
    # Stage 0 (shared, 11 vars): 0..10 (same layout as oracle.py)
    # Stage 1..H-1 per scenario s: (H-1)*11 vars + 2 terminal SOC vars (shortfall, surplus)
    # Optional CVaR vars if cvar_weight > 0: eta (1 var) + z_s (S vars) + scenario_cost_s (S vars)
    n_per_step = 11
    n_stage0 = n_per_step
    n_rec_per_scen = max(0, horizon - 1) * n_per_step + 2
    use_cvar = cvar_weight > 0.0 and n_scen > 1
    if use_cvar and not (0.0 < cvar_weight <= 1.0):
        raise ValueError(f"Convex cvar_weight must lie in (0, 1], got {cvar_weight}.")
    exp_weight = (1.0 - cvar_weight) if use_cvar else 1.0
    n_cvar_vars = (1 + 2 * n_scen) if use_cvar else 0
    n_vars = n_stage0 + n_scen * n_rec_per_scen + n_cvar_vars

    def v0(offset: int) -> int:
        return offset

    def vs(s: int, k: int, offset: int) -> int:
        # k in 1..H-1
        return n_stage0 + s * n_rec_per_scen + (k - 1) * n_per_step + offset

    def v_short(s: int) -> int:
        return n_stage0 + s * n_rec_per_scen + max(0, horizon - 1) * n_per_step

    def v_surp(s: int) -> int:
        return v_short(s) + 1

    idx_eta = n_stage0 + n_scen * n_rec_per_scen

    def v_z(s: int) -> int:
        return idx_eta + 1 + s

    def v_scost(s: int) -> int:
        return idx_eta + 1 + n_scen + s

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
    prob = 1.0 / n_scen
    max_curt = params.grid_import_limit_kw + params.gen_rated_power_kw + params.inverter_power_kw

    # --- Stage 0 bounds & costs (exact binaries) ---
    ub[v0(0)] = params.grid_import_limit_kw if bool(grid_scenarios[0, 0]) else 0.0
    ub[v0(1)] = params.gen_rated_power_kw
    ub[v0(2)] = params.inverter_power_kw
    ub[v0(3)] = params.inverter_power_kw
    lb[v0(4)] = params.soc_min_kwh
    ub[v0(4)] = params.soc_max_kwh
    ub[v0(5)] = max(0.0, float(crit_scenarios[0, 0]))
    ub[v0(6)] = max(0.0, float(nc_scenarios[0, 0]))
    ub[v0(7)] = max_curt
    ub[v0(8)] = 1.0
    ub[v0(9)] = 1.0
    ub[v0(10)] = 1.0
    integrality[v0(8)] = 1
    integrality[v0(9)] = 1
    integrality[v0(10)] = 1

    if init_state.gen_on and init_state.gen_hours_on < params.gen_min_on_time_hours:
        lb[v0(8)] = 1.0

    # Stage 0 cost coefficients
    c[v0(0)] = dt * params.grid_tariff_bdt_per_kwh
    c[v0(1)] = dt * diesel_bdt_per_kwh
    c[v0(2)] = deg_ch_coeff
    c[v0(3)] = deg_dis_coeff
    c[v0(5)] = dt * params.crit_unserved_penalty_bdt_per_kwh
    c[v0(6)] = dt * params.noncrit_unserved_penalty_bdt_per_kwh
    c[v0(8)] = diesel_idle_bdt_per_step
    c[v0(9)] = params.gen_start_cost_bdt

    rows_a: list[list[tuple[int, float]]] = []
    rows_lb: list[float] = []
    rows_ub: list[float] = []

    def add_row(terms: list[tuple[int, float]], low: float, high: float) -> None:
        rows_a.append(terms)
        rows_lb.append(low)
        rows_ub.append(high)

    # Stage 0 constraints
    tot0 = max(0.0, float(crit_scenarios[0, 0])) + max(0.0, float(nc_scenarios[0, 0]))
    add_row(
        [
            (v0(0), 1.0),
            (v0(1), 1.0),
            (v0(3), 1.0),
            (v0(2), -1.0),
            (v0(5), 1.0),
            (v0(6), 1.0),
            (v0(7), -1.0),
        ],
        tot0,
        tot0,
    )
    add_row(
        [(v0(4), 1.0), (v0(2), -dt * params.eta_ch), (v0(3), dt / params.eta_dis)],
        init_state.soc_kwh,
        init_state.soc_kwh,
    )
    add_row([(v0(1), 1.0), (v0(8), -params.gen_rated_power_kw)], -np.inf, 0.0)
    init_g = 1.0 if init_state.gen_on else 0.0
    add_row([(v0(9), 1.0), (v0(8), -1.0)], -init_g, np.inf)
    add_row([(v0(2), 1.0), (v0(10), -params.inverter_power_kw)], -np.inf, 0.0)
    add_row([(v0(3), 1.0), (v0(10), params.inverter_power_kw)], -np.inf, params.inverter_power_kw)
    add_row([(v0(2), 1.0), (v0(0), -1.0), (v0(1), -1.0)], -np.inf, 0.0)
    if not params.allow_gen_battery_charging:
        add_row([(v0(2), 1.0), (v0(0), -1.0)], -np.inf, 0.0)

    # --- Recourse stages k=1..H-1 for each scenario s ---
    rec_int = 0 if relax_recourse_binaries else 1
    rem_init_min = (
        max(0, params.gen_min_on_time_hours - init_state.gen_hours_on) if init_state.gen_on else 0
    )

    for s in range(n_scen):
        scen_cost_terms: list[tuple[int, float]] = []

        for k in range(1, horizon):
            ub[vs(s, k, 0)] = params.grid_import_limit_kw if bool(grid_scenarios[s, k]) else 0.0
            ub[vs(s, k, 1)] = params.gen_rated_power_kw
            ub[vs(s, k, 2)] = params.inverter_power_kw
            ub[vs(s, k, 3)] = params.inverter_power_kw
            lb[vs(s, k, 4)] = params.soc_min_kwh
            ub[vs(s, k, 4)] = params.soc_max_kwh
            ub[vs(s, k, 5)] = max(0.0, float(crit_scenarios[s, k]))
            ub[vs(s, k, 6)] = max(0.0, float(nc_scenarios[s, k]))
            ub[vs(s, k, 7)] = max_curt
            ub[vs(s, k, 8)] = 1.0
            ub[vs(s, k, 9)] = 1.0
            ub[vs(s, k, 10)] = 1.0
            integrality[vs(s, k, 8)] = rec_int
            integrality[vs(s, k, 9)] = rec_int
            integrality[vs(s, k, 10)] = rec_int

            if k < rem_init_min:
                lb[vs(s, k, 8)] = 1.0

            step_terms = [
                (vs(s, k, 0), dt * params.grid_tariff_bdt_per_kwh),
                (vs(s, k, 1), dt * diesel_bdt_per_kwh),
                (vs(s, k, 2), deg_ch_coeff),
                (vs(s, k, 3), deg_dis_coeff),
                (vs(s, k, 5), dt * params.crit_unserved_penalty_bdt_per_kwh),
                (vs(s, k, 6), dt * params.noncrit_unserved_penalty_bdt_per_kwh),
                (vs(s, k, 8), diesel_idle_bdt_per_step),
                (vs(s, k, 9), params.gen_start_cost_bdt),
            ]
            for idx_v, coeff in step_terms:
                if coeff != 0.0:
                    c[idx_v] += exp_weight * prob * coeff
                    if use_cvar:
                        scen_cost_terms.append((idx_v, coeff))

            tot_k = max(0.0, float(crit_scenarios[s, k])) + max(0.0, float(nc_scenarios[s, k]))
            add_row(
                [
                    (vs(s, k, 0), 1.0),
                    (vs(s, k, 1), 1.0),
                    (vs(s, k, 3), 1.0),
                    (vs(s, k, 2), -1.0),
                    (vs(s, k, 5), 1.0),
                    (vs(s, k, 6), 1.0),
                    (vs(s, k, 7), -1.0),
                ],
                tot_k,
                tot_k,
            )

            prev_soc_idx = v0(4) if k == 1 else vs(s, k - 1, 4)
            add_row(
                [
                    (vs(s, k, 4), 1.0),
                    (prev_soc_idx, -1.0),
                    (vs(s, k, 2), -dt * params.eta_ch),
                    (vs(s, k, 3), dt / params.eta_dis),
                ],
                0.0,
                0.0,
            )
            add_row([(vs(s, k, 1), 1.0), (vs(s, k, 8), -params.gen_rated_power_kw)], -np.inf, 0.0)

            prev_g_idx = v0(8) if k == 1 else vs(s, k - 1, 8)
            add_row([(vs(s, k, 9), 1.0), (vs(s, k, 8), -1.0), (prev_g_idx, 1.0)], 0.0, np.inf)

            if params.gen_min_on_time_hours > 1:
                # Min on-time from start at k=0
                if k < params.gen_min_on_time_hours:
                    add_row([(vs(s, k, 8), 1.0), (v0(9), -1.0)], 0.0, np.inf)
                # Min on-time from starts at earlier recourse steps
                for k2 in range(k + 1, min(horizon, k + params.gen_min_on_time_hours)):
                    add_row([(vs(s, k2, 8), 1.0), (vs(s, k, 9), -1.0)], 0.0, np.inf)

            add_row([(vs(s, k, 2), 1.0), (vs(s, k, 10), -params.inverter_power_kw)], -np.inf, 0.0)
            add_row(
                [(vs(s, k, 3), 1.0), (vs(s, k, 10), params.inverter_power_kw)],
                -np.inf,
                params.inverter_power_kw,
            )
            add_row([(vs(s, k, 2), 1.0), (vs(s, k, 0), -1.0), (vs(s, k, 1), -1.0)], -np.inf, 0.0)
            if not params.allow_gen_battery_charging:
                add_row([(vs(s, k, 2), 1.0), (vs(s, k, 0), -1.0)], -np.inf, 0.0)

        # Terminal SOC valuation at end of horizon for scenario s
        end_soc_idx = v0(4) if horizon == 1 else vs(s, horizon - 1, 4)
        if terminal_soc_value_bdt_per_kwh is not None:
            vtg_coeff = -float(terminal_soc_value_bdt_per_kwh)
            c[end_soc_idx] += exp_weight * prob * vtg_coeff
            if use_cvar:
                scen_cost_terms.append((end_soc_idx, vtg_coeff))
            ub[v_short(s)] = 0.0
            ub[v_surp(s)] = 0.0
        elif params.terminal_soc_rule == "tariff_valuation":
            short_coeff = params.grid_tariff_bdt_per_kwh / params.eta_ch
            surp_coeff = -params.grid_tariff_bdt_per_kwh * params.eta_dis
            c[v_short(s)] += exp_weight * prob * short_coeff
            c[v_surp(s)] += exp_weight * prob * surp_coeff
            if use_cvar:
                scen_cost_terms.append((v_short(s), short_coeff))
                scen_cost_terms.append((v_surp(s), surp_coeff))
            add_row(
                [(end_soc_idx, 1.0), (v_short(s), 1.0), (v_surp(s), -1.0)],
                params.initial_soc_kwh,
                params.initial_soc_kwh,
            )
        else:
            ub[v_short(s)] = 0.0
            ub[v_surp(s)] = 0.0

        if use_cvar:
            lb[v_scost(s)] = -np.inf
            # scost[s] - sum(recourse costs) == 0
            add_row(
                [(v_scost(s), 1.0), *[(idx_v, -val) for idx_v, val in scen_cost_terms]], 0.0, 0.0
            )
            # z[s] >= scost[s] - eta  =>  z[s] - scost[s] + eta >= 0
            add_row([(v_z(s), 1.0), (v_scost(s), -1.0), (idx_eta, 1.0)], 0.0, np.inf)

    if use_cvar:
        lb[idx_eta] = -np.inf
        c[idx_eta] += cvar_weight
        tail_scale = cvar_weight / ((1.0 - cvar_alpha) * n_scen)
        for s in range(n_scen):
            c[v_z(s)] += tail_scale

    a_mat = lil_matrix((len(rows_a), n_vars), dtype=np.float64)
    for r_idx, terms in enumerate(rows_a):
        for col_idx, val in terms:
            a_mat[r_idx, col_idx] = val

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(a_mat.tocsc(), np.array(rows_lb), np.array(rows_ub)),
        options={"time_limit": time_limit_seconds, "mip_rel_gap": 1e-4},
    )
    elapsed = time.perf_counter() - t0

    if not res.success or res.x is None:
        return False, None, elapsed

    x = res.x
    g_on = bool(x[v0(8)] > 0.5)
    p_grid = float(max(0.0, x[v0(0)]))
    p_gen = float(max(0.0, x[v0(1)])) if g_on else 0.0
    p_ch = float(max(0.0, x[v0(2)]))
    p_dis = float(max(0.0, x[v0(3)]))
    if p_ch < 1e-9:
        p_ch = 0.0
    if p_dis < 1e-9:
        p_dis = 0.0

    action = ActionRequest(
        grid_import_kw=p_grid,
        gen_on=g_on,
        gen_power_kw=p_gen,
        batt_charge_kw=p_ch,
        batt_discharge_kw=p_dis,
    )
    return True, action, elapsed


def run_p2_deterministic_mpc(
    scenario: Scenario,
    forecast_model: ForecastModel,
    params: SimParams,
    cfg: MPCConfig,
) -> tuple[EpisodeResult, MPCRunDiagnostics]:
    """Run P2 (Deterministic Forecast Rolling-Horizon MPC) strictly causally."""
    state = initial_state(params)
    _, fallback_fn = make_p1b_tuned(cfg.fallback_p1b_threshold)
    records = []
    solve_times: list[float] = []
    solver_failures = 0
    fallback_steps = 0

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
        rem_h = min(cfg.horizon_hours, scenario.hours - t)
        crit_f, nc_f, grid_f = forecast_model.point_forecast(
            current_hour_of_day=exog.hour_of_day,
            current_crit_kw=exog.critical_load_kw,
            current_nc_kw=exog.noncritical_load_kw,
            current_grid_up=exog.grid_available,
            current_stress_regime=exog.stress_regime,
            horizon=rem_h,
        )
        term_val = cfg.terminal_soc_value_bdt_per_kwh if (t + rem_h < scenario.hours) else None
        sres = solve_deterministic_milp(
            init_state=state,
            critical_load_kw=crit_f,
            noncritical_load_kw=nc_f,
            grid_available=grid_f,
            params=params,
            include_terminal_soc=True,
            terminal_soc_value_bdt_per_kwh=term_val,
            time_limit_seconds=cfg.time_limit_seconds,
        )
        solve_times.append(sres.solve_time_seconds)

        if sres.success and sres.actions:
            action = sres.actions[0]
        else:
            solver_failures += 1
            fallback_steps += 1
            action = fallback_fn(state, exog, params)

        state, rec = step(state, action, exog, params)
        records.append(rec)

    ep = summarize_episode(
        scenario_id=scenario.scenario_id,
        policy_name=cfg.name,
        records=records,
        final_state=state,
        params=params,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    diag = MPCRunDiagnostics(
        mean_solve_ms=float(np.mean(solve_times) * 1000.0) if solve_times else 0.0,
        max_solve_ms=float(np.max(solve_times) * 1000.0) if solve_times else 0.0,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    return ep, diag


def run_p3_stochastic_mpc(
    scenario: Scenario,
    forecast_model: ForecastModel,
    params: SimParams,
    cfg: MPCConfig,
) -> tuple[EpisodeResult, MPCRunDiagnostics]:
    """Run P3 (Uncertainty-Aware Stochastic Rolling-Horizon MPC) strictly causally."""
    state = initial_state(params)
    _, fallback_fn = make_p1b_tuned(cfg.fallback_p1b_threshold)
    records = []
    solve_times: list[float] = []
    solver_failures = 0
    fallback_steps = 0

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
        rem_h = min(cfg.horizon_hours, scenario.hours - t)
        # Deterministic per-step RNG (depends ONLY on policy_seed and t — zero future leakage!)
        step_rng = np.random.default_rng(cfg.policy_seed + t * 7919)
        crit_s, nc_s, grid_s = forecast_model.sample_scenarios(
            current_hour_of_day=exog.hour_of_day,
            current_crit_kw=exog.critical_load_kw,
            current_nc_kw=exog.noncritical_load_kw,
            current_grid_up=exog.grid_available,
            current_stress_regime=exog.stress_regime,
            horizon=rem_h,
            n_scenarios=cfg.n_scenarios,
            rng=step_rng,
        )
        term_val = cfg.terminal_soc_value_bdt_per_kwh if (t + rem_h < scenario.hours) else None
        ok, action, elapsed = solve_stochastic_milp_step(
            init_state=state,
            crit_scenarios=crit_s,
            nc_scenarios=nc_s,
            grid_scenarios=grid_s,
            params=params,
            cvar_weight=cfg.cvar_weight,
            cvar_alpha=cfg.cvar_alpha,
            terminal_soc_value_bdt_per_kwh=term_val,
            relax_recourse_binaries=cfg.relax_recourse_binaries,
            time_limit_seconds=cfg.time_limit_seconds,
        )
        solve_times.append(elapsed)

        if not ok or action is None:
            solver_failures += 1
            fallback_steps += 1
            action = fallback_fn(state, exog, params)

        state, rec = step(state, action, exog, params)
        records.append(rec)

    ep = summarize_episode(
        scenario_id=scenario.scenario_id,
        policy_name=cfg.name,
        records=records,
        final_state=state,
        params=params,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    diag = MPCRunDiagnostics(
        mean_solve_ms=float(np.mean(solve_times) * 1000.0) if solve_times else 0.0,
        max_solve_ms=float(np.max(solve_times) * 1000.0) if solve_times else 0.0,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    return ep, diag


def run_p3_hybrid_mpc(
    scenario: Scenario,
    forecast_model: ForecastModel,
    params: SimParams,
    cfg: MPCConfig,
    *,
    high_stress_fallback: bool = True,
    soc_guard_fraction: float = 0.35,
) -> tuple[EpisodeResult, MPCRunDiagnostics]:
    """Run strictly causal tail-guarded Hybrid MPC (P3 + P1b guard).

    Uses ONLY current-step observable state (`exog.stress_regime`, `state.soc_kwh`):
    whenever grid stress is severe (`stress_regime >= 2`) or battery SOC is at/below
    `soc_guard_fraction`, execute the `P1b` rule directly to prevent excessive
    generator restart cycling under unexpected tail outages; otherwise solve P3 MPC.
    """
    state = initial_state(params)
    _, fallback_fn = make_p1b_tuned(cfg.fallback_p1b_threshold)
    records = []
    solve_times: list[float] = []
    solver_failures = 0
    fallback_steps = 0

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
        soc_frac = state.soc_kwh / params.batt_capacity_kwh
        guard_triggered = (high_stress_fallback and exog.stress_regime >= 2) or (
            soc_frac <= soc_guard_fraction
        )
        if guard_triggered:
            fallback_steps += 1
            action = fallback_fn(state, exog, params)
            solve_times.append(0.0)
        else:
            rem_h = min(cfg.horizon_hours, scenario.hours - t)
            step_rng = np.random.default_rng(cfg.policy_seed + t * 7919)
            crit_s, nc_s, grid_s = forecast_model.sample_scenarios(
                current_hour_of_day=exog.hour_of_day,
                current_crit_kw=exog.critical_load_kw,
                current_nc_kw=exog.noncritical_load_kw,
                current_grid_up=exog.grid_available,
                current_stress_regime=exog.stress_regime,
                horizon=rem_h,
                n_scenarios=cfg.n_scenarios,
                rng=step_rng,
            )
            term_val = cfg.terminal_soc_value_bdt_per_kwh if (t + rem_h < scenario.hours) else None
            ok, action_opt, elapsed = solve_stochastic_milp_step(
                init_state=state,
                crit_scenarios=crit_s,
                nc_scenarios=nc_s,
                grid_scenarios=grid_s,
                params=params,
                cvar_weight=cfg.cvar_weight,
                cvar_alpha=cfg.cvar_alpha,
                terminal_soc_value_bdt_per_kwh=term_val,
                relax_recourse_binaries=cfg.relax_recourse_binaries,
                time_limit_seconds=cfg.time_limit_seconds,
            )
            solve_times.append(elapsed)
            if not ok or action_opt is None:
                solver_failures += 1
                fallback_steps += 1
                action = fallback_fn(state, exog, params)
            else:
                action = action_opt

        state, rec = step(state, action, exog, params)
        records.append(rec)

    ep = summarize_episode(
        scenario_id=scenario.scenario_id,
        policy_name=cfg.name,
        records=records,
        final_state=state,
        params=params,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    diag = MPCRunDiagnostics(
        mean_solve_ms=float(np.mean(solve_times) * 1000.0) if solve_times else 0.0,
        max_solve_ms=float(np.max(solve_times) * 1000.0) if solve_times else 0.0,
        solver_failures=solver_failures,
        fallback_steps=fallback_steps,
    )
    return ep, diag
