# GridForge (GridTwin BD) — Held-Out Evaluation Report

**Run ID:** `run_ca654341` | **Config SHA-256:** `ca6543412d3b5518f0a7398ff1065e2a22a7f654410a1286fd08530e67b1a5ff` | **Git Commit:** `cc58b07`  
**Solver:** `scipy.optimize.milp (HiGHS)` (SciPy `1.18.1`, Python `3.14.10`)  
**Evidence Label:** All metrics below are `simulation_result` evaluated on `scenario_parameter` synthetic site outages conditioned on `observed_source_data` (PGCB 2024–2025 held-out dates).

## 1. Scope & Honest Claim Statement
Under these stated synthetic scenarios and fixed-equipment assumptions for a hypothetical Bangladesh small business (12 kWh BESS, 5 kW inverter, 5 kW diesel generator, 72-hour episodes), we compare causal backup dispatch policies on **180 held-out test scenarios** drawn strictly from `2024-07-01` to `2025-06-17` (**243 distinct contiguous 24h source blocks**, seed `202699`).

**Not claimed:** These results do **not** represent measured shop outages, feeder-level outage forecasts, capital payback, or guaranteed real-world savings for any real business.

## 2. Main Held-Out Test Results (180 Synthetic Scenarios)
| policy_name | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | mean_regret_bdt | min_regret_bdt | total_solver_failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1_fixed_25 | 2701.82 | 2435.59 | 4406.81 | 2607.65 | 0.05 | 129.95 | 22.27 | 0 |
| P1b_tuned_35 | 2673.85 | 2428.25 | 4331.93 | 2634.48 | 0.00 | 101.98 | 16.27 | 0 |
| P1c_time_aware | 2673.40 | 2427.97 | 4333.28 | 2651.58 | 0.00 | 101.53 | 28.47 | 0 |
| P2_det_mpc | 2604.08 | 2357.34 | 4118.76 | 2571.63 | 0.00 | 32.20 | 0.00 | 0 |
| P3_stoch_mpc | 2598.76 | 2357.24 | 4117.32 | 2577.71 | 0.00 | 26.88 | 0.00 | 0 |
| P3_misspec_low | 2601.33 | 2357.24 | 4117.76 | 2573.78 | 0.00 | 29.45 | 0.00 | 1 |
| P4_oracle | 2571.87 | 2334.28 | 4072.56 | 2566.35 | 0.00 | 0.00 | 0.00 | 0 |

*Note: `P4_oracle` uses perfect future knowledge and is strictly a lower-bound reference, not a deployable competitor. Minimum regret >= 0 confirms full physical consistency between the MILP formulation and `simulator.step()`.*

## 3. Paired Bootstrap Comparisons (95% CI, 2000 Resamples)
| policy_a | policy_b | metric | mean_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3_stoch_mpc | P1_fixed_25 | total_objective_bdt | -103.07 | -123.06 | -85.44 | 98.89 | True |
| P3_stoch_mpc | P1b_tuned_35 | total_objective_bdt | -75.10 | -83.90 | -66.68 | 98.89 | True |
| P3_stoch_mpc | P1c_time_aware | total_objective_bdt | -74.64 | -83.08 | -66.79 | 99.44 | True |
| P3_stoch_mpc | P2_det_mpc | total_objective_bdt | -5.32 | -8.04 | -3.03 | 42.78 | True |
| P3_misspec_low | P1b_tuned_35 | total_objective_bdt | -72.52 | -81.26 | -64.19 | 98.33 | True |
| P3_misspec_low | P3_stoch_mpc | total_objective_bdt | 2.57 | 1.49 | 3.90 | 3.89 | True |
| P3_stoch_mpc | P1b_tuned_35 | adjusted_operating_cost_bdt | -56.77 | -64.74 | -49.31 | 92.78 | True |
| P3_stoch_mpc | P1_fixed_25 | critical_ens_kwh | -0.05 | -0.08 | -0.03 | 12.78 | True |
| P3_stoch_mpc | P1b_tuned_35 | critical_ens_kwh | 0.00 | 0.00 | 0.00 | 0.00 | True |

### Pre-Registered Hypothesis Verdicts (vs. `docs/PREREGISTRATION.md`)
- **H1 (P3 vs. P1b & P1c — CONFIRMED):** `P3_stoch_mpc` reduced `total_objective_bdt` by **-75.10 BDT** vs. `P1b_tuned_35` (95% CI `[-83.90, -66.68]`) and **-74.64 BDT** vs. `P1c_time_aware` (95% CI `[-83.08, -66.79]`), exceeding the 25 BDT meaningfulness threshold while keeping `critical_ens_kwh = 0.00`.
- **H2 (P3 vs. P2 — STATISTICALLY SIGNIFICANT, BELOW MEANINGFULNESS THRESHOLD):** `P3_stoch_mpc` beat `P2_det_mpc` by **-5.32 BDT** (95% CI `[-8.04, -3.03]`), which excludes zero but is below our pre-registered 25 BDT threshold. Most of the gain over rule-based baselines (~70 BDT) came from rolling-horizon optimization itself, with stochastic scenario planning adding a modest ~5.3 BDT refinement by trading ~6 BDT of extra operating cost for ~11 BDT less unserved-energy penalty.
- **H3 (Misspecification Robustness — CONFIRMED):** `P3_misspec_low` (planning with `low` outage beliefs on `medium` outages) degraded by only **+2.57 BDT** (95% CI `[+1.49, +3.90]`) relative to `P3_stoch_mpc`, still outperforming `P1b_tuned_35` by **-72.52 BDT** (1 solver fallback out of 12,960 steps = 0.008%).

## 4. Sensitivity Analysis (P3_stoch_mpc vs. P1b_tuned_35)
| case_label | n_scenarios | p1b_mean_obj_bdt | p3_mean_obj_bdt | p1b_minus_p3_obj_bdt | p1b_mean_crit_ens_kwh | p3_mean_crit_ens_kwh |
| --- | --- | --- | --- | --- | --- | --- |
| Base (medium map, 12 kWh, 105 BDT/L) | 27 | 2674.79 | 2608.79 | 66.00 | 0.00 | 0.00 |
| Outage mapping: LOW | 27 | 2400.25 | 2342.56 | 57.69 | 0.00 | 0.00 |
| Outage mapping: HIGH | 27 | 3116.50 | 3032.96 | 83.54 | 0.00 | 0.00 |
| Diesel price: 85 BDT/L (-19%) | 27 | 2624.72 | 2485.42 | 139.30 | 0.00 | 0.00 |
| Diesel price: 140 BDT/L (+33%) | 27 | 2762.42 | 2782.35 | -19.93 | 0.00 | 0.00 |
| Battery capacity: 6 kWh (-50%) | 27 | 2723.51 | 2639.07 | 84.44 | 0.03 | 0.00 |
| Battery capacity: 24 kWh (+100%) | 27 | 2670.44 | 2555.06 | 115.38 | 0.00 | 0.00 |
| Crit penalty: 1500 BDT/kWh (3x) | 27 | 2674.79 | 2608.79 | 66.00 | 0.00 | 0.00 |

*Key Sensitivity Insight (Diesel 140 BDT/L Flip):* `P3_stoch_mpc` beats `P1b_tuned_35` across all three outage mappings (`low`/`medium`/`high`) and battery sizes (`6`/`12`/`24 kWh`), **except** when diesel surges to `140 BDT/L` (`-19.93 BDT`). With a 12-hour lookahead and `10 BDT/kWh` battery degradation cost, `P3` avoids pre-charging the battery during calm windows; when severe outages arrive beyond the 12-hour horizon, `P1b`'s always-recharge-to-90% rule provides cheaper stored grid energy than 140 BDT/L diesel.

## 5. Failure Case Analysis (Mandatory Transparency)
- **Worst P3 scenario vs. `P1b_tuned_35`:** `test_medium_combined_high_stress_high_demand_0010_s769148276` (`P3 - P1b_tuned_35 = +29.39 BDT`).
- **Plot:** `reports/figures/10_p3_failure_case_timeline.png`.
- **Why P3 can underperform on individual episodes:** Because `P3` optimizes expected cost over sampled future outage trajectories, on specific realizations where an anticipated outage does not materialize (or ends earlier than expected), proactive battery reserve holding or preemptive diesel starts incur modest extra operating cost compared to a reactive rule or point forecast.

## 6. Limitations & What Would Validate This in Reality
1. **Synthetic site outages:** National PGCB load-shedding provides grid-stress context only; feeder-level outages are modelled via configurable Markov mappings tested across `low`/`medium`/`high` sensitivity levels.
2. **Hourly resolution & linear fuel curve:** Sub-hour outages (<1h), generator startup transients, and low-load diesel efficiency losses are excluded in v1.
3. **Operating cost only:** Fixed equipment sizing; no capital expenditure or demand-charge modelling.
4. **Next step for real-world validation:** Collect an anonymized hourly/15-minute meter and outage log from a volunteer small business in Bangladesh and run it as a separate out-of-sample validation case.

## 7. Reproduction Command
```powershell
python src/audit_pgcb.py
python src/run_heldout_experiment.py
```
