"""Phase 4 Validation Tuning & P4 Oracle Benchmark (STRICTLY on validation split).

Tunes P1b generator start threshold on validation scenarios ONLY (never test split!),
compares P1, P1b, P1c, and P4 oracle on the same validation subset, checks non-negative
regret, and measures HiGHS MILP solve times.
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

    stress_df, _ = build_stress_dataset(
        audited_csv_path=REPO_ROOT / "data" / "processed" / "pgcb_audited.csv",
        train_start=str(exp_cfg["splits"]["train_start"]["value"]),
        val_start=str(exp_cfg["splits"]["val_start"]["value"]),
        test_start=str(exp_cfg["splits"]["test_start"]["value"]),
    )
    val_blocks = extract_contiguous_blocks(stress_df, split="val", block_length_hours=24)

    families = stress_cfg["scenario_generation"]["scenario_families"]["value"]
    val_scenarios = generate_scenario_suite(
        blocks=val_blocks,
        families=families,
        split="val",
        mapping_level="medium",
        base_seed=int(exp_cfg["seeds"]["development_seed"]["value"]),
        scenarios_per_family=10,  # 90 validation scenarios across all 9 families
        episode_length_hours=int(exp_cfg["evaluation"]["episode_length_hours"]["value"]),
        base_cfg=base_cfg,
        stress_cfg=stress_cfg,
    )

    print(f"Tuning P1b strictly on {len(val_scenarios)} VALIDATION scenarios (72h each)...")
    candidates = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
    best_thresh = 0.25
    best_obj = float("inf")

    for thresh in candidates:
        name, fn = make_p1b_tuned(thresh)
        eps = [run_episode(sc, name, fn, params) for sc in val_scenarios]
        mean_obj = float(np.mean([e.total_objective_bdt for e in eps]))
        mean_op = float(np.mean([e.adjusted_operating_cost_bdt for e in eps]))
        mean_crit_ens = float(np.mean([e.critical_ens_kwh for e in eps]))
        print(
            f"  thresh={thresh:.2f} | mean_obj={mean_obj:8.2f} BDT | "
            f"adj_op_cost={mean_op:8.2f} BDT | crit_ENS={mean_crit_ens:.4f} kWh"
        )
        if mean_obj < best_obj:
            best_obj = mean_obj
            best_thresh = thresh

    print(f"\nSelected P1b threshold on validation: {best_thresh:.2f}")

    # Benchmark P1, P1b, P1c, and P4 Oracle on the same 90 validation scenarios
    policies = [
        make_p1_default(0.25, 0.90),
        make_p1b_tuned(best_thresh, 0.90),
        make_p1c_time_aware(0.30, 0.50),
    ]

    oracle_eps = []
    solve_times = []
    for sc in val_scenarios:
        ep_o, sres = run_p4_oracle(sc, params)
        oracle_eps.append(ep_o)
        solve_times.append(sres.solve_time_seconds)

    print(
        f"\nP4 Oracle (HiGHS) on {len(val_scenarios)} 72h scenarios: "
        f"mean solve time = {np.mean(solve_times) * 1000:.1f} ms, "
        f"max = {np.max(solve_times) * 1000:.1f} ms"
    )

    print("\nValidation Benchmark Summary [Evidence: Simulation Result — Validation Only]:")
    print(
        f"{'Policy':<18} {'Mean Obj (BDT)':>15} {'Adj OpCost':>12} {'Crit ENS (kWh)':>15} {'Mean Regret':>13} {'Min Regret':>12}"
    )
    for name, fn in policies:
        eps = [run_episode(sc, name, fn, params) for sc in val_scenarios]
        regrets = [
            e.total_objective_bdt - o.total_objective_bdt
            for e, o in zip(eps, oracle_eps, strict=True)
        ]
        print(
            f"{name:<18} {np.mean([e.total_objective_bdt for e in eps]):15.2f} "
            f"{np.mean([e.adjusted_operating_cost_bdt for e in eps]):12.2f} "
            f"{np.mean([e.critical_ens_kwh for e in eps]):15.4f} "
            f"{np.mean(regrets):13.2f} {np.min(regrets):12.4f}"
        )
    print(
        f"{'P4_oracle (bound)':<18} {np.mean([o.total_objective_bdt for o in oracle_eps]):15.2f} "
        f"{np.mean([o.adjusted_operating_cost_bdt for o in oracle_eps]):12.2f} "
        f"{np.mean([o.critical_ens_kwh for o in oracle_eps]):15.4f} "
        f"{0.0:13.2f} {0.0:12.4f}"
    )


if __name__ == "__main__":
    main()
