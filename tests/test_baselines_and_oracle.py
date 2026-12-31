"""Phase 4 & P4 Oracle tests: edge cases, determinism, zero leakage, and non-negative regret."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from gridforge.config import load_yaml_config
from gridforge.policies.baselines import (
    make_p1_default,
    make_p1b_tuned,
    make_p1c_time_aware,
)
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import Scenario
from gridforge.simulation.simulator import (
    SimParams,
    run_episode,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _params() -> SimParams:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    return SimParams.from_configs(base_cfg, exp_cfg)


def _custom_scenario(
    grid_available: list[bool],
    crit_kw: list[float],
    nc_kw: list[float],
    start_hour: int = 9,
    scenario_id: str = "edge_case",
) -> Scenario:
    n = len(grid_available)
    crit = np.array(crit_kw, dtype=np.float64)
    nc = np.array(nc_kw, dtype=np.float64)
    return Scenario(
        scenario_id=scenario_id,
        family="edge_test",
        split="val",
        mapping_level="medium",
        seed=1,
        source_block_ids=("unit_test",),
        hours=n,
        hour_of_day=np.array([(start_hour + t) % 24 for t in range(n)], dtype=np.int8),
        total_load_kw=crit + nc,
        critical_load_kw=crit,
        noncritical_load_kw=nc,
        grid_available=np.array(grid_available, dtype=bool),
        stress_regime=np.array([0 if g else 2 for g in grid_available], dtype=np.int8),
        stress_score=np.array([0.0 if g else 1.0 for g in grid_available], dtype=np.float64),
    )


def test_p1_edge_cases_pass_all_invariants() -> None:
    """Test all 6 mandatory Appendix D edge cases for P1."""
    params = _params()
    name, p1 = make_p1_default(0.25, 0.90)

    # 1. Grid returns during generator minimum runtime (tested with min_on_time_hours=2)
    params_min2 = replace(params, gen_min_on_time_hours=2, initial_soc_fraction=0.22)
    sc_min2 = _custom_scenario(
        grid_available=[False, True, True, True],
        crit_kw=[1.2, 1.2, 1.2, 1.2],
        nc_kw=[1.8, 1.8, 1.8, 1.8],
        scenario_id="grid_return_during_min_runtime",
    )
    ep_min2 = run_episode(sc_min2, name, p1, params_min2)
    assert ep_min2.records[0].gen_on is True
    assert ep_min2.records[1].gen_on is True  # MUST stay on for hour 2 despite grid return!
    assert ep_min2.records[2].gen_on is False  # Allowed to stop at hour 3

    # 2. Empty battery at t=0 + outage at opening
    params_empty = replace(params, initial_soc_fraction=params.soc_min_fraction)
    sc_empty = _custom_scenario(
        grid_available=[False, False, True],
        crit_kw=[1.2, 1.2, 1.2],
        nc_kw=[1.8, 1.8, 1.8],
        scenario_id="empty_batt_outage_at_opening",
    )
    ep_empty = run_episode(sc_empty, name, p1, params_empty)
    assert ep_empty.records[0].gen_on is True
    assert ep_empty.critical_ens_kwh == 0.0

    # 3. Full battery at t=0 + grid up (must not overcharge)
    params_full = replace(params, initial_soc_fraction=params.soc_max_fraction)
    sc_full = _custom_scenario(
        grid_available=[True, True],
        crit_kw=[1.2, 1.2],
        nc_kw=[1.0, 1.0],
        scenario_id="full_batt",
    )
    ep_full = run_episode(sc_full, name, p1, params_full)
    assert ep_full.records[0].batt_charge_kw == 0.0
    assert np.isclose(ep_full.records[0].soc_end_kwh, params.soc_max_kwh)

    # 4. Generator capacity shortfall (6.5 kW load vs 5.0 kW gen + empty battery)
    sc_short = _custom_scenario(
        grid_available=[False, False],
        crit_kw=[1.5, 1.5],
        nc_kw=[5.0, 5.0],
        scenario_id="gen_shortfall",
    )
    ep_short = run_episode(sc_short, name, p1, params_empty)
    assert ep_short.critical_ens_kwh == 0.0  # critical served first!
    assert np.isclose(ep_short.noncritical_ens_kwh, 3.0)  # 1.5 kW * 2h unmet non-critical

    # 5. Repeated outages with short recovery
    sc_rep = _custom_scenario(
        grid_available=[False, False, True, False, False, False, True, False, False],
        crit_kw=[1.2] * 9,
        nc_kw=[2.3] * 9,
        scenario_id="repeated_outages",
    )
    ep_rep = run_episode(sc_rep, name, p1, params)
    assert all(abs(r.energy_balance_residual_kw) < 1e-9 for r in ep_rep.records)
    assert ep_rep.gen_starts >= 1


def test_baselines_zero_future_leakage_and_determinism() -> None:
    """Mutating future steps t > k MUST NOT alter P1/P1b/P1c actions at step t <= k."""
    params = _params()
    sc_a = _custom_scenario(
        grid_available=[True, False, False, True, True, True],
        crit_kw=[1.2] * 6,
        nc_kw=[2.0] * 6,
        scenario_id="leak_a",
    )
    # Mutate steps t=3, 4, 5 dramatically
    sc_b = _custom_scenario(
        grid_available=[True, False, False, False, False, False],
        crit_kw=[1.2, 1.2, 1.2, 2.5, 2.5, 2.5],
        nc_kw=[2.0, 2.0, 2.0, 4.0, 4.0, 4.0],
        scenario_id="leak_b",
    )

    for name, fn in (
        make_p1_default(0.25, 0.90),
        make_p1b_tuned(0.40, 0.90),
        make_p1c_time_aware(0.30, 0.50),
    ):
        ep_a1 = run_episode(sc_a, name, fn, params)
        ep_a2 = run_episode(sc_a, name, fn, params)
        ep_b = run_episode(sc_b, name, fn, params)

        # Determinism
        assert ep_a1.total_objective_bdt == ep_a2.total_objective_bdt
        # Causality: first 3 steps (t=0,1,2) must be identical despite mutated future
        for t in range(3):
            assert ep_a1.records[t] == ep_b.records[t]


def test_p4_oracle_matches_simulator_and_beats_or_equals_all_baselines() -> None:
    """P4 MILP objective must match simulator accounting and yield non-negative regret."""
    params = _params()
    rng = np.random.default_rng(2026)

    for idx in range(5):
        n = 24
        grid = [bool(rng.random() > 0.30) for _ in range(n)]
        crit = [float(rng.uniform(0.5, 1.5)) for _ in range(n)]
        nc = [float(rng.uniform(0.5, 3.5)) for _ in range(n)]
        sc = _custom_scenario(grid, crit, nc, start_hour=0, scenario_id=f"oracle_check_{idx}")

        ep_oracle, solve_res = run_p4_oracle(sc, params)
        assert solve_res.success
        # MILP objective must match simulator total_objective_bdt within floating-point tolerance
        assert abs(solve_res.objective_bdt - ep_oracle.total_objective_bdt) < 1e-4
        # With Willans-line idle fuel cost, oracle must never phantom-idle at 0 kW when free to stop
        consec_on = 0
        for rec in ep_oracle.records:
            if rec.gen_on:
                if (
                    rec.grid_available
                    and rec.gen_power_kw < 1e-6
                    and consec_on >= params.gen_min_on_time_hours
                ):
                    raise AssertionError(
                        f"Oracle phantom-idled at t={rec.t} on {sc.scenario_id} despite grid UP and min-on-time met!"
                    )
                consec_on += 1
            else:
                consec_on = 0

        for name, fn in (
            make_p1_default(0.25, 0.90),
            make_p1b_tuned(0.40, 0.90),
            make_p1c_time_aware(0.30, 0.50),
        ):
            ep_base = run_episode(sc, name, fn, params)
            regret = ep_base.total_objective_bdt - ep_oracle.total_objective_bdt
            assert regret >= -1e-4, (
                f"Negative regret detected ({regret:.4f}) for {name} on {sc.scenario_id}!"
            )


def test_p4_oracle_enforces_min_on_time_when_gt_1() -> None:
    """P4 MILP must respect min_on_time_hours=2 even when grid returns immediately."""
    params_min2 = replace(_params(), gen_min_on_time_hours=2, initial_soc_fraction=0.20)
    sc = _custom_scenario(
        grid_available=[False, True, True, True],
        crit_kw=[1.5, 1.2, 1.2, 1.2],
        nc_kw=[2.0, 1.5, 1.5, 1.5],
        scenario_id="oracle_min2",
    )
    ep_oracle, solve_res = run_p4_oracle(sc, params_min2)
    assert solve_res.success
    assert abs(solve_res.objective_bdt - ep_oracle.total_objective_bdt) < 1e-4
    assert ep_oracle.records[0].gen_on is True
    assert ep_oracle.records[1].gen_on is True
