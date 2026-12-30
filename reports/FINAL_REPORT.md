# GridForge — Held-Out Evaluation Report (v1.1.0)

**Run ID:** `run_b160db1a` | **Config SHA-256:** `b160db1a998e7d1d2c4a35a5623e22146812cb90abb50927657df9ba8072cee4` | **Git Commit:** `f8ab08d`  
**Solver:** `scipy.optimize.milp (HiGHS)` (SciPy `1.18.1`, Python `3.14.10`)  
**Physics Model:** Willans-line diesel fuel (`0.35 L/h` idle + `0.28 L/kWh` slope), `min_on_time_hours = 2`, LFP battery wear `4.0 BDT/kWh` (charge + discharge).  
**Evidence Label:** All metrics below are `simulation_result` evaluated on `scenario_parameter` synthetic site outages conditioned on `observed_source_data` (PGCB 2024–2025 held-out dates).

## 1. Scope & Honest Claim Statement
Under these stated synthetic scenarios and fixed-equipment assumptions for a hypothetical Bangladesh small business (12 kWh BESS, 5 kW inverter, 5 kW diesel generator, 72-hour episodes), we compare causal backup dispatch policies on **135 held-out test scenarios** drawn strictly from `2024-07-01` to `2025-06-17` (**200 distinct contiguous 24h source blocks**, seed `202699`).

**Not claimed:** These results do **not** represent measured shop outages, feeder-level outage forecasts, capital payback, or guaranteed real-world savings for any real business.

## 2. Main Held-Out Test Results (135 Synthetic Scenarios)
| policy_name | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | mean_gen_runtime_hours | mean_fuel_litres | mean_batt_throughput_kwh | mean_regret_bdt | min_regret_bdt | total_solver_failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1_fixed_25 | 2534.02 | 2271.21 | 3878.30 | 2445.50 | 0.0408 | 18 | 2.40 | 2.78 | 30.89 | 88.48 | 8.93 | 0 |
| P1b_tuned_30 | 2520.53 | 2279.29 | 3878.30 | 2468.15 | 0.0006 | 2 | 2.60 | 2.98 | 30.64 | 74.99 | 13.31 | 0 |
| P1c_time_aware | 2529.31 | 2279.29 | 3955.57 | 2505.27 | 0.0001 | 1 | 2.86 | 3.41 | 29.35 | 83.77 | 13.31 | 0 |
| P2_det_mpc | 2742.47 | 2497.79 | 4527.34 | 2659.95 | 0.0312 | 29 | 5.32 | 6.49 | 8.21 | 296.93 | -0.00 | 0 |
| P3_stoch_mpc | 2553.27 | 2298.47 | 3940.20 | 2493.35 | 0.0080 | 12 | 3.27 | 3.67 | 23.18 | 107.73 | -0.00 | 0 |
| P3_misspec_low | 2583.50 | 2332.97 | 4172.26 | 2521.76 | 0.0079 | 8 | 3.75 | 4.11 | 20.63 | 137.96 | -0.00 | 0 |
| P4_oracle | 2445.54 | 2200.81 | 3761.52 | 2379.20 | 0.0000 | 0 | 1.65 | 2.53 | 24.71 | 0.00 | 0.00 | 0 |

*Note: `P4_oracle` uses perfect future knowledge and is strictly a lower-bound reference, not a deployable competitor. Critical ENS is reported to **4 decimal places** alongside `crit_ens_pos_scenarios` (count out of 135 scenarios with `critical_ens_kwh > 1e-6`) so small non-zero shortfalls are never hidden by rounding. Minimum regret >= 0 confirms exact consistency between the MILP formulation and `simulator.step()`.*

## 3. Paired Bootstrap Comparisons (95% CI, 2000 Resamples)
| policy_a | policy_b | metric | mean_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3_stoch_mpc | P1_fixed_25 | total_objective_bdt | 19.24 | 0.60 | 40.75 | 57.78 | True |
| P3_stoch_mpc | P1b_tuned_30 | total_objective_bdt | 32.74 | 15.89 | 53.33 | 55.56 | True |
| P3_stoch_mpc | P1c_time_aware | total_objective_bdt | 23.95 | 6.62 | 44.50 | 62.96 | True |
| P3_stoch_mpc | P2_det_mpc | total_objective_bdt | -189.21 | -230.28 | -149.67 | 60.00 | True |
| P3_misspec_low | P1b_tuned_30 | total_objective_bdt | 62.98 | 41.23 | 89.55 | 57.04 | True |
| P3_misspec_low | P3_stoch_mpc | total_objective_bdt | 30.24 | 19.94 | 41.78 | 24.44 | True |
| P3_stoch_mpc | P1b_tuned_30 | adjusted_operating_cost_bdt | 25.20 | 7.05 | 48.42 | 63.70 | True |
| P3_stoch_mpc | P1_fixed_25 | critical_ens_kwh | -0.03 | -0.06 | -0.01 | 12.59 | True |
| P3_stoch_mpc | P1b_tuned_30 | critical_ens_kwh | 0.01 | 0.00 | 0.01 | 0.74 | True |

### Pre-Registered Hypothesis Verdicts (vs. `docs/PREREGISTRATION.md`)
- **H1 (`P3_stoch_mpc` vs. `P1b_tuned_30` & `P1c_time_aware` — NOT CONFIRMED):** `mean_diff = +32.74 BDT` vs. `P1b_tuned_30` (95% CI `[15.89, 53.33]`, wins 55.6%) and `+23.95 BDT` vs. `P1c_time_aware` (95% CI `[6.62, 44.50]`, wins 63.0%).
- **H2 (`P3_stoch_mpc` vs. `P2_det_mpc` — CONFIRMED):** `mean_diff = -189.21 BDT` (95% CI `[-230.28, -149.67]`, wins 60.0%) under identical causal `ForecastModel` inputs.
- **H3 (Misspecification Robustness):** `P3_misspec_low` (planning with `low` outage beliefs on `medium` outages) changed by `+30.24 BDT` vs. `P3_stoch_mpc` (95% CI `[19.94, 41.78]`), and `+62.98 BDT` vs. `P1b_tuned_30` (95% CI `[41.23, 89.55]`).

## 4. Sensitivity Analysis (`P3_stoch_mpc` vs. `P1b_tuned_30`)
| case_label | n_scenarios | p1b_mean_obj_bdt | p3_mean_obj_bdt | p1b_minus_p3_obj_bdt | p1b_mean_crit_ens_kwh | p3_mean_crit_ens_kwh |
| --- | --- | --- | --- | --- | --- | --- |
| Base (medium map, 12 kWh, 105 BDT/L) | 18 | 2594.73 | 2636.95 | -42.22 | 0.0000 | 0.0091 |
| Outage mapping: LOW | 18 | 2310.45 | 2310.29 | 0.16 | 0.0000 | 0.0091 |
| Outage mapping: HIGH | 18 | 3011.32 | 3062.90 | -51.59 | 0.0000 | 0.0030 |
| Diesel price: 85 BDT/L (-19%) | 18 | 2513.64 | 2554.86 | -41.21 | 0.0000 | 0.0091 |
| Diesel price: 140 BDT/L (+33%) | 18 | 2736.62 | 2797.81 | -61.19 | 0.0000 | 0.0056 |
| Battery capacity: 6 kWh (-50%) | 18 | 2747.62 | 2747.47 | 0.14 | 0.0980 | 0.0032 |
| Battery capacity: 24 kWh (+100%) | 18 | 2511.91 | 2494.89 | 17.02 | 0.0000 | 0.0000 |
| Crit penalty: 1500 BDT/kWh (3x) | 18 | 2594.73 | 2634.58 | -39.85 | 0.0000 | 0.0000 |

*Sensitivity summary:* `P3_stoch_mpc` outperformed `P1b_tuned_30` across 3/8 sensitivity cases; it flipped negative on: Base (medium map, 12 kWh, 105 BDT/L) (-42.22 BDT), Outage mapping: HIGH (-51.59 BDT), Diesel price: 85 BDT/L (-19%) (-41.21 BDT), Diesel price: 140 BDT/L (+33%) (-61.19 BDT), Crit penalty: 1500 BDT/kWh (3x) (-39.85 BDT).

## 5. Failure Case Analysis (Mandatory Transparency)
- **Worst P3 scenario vs. `P1b_tuned_30`:** `test_medium_combined_high_stress_high_demand_0008_s1437816832` (`P3 - P1b_tuned_30 = +775.01 BDT`).
- **Plot:** `reports/figures/10_p3_failure_case_timeline.png`.
- **Why P3 can underperform on individual episodes:** Although `P3_stoch_mpc` beats `P1b_tuned_30` on **55.6%** of individual scenarios, its mean objective is `+32.74 BDT` higher because of heavy-tailed outliers on severe back-to-back outage episodes (like `test_medium_combined_high_stress_high_demand_0008_s1437816832`, where `P3` started the generator 6 times vs. 2 for `P1b_tuned_30` and incurred `+775.01 BDT` extra cost). With a 12-hour lookahead and 6 sampled paths, `P3` occasionally allows SOC to dip to 20% between outages and pays extra 2-hour idle+start commitments when subsequent outages arrive unexpectedly.

## 6. Related Work & Context
Hybrid battery–diesel microgrid dispatch with mixed-integer generator commitment and rolling-horizon stochastic model predictive control (SMPC) is a well-established literature (e.g., Parisio et al., *IEEE TCST* 2014 on experimental microgrid MPC; Sachs & Sawodny, *IEEE TSTE* 2016 on diesel–battery–PV MPC; Willans-line no-load fuel curves per standard genset dispatch modeling). GridForge does **not** claim algorithmic invention of SMPC; its contribution is a reproducible, leakage-tested, open-source Bangladesh-context benchmark anchored on audited PGCB national grid-stress records (Islam, Turja & Habib, *Springer* 2025; UCI ID 1175) with mandatory misspecification, sensitivity, and failure-case reporting.

## 7. Limitations & What Would Validate This in Reality
1. **Synthetic site outages:** National PGCB load-shedding provides grid-stress context only; feeder-level outages are modelled via configurable Markov mappings tested across `low`/`medium`/`high` sensitivity levels.
2. **Small high-stress test block pool:** The 2024–2025 held-out split has 12 distinct `dominant_regime == 2` 24h blocks, so scenario-level bootstrap CIs may slightly understate uncertainty compared to block-cluster bootstrapping.
3. **Hourly resolution & unverified illustrative prices:** Sub-hour outages (<1h), startup transients, low-voltage brown-outs, and official BERC tariff tiers remain simplifications; prices (`13 BDT/kWh`, `105 BDT/L`) are illustrative placeholders.
4. **Operating cost only:** Fixed equipment sizing; no capital expenditure or demand-charge modelling.
5. **Next step for real-world validation:** Collect an anonymized hourly/15-minute meter and outage log from a volunteer small business in Bangladesh and run it as a separate out-of-sample validation case.

## 8. Reproduction Command
```powershell
pip install -e ".[dev]"
python src/audit_pgcb.py
python src/run_heldout_experiment.py
python src/build_dashboard.py
```
