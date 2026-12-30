"""Phase 5 & 6 Validation Benchmark: P1, P1b, P1c, P2, P3, P3_CVaR, and P4 Oracle.

Runs strictly on VALIDATION scenarios (never touches held-out test split!) to verify
feasibility, solver runtime, non-negative regret, and relative policy behavior.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from gridforge.config import load_yaml_config
from gridforge.features.stress import build_stress_dataset
from gridforge.policies.baselines import (
    make_p1_default,
    make_p1b_tuned,
    make_p1c_time_aware,
)
from gridforge.policies.forecast import ForecastModel
from gridforge.policies.mpc import (
    MPCConfig,
    run_p2_deterministic_mpc,
    run_p3_stochastic_mpc,
)
from gridforge.policies.oracle import run_p4_oracle
from gridforge.scenarios.generator import (
    extract_contiguous_blocks,
    generate_scenario_suite,
)
from gridforge.simulation.simulator import SimParams, run_episode

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    base_cfg = load_yaml_config(REPO_ROOT / "configs" / "base_case.yaml")
    stress_cfg = load_yaml_config(REPO_ROOT / "configs" / "stress_scenarios.yaml")
    exp_cfg = load_yaml_config(REPO_ROOT / "configs" / "experiment.yaml")
    params = SimParams.from_configs(base_cfg, exp_cfg)
    fmodel = ForecastModel.from_configs(base_cfg, stress_cfg, mapping_level="medium")

    stress_df, _ = build_stress_dataset(
        audited_csv_path=REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
    )
    val_blocks = extract_contiguous_blocks(stress_df, split="val", block_length_hours=24)
    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]

    # 3 scenarios per family = 27 validation 72h episodes (quick runtime + behavior check)
    val_scenarios = generate_scenario_suite(
        blocks=val_blocks,
        families=families,
        split="val",
        mapping_level="medium",
        base_seed=int(exp_cfg["seeds"]["development_seed"]["value"]),
        scenarios_per_family=3,
        episode_length_hours=int(exp_cfg["evaluation"]["episode_length_hours"]["value"]),
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )

    p1b_thresh = float(base_cfg["policies_provisional"]["p1b_gen_start_soc_fraction"]["value"])
    p2_cfg = MPCConfig(name="P2_det_mpc", horizon_hours=12)
    p3_cfg = MPCConfig(name="P3_stoch_mpc", horizon_hours=12, n_scenarios=8, cvar_weight=0.0)
    p3c_cfg = MPCConfig(name="P3_cvar_mpc", horizon_hours=12, n_scenarios=8, cvar_weight=0.25)

    results: dict[str, list] = {
        "P1_fixed_25": [],
        "P1b_tuned_35": [],
        "P1c_time_aware": [],
        "P2_det_mpc": [],
        "P3_stoch_mpc": [],
        "P3_cvar_mpc": [],
        "P4_oracle": [],
    }
    solve_ms: dict[str, list[float]] = {"P2_det_mpc": [], "P3_stoch_mpc": [], "P3_cvar_mpc": []}
    failures: dict[str, int] = {"P2_det_mpc": 0, "P3_stoch_mpc": 0, "P3_cvar_mpc": 0}

    n1, f1 = make_p1_default(0.25, 0.90)
    n1b, f1b = make_p1b_tuned(p1b_thresh, 0.90)
    n1c, f1c = make_p1c_time_aware(0.30, 0.50)

    for sc in val_scenarios:
        results["P1_fixed_25"].append(run_episode(sc, n1, f1, params))
        results["P1b_tuned_35"].append(run_episode(sc, n1b, f1b, params))
        results["P1c_time_aware"].append(run_episode(sc, n1c, f1c, params))

        ep2, d2 = run_p2_deterministic_mpc(sc, fmodel, params, p2_cfg)
        results["P2_det_mpc"].append(ep2)
        solve_ms["P2_det_mpc"].append(d2.mean_solve_ms)
        failures["P2_det_mpc"] += d2.solver_failures

        ep3, d3 = run_p3_stochastic_mpc(sc, fmodel, params, p3_cfg)
        results["P3_stoch_mpc"].append(ep3)
        solve_ms["P3_stoch_mpc"].append(d3.mean_solve_ms)
        failures["P3_stoch_mpc"] += d3.solver_failures

        ep3c, d3c = run_p3_stochastic_mpc(sc, fmodel, params, p3c_cfg)
        results["P3_cvar_mpc"].append(ep3c)
        solve_ms["P3_cvar_mpc"].append(d3c.mean_solve_ms)
        failures["P3_cvar_mpc"] += d3c.solver_failures

        ep4, _ = run_p4_oracle(sc, params)
        results["P4_oracle"].append(ep4)

    oracle_eps = results["P4_oracle"]
    print(f"\nValidation MPC Benchmark ({len(val_scenarios)} 72h scenarios) [Evidence: Simulation Result — Validation Only]:")
    print(f"{'Policy':<16} {'Mean Obj':>10} {'Adj OpCost':>11} {'Crit ENS':>10} {'Mean Regret':>12} {'Min Regret':>11} {'Solve ms':>9} {'Fails':>6}")
    for pname, eps in results.items():
        regrets = [e.total_objective_bdt - o.total_objective_bdt for e, o in zip(eps, oracle_eps, strict=True)]
        ms_str = f"{np.mean(solve_ms[pname]):8.1f}" if pname in solve_ms else "     n/a"
        fail_str = f"{failures[pname]:6d}" if pname in failures else "   n/a"
        print(
            f"{pname:<16} {np.mean([e.total_objective_bdt for e in eps]):10.2f} "
            f"{np.mean([e.adjusted_operating_cost_bdt for e in eps]):11.2f} "
            f"{np.mean([e.critical_ens_kwh for e in eps]):10.4f} "
            f"{np.mean(regrets):12.2f} {np.min(regrets):11.4f} {ms_str:>9} {fail_str}"
        )


if __name__ == "__main__":
    main()
