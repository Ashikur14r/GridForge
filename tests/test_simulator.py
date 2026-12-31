"""Phase 3 tests: physical simulator invariants, edge cases, and property checks."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from gridforge.config import load_yaml_config
from gridforge.simulation.simulator import (
    ActionRequest,
    ExogenousStep,
    InfeasibleActionError,
    SimParams,
    SimState,
    compute_terminal_soc_adjustment,
    initial_state,
    max_charge_power_kw,
    max_discharge_power_kw,
    step,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _default_params() -> SimParams:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    return SimParams.from_configs(base_cfg, exp_cfg)


def _exog(grid_up: bool = True, crit: float = 1.2, nc: float = 1.8) -> ExogenousStep:
    return ExogenousStep(
        t=0,
        hour_of_day=14,
        critical_load_kw=crit,
        noncritical_load_kw=nc,
        grid_available=grid_up,
        stress_regime=0 if grid_up else 2,
        stress_score=0.0 if grid_up else 1.0,
    )


def test_infeasible_actions_fail_loudly() -> None:
    """Every physical violation must raise InfeasibleActionError, never clip silently."""
    params = _default_params()
    st = initial_state(params)  # 8.4 kWh (70% of 12 kWh)

    # 1. Grid import when grid is down
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(2.0, False, 0.0, 0.0, 0.0), _exog(grid_up=False), params)

    # 2. Grid import exceeding limit
    with pytest.raises(InfeasibleActionError):
        step(
            st,
            ActionRequest(params.grid_import_limit_kw + 1.0, False, 0.0, 0.0, 0.0),
            _exog(True),
            params,
        )

    # 3. Simultaneous charge and discharge
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(3.0, False, 0.0, 1.0, 1.0), _exog(True), params)

    # 4. Inverter power exceeded
    with pytest.raises(InfeasibleActionError):
        step(
            st,
            ActionRequest(8.0, False, 0.0, params.inverter_power_kw + 0.5, 0.0),
            _exog(True),
            params,
        )

    # 5. SOC upper bound exceeded (8.4 + 4.0*0.95 = 12.2 > 10.8 kWh)
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(7.0, False, 0.0, 4.0, 0.0), _exog(True), params)

    # 6. SOC lower bound exceeded (near floor 2.4 kWh, discharging 1.0 kW)
    st_low = SimState(t=0, soc_kwh=params.soc_min_kwh + 0.1, gen_on=False, gen_hours_on=0)
    with pytest.raises(InfeasibleActionError):
        step(st_low, ActionRequest(0.0, False, 0.0, 0.0, 1.0), _exog(False), params)

    # 7. Generator power > 0 while gen_on=False
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(0.0, False, 2.0, 0.0, 0.0), _exog(False), params)

    # 8. Generator exceeds rated power
    with pytest.raises(InfeasibleActionError):
        step(
            st,
            ActionRequest(0.0, True, params.gen_rated_power_kw + 0.5, 0.0, 0.0),
            _exog(False),
            params,
        )

    # 9. Minimum on-time violation (tested with min_on_time_hours=2)
    params_min2 = replace(params, gen_min_on_time_hours=2)
    st_gen1 = SimState(t=1, soc_kwh=params.initial_soc_kwh, gen_on=True, gen_hours_on=1)
    with pytest.raises(InfeasibleActionError):
        step(st_gen1, ActionRequest(3.0, False, 0.0, 0.0, 0.0), _exog(True), params_min2)

    # 10. Charging battery without sufficient grid+gen supply
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(0.5, False, 0.0, 2.0, 0.0), _exog(True), params)

    # 11. Generator charging battery when disabled in config
    params_nogench = replace(params, allow_gen_battery_charging=False)
    with pytest.raises(InfeasibleActionError):
        step(st, ActionRequest(0.0, True, 4.0, 1.0, 0.0), _exog(False), params_nogench)


def test_battery_efficiency_and_explicit_losses() -> None:
    """Verify exact SOC update equations and explicit efficiency loss tracking."""
    params = _default_params()
    st = SimState(t=0, soc_kwh=6.0, gen_on=False, gen_hours_on=0)

    # Charging 2 kW for 1 hour at eta_ch=0.95 -> +1.90 kWh SOC, 0.10 kWh loss
    st_ch, rec_ch = step(
        st, ActionRequest(5.0, False, 0.0, 2.0, 0.0), _exog(True, 1.2, 1.8), params
    )
    assert np.isclose(st_ch.soc_kwh, 6.0 + 2.0 * params.eta_ch)
    assert np.isclose(rec_ch.batt_loss_kwh, 2.0 * (1.0 - params.eta_ch))
    assert abs(rec_ch.energy_balance_residual_kw) < 1e-9

    # Discharging 2 kW for 1 hour at eta_dis=0.95 -> -(2/0.95) kWh SOC
    st_dis, rec_dis = step(
        st, ActionRequest(0.0, False, 0.0, 0.0, 2.0), _exog(False, 1.2, 0.8), params
    )
    assert np.isclose(st_dis.soc_kwh, 6.0 - 2.0 / params.eta_dis)
    assert np.isclose(rec_dis.batt_loss_kwh, 2.0 * (1.0 / params.eta_dis - 1.0))
    assert abs(rec_dis.energy_balance_residual_kw) < 1e-9


def test_critical_load_priority_and_curtailment() -> None:
    """Critical load must be served first during shortfall; surplus is explicitly curtailed."""
    params = _default_params()
    st = SimState(t=0, soc_kwh=params.soc_min_kwh, gen_on=False, gen_hours_on=0)

    # Shortfall case: total load = 6.0 kW (1.5 crit + 4.5 nc), only 5.0 kW gen available
    _, rec_short = step(st, ActionRequest(0.0, True, 5.0, 0.0, 0.0), _exog(False, 1.5, 4.5), params)
    assert np.isclose(rec_short.served_crit_kw, 1.5)
    assert np.isclose(rec_short.unserved_crit_kwh, 0.0)
    assert np.isclose(rec_short.served_nc_kw, 3.5)
    assert np.isclose(rec_short.unserved_nc_kwh, 1.0)
    assert np.isclose(rec_short.curtailed_kw, 0.0)

    # Severe shortfall: only 1.0 kW supplied vs 1.5 kW critical + 2.0 kW non-critical
    _, rec_sev = step(st, ActionRequest(0.0, True, 1.0, 0.0, 0.0), _exog(False, 1.5, 2.0), params)
    assert np.isclose(rec_sev.served_crit_kw, 1.0)
    assert np.isclose(rec_sev.unserved_crit_kwh, 0.5)
    assert np.isclose(rec_sev.served_nc_kw, 0.0)
    assert np.isclose(rec_sev.unserved_nc_kwh, 2.0)

    # Surplus curtailment case: 4.0 kW supplied vs 2.0 kW total load -> 2.0 kW curtailed
    _, rec_curt = step(st, ActionRequest(0.0, True, 4.0, 0.0, 0.0), _exog(False, 1.0, 1.0), params)
    assert np.isclose(rec_curt.curtailed_kw, 2.0)
    assert abs(rec_curt.energy_balance_residual_kw) < 1e-9


def test_terminal_soc_valuation() -> None:
    """Shortfall below initial SOC adds recharge cost; surplus credits discharge value."""
    params = _default_params()
    assert compute_terminal_soc_adjustment(params.initial_soc_kwh, params) == 0.0
    shortfall_cost = compute_terminal_soc_adjustment(params.initial_soc_kwh - 2.0, params)
    surplus_credit = compute_terminal_soc_adjustment(params.initial_soc_kwh + 2.0, params)
    assert shortfall_cost > 0.0
    assert surplus_credit < 0.0
    assert (
        compute_terminal_soc_adjustment(
            params.soc_min_kwh, replace(params, terminal_soc_rule="none")
        )
        == 0.0
    )


def test_willans_line_idle_fuel_and_zero_phantom_idling() -> None:
    """Verify Willans-line fuel curve: idle intercept when ON, 0 when OFF, rated sum at 5 kW."""
    params = _default_params()
    st = initial_state(params)

    # OFF -> 0 L fuel
    _, rec_off = step(st, ActionRequest(3.0, False, 0.0, 0.0, 0.0), _exog(True, 1.2, 1.8), params)
    assert rec_off.fuel_litres == 0.0

    # ON at 0 kW -> burns idle intercept (0.35 L/h * dt)
    _, rec_idle = step(st, ActionRequest(3.0, True, 0.0, 0.0, 0.0), _exog(True, 1.2, 1.8), params)
    expected_idle = params.gen_fuel_idle_litres_per_hour * params.dt_hours
    assert np.isclose(rec_idle.fuel_litres, expected_idle)
    assert np.isclose(rec_idle.diesel_cost_bdt, expected_idle * params.diesel_price_bdt_per_litre)

    # ON at rated 5 kW -> 0.35 + 0.28 * 5.0 = 1.75 L
    _, rec_full = step(st, ActionRequest(0.0, True, 5.0, 0.0, 0.0), _exog(False, 1.2, 3.8), params)
    expected_full = (
        params.gen_fuel_idle_litres_per_hour + 5.0 * params.gen_fuel_litres_per_kwh
    ) * params.dt_hours
    assert np.isclose(rec_full.fuel_litres, expected_full)


def test_property_energy_balance_and_bounds_across_random_trajectories() -> None:
    """Across 50 random feasible 72h episodes, all invariants hold at every step."""
    params = _default_params()
    rng = np.random.default_rng(2026)

    for _ in range(50):
        st = initial_state(params)
        for t in range(72):
            grid_up = bool(rng.random() > 0.25)
            crit = float(rng.uniform(0.3, 1.8))
            nc = float(rng.uniform(0.2, 4.2))
            total = crit + nc
            exog = ExogenousStep(t, t % 24, crit, nc, grid_up, 0 if grid_up else 2, 0.0)
            must_keep_gen_on = st.gen_on and st.gen_hours_on < params.gen_min_on_time_hours

            if grid_up:
                p_ch_max = max_charge_power_kw(st.soc_kwh, params)
                p_ch = float(
                    rng.uniform(0.0, min(p_ch_max, max(0.0, params.grid_import_limit_kw - total)))
                )
                p_grid = min(params.grid_import_limit_kw, total + p_ch)
                p_ch = min(p_ch, p_grid)
                act = ActionRequest(p_grid, must_keep_gen_on, 0.0, p_ch, 0.0)
            else:
                if not must_keep_gen_on and rng.random() < 0.5:
                    p_dis = min(total, max_discharge_power_kw(st.soc_kwh, params))
                    act = ActionRequest(0.0, False, 0.0, 0.0, p_dis)
                else:
                    p_gen = min(params.gen_rated_power_kw, total)
                    act = ActionRequest(0.0, True, p_gen, 0.0, 0.0)

            st, rec = step(st, act, exog, params)
            assert params.soc_min_kwh - 1e-9 <= st.soc_kwh <= params.soc_max_kwh + 1e-9
            assert rec.unserved_crit_kwh >= 0.0
            assert rec.unserved_nc_kwh >= 0.0
            assert rec.curtailed_kw >= 0.0
            assert abs(rec.energy_balance_residual_kw) < 1e-9
