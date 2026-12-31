# GridForge — v1.3 Exploratory Addendum Report

**Pre-Registration Commit:** `c52e236` (`docs/PREREGISTRATION_V1_3_ADDENDUM.md`)  
**Frozen Primary Benchmark:** `run_b160db1a` (`seed = 202699`, `135` scenarios) remains **100% untouched**.  
**Total Solver Failures (All 4 Stages):** `0` | **Wall Time:** `227.2 s` (`Windows-11-10.0.26300-SP0`, Python `3.14.10`, SciPy `1.18.1`)

## Key Honest Findings
1. **Validation Selection (`N = 27`, `val_seed = 202701`):** `P3_h24_cvar25` (`H=24`, `beta=0.25`) achieved the lowest validation total objective (`2518.27` vs `2525.25` BDT), lowest `gen_starts` (`0.89` vs `1.00`), and second-lowest P95 among P3 variants (`3535.71` vs `3534.91` for `P3_h24` and `3578.27` for `P3_base`), *but* missed the pre-registered `crit_ens <= base + 0.005` guardrail by `0.0015 kWh` (`0.0066` vs `0.0050 kWh`). The pre-registered rule strictly selected **`P3_base`**, and `P3_h24_cvar25` was evaluated alongside as a **secondary exploratory arm**.
2. **Exp A — Fresh-Seed Algorithmic Test (`N = 54`, `seed = 202703`, v1.1 Prices):** Replicates frozen `run_b160db1a`: `P3_base` trailed `P1b_tuned_30` by **`+38.65 BDT`** (95% CI `[+14.19, +65.83]`). `P3_h24_cvar25` differed from `P3_base` by only **`-2.06 BDT`** (95% CI `[-21.08, +15.39]`, not significant) and still trailed `P1b_tuned_30` by **`+36.59 BDT`**.
3. **Exp B — Cited Dec 2026 Bangladesh Prices (`16.13 BDT/kWh` incl. 5% VAT, `135.00 BDT/L` diesel, `N = 54`):** Higher real-world fuel and tariff prices **widened** `P1b_tuned_30`'s lead: `P3_base - P1b_tuned_30 = +45.22 BDT` (95% CI `[+18.29, +75.00]`); `P3_h24_cvar25 - P3_base = +0.78 BDT` (95% CI `[-18.57, +19.07]`, not significant).
4. **Exp C — Larger `24 kWh` Battery Sweep (`N = 54`, `seed = 202704`, 95% CIs):** **Refutes the `N = 18` apparent flip!** At `3x` the sample size, `P3_base` trailed `P1b_tuned_30` by **`+32.91 BDT`** (95% CI `[+8.63, +61.42]`), and `P3_h24_cvar25` trailed `P1b_tuned_30` by **`+63.07 BDT`** (95% CI `[+28.10, +103.00]`, **Full CI >= 25 BDT** in `P1b`'s favor). This proves why our Sprint 1 decision to qualify the `N = 18` `+17.02 BDT` result as *"not a confirmed flip point"* was scientifically essential.

## 1. Stage 1 — Validation Tuning (`val` split, `N = 27`, `val_seed = 202701`)
| policy_name | n_scenarios | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | pct_all_crit_served | mean_noncrit_ens_kwh | mean_gen_starts | mean_gen_runtime_hours | mean_fuel_litres | mean_batt_throughput_kwh | total_solver_failures | total_fallback_steps | mean_solve_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1b_tuned_30 | 27 | 2473.50 | 2263.18 | 3536.54 | 2426.25 | 0.0000 | 0 | 100.00 | 0.94 | 0.63 | 2.11 | 2.10 | 34.58 | 0 | 0 | 0.00 |
| P3_base | 27 | 2525.25 | 2394.53 | 3578.27 | 2476.31 | 0.0000 | 1 | 96.30 | 0.98 | 1.00 | 3.04 | 2.93 | 27.83 | 0 | 0 | 35.63 |
| P3_cvar25 | 27 | 2532.51 | 2399.92 | 3617.28 | 2488.33 | 0.0000 | 1 | 96.30 | 0.88 | 1.07 | 3.15 | 3.05 | 27.47 | 0 | 0 | 39.17 |
| P3_cvar50 | 27 | 2530.05 | 2399.92 | 3596.35 | 2488.84 | 0.0000 | 1 | 96.30 | 0.82 | 1.07 | 3.11 | 3.05 | 27.49 | 0 | 0 | 39.59 |
| P3_h24 | 27 | 2523.87 | 2413.50 | 3534.91 | 2483.78 | 0.0077 | 2 | 92.59 | 0.72 | 1.04 | 2.89 | 3.08 | 27.00 | 0 | 0 | 65.05 |
| P3_h24_cvar25 | 27 | 2518.27 | 2413.50 | 3535.71 | 2480.45 | 0.0066 | 1 | 96.30 | 0.69 | 0.89 | 2.96 | 3.11 | 27.12 | 0 | 0 | 64.46 |

## 2. Stage 2 — Exp A: Fresh-Seed Test (`v1.1` Prices, `N = 54`, `seed = 202703`)
| policy_name | n_scenarios | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | pct_all_crit_served | mean_noncrit_ens_kwh | mean_gen_starts | mean_gen_runtime_hours | mean_fuel_litres | mean_batt_throughput_kwh | total_solver_failures | total_fallback_steps | mean_solve_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1b_tuned_30 | 54 | 2484.31 | 2399.85 | 3434.03 | 2436.25 | 0.0006 | 1 | 98.15 | 0.96 | 0.65 | 2.19 | 2.51 | 32.26 | 0 | 0 | 0.00 |
| P3_base | 54 | 2522.96 | 2429.39 | 3463.97 | 2469.58 | 0.0052 | 2 | 96.30 | 1.02 | 0.94 | 2.96 | 3.21 | 24.95 | 0 | 0 | 33.46 |
| P3_h24_cvar25 | 54 | 2520.90 | 2436.11 | 3489.63 | 2485.85 | 0.0006 | 1 | 98.15 | 0.70 | 0.94 | 2.98 | 3.39 | 25.15 | 0 | 0 | 58.99 |
| P4_oracle | 54 | 2420.27 | 2334.41 | 3235.23 | 2348.68 | 0.0000 | 0 | 100.00 | 1.43 | 0.41 | 1.35 | 2.06 | 25.53 | 0 | 0 | 122.82 |

### Exp A Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
| policy_a | policy_b | metric | n_scenarios | mean_diff | median_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero | practical_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3_base | P1b_tuned_30 | total_objective_bdt | 54 | 38.65 | -3.43 | 14.19 | 65.83 | 51.85 | True | Mean ≥ 25 (CI straddles) |
| P3_base | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | 33.33 | -2.50 | 9.71 | 61.20 | 55.56 | True | Mean ≥ 25 (CI straddles) |
| P3_base | P1b_tuned_30 | critical_ens_kwh | 54 | 0.00 | 0.00 | -0.00 | 0.01 | 1.85 | False | — (kWh) |
| P3_h24_cvar25 | P3_base | total_objective_bdt | 54 | -2.06 | 0.00 | -21.08 | 15.39 | 31.48 | False | Below 25 BDT |
| P3_h24_cvar25 | P3_base | adjusted_operating_cost_bdt | 54 | 16.27 | 4.12 | -2.45 | 32.88 | 16.67 | False | Below 25 BDT |
| P3_h24_cvar25 | P3_base | critical_ens_kwh | 54 | -0.00 | 0.00 | -0.01 | 0.00 | 3.70 | False | — (kWh) |
| P3_h24_cvar25 | P1b_tuned_30 | total_objective_bdt | 54 | 36.59 | 0.00 | 19.44 | 56.22 | 46.30 | True | Mean ≥ 25 (CI straddles) |
| P3_h24_cvar25 | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | 49.60 | 0.00 | 26.61 | 75.31 | 46.30 | True | Full CI ≥ 25 BDT |
| P3_h24_cvar25 | P1b_tuned_30 | critical_ens_kwh | 54 | -0.00 | 0.00 | -0.00 | 0.00 | 0.00 | False | — (kWh) |

## 3. Stage 3 — Exp B: Cited Dec 2026 Bangladesh Prices (`16.13 BDT/kWh`, `135.00 BDT/L`, `N = 54`)
| policy_name | n_scenarios | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | pct_all_crit_served | mean_noncrit_ens_kwh | mean_gen_starts | mean_gen_runtime_hours | mean_fuel_litres | mean_batt_throughput_kwh | total_solver_failures | total_fallback_steps | mean_solve_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1b_tuned_30 | 54 | 3043.87 | 2889.08 | 4164.12 | 2995.82 | 0.0006 | 1 | 98.15 | 0.96 | 0.65 | 2.19 | 2.51 | 32.26 | 0 | 0 | 0.00 |
| P3_base | 54 | 3089.09 | 2958.93 | 4135.40 | 2995.12 | 0.0158 | 5 | 90.74 | 1.72 | 0.80 | 2.65 | 2.88 | 25.29 | 0 | 0 | 38.64 |
| P3_h24_cvar25 | 54 | 3089.87 | 2972.81 | 4271.90 | 2992.47 | 0.0066 | 5 | 90.74 | 1.88 | 0.83 | 2.57 | 2.86 | 25.57 | 0 | 0 | 70.67 |

### Exp B Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
| policy_a | policy_b | metric | n_scenarios | mean_diff | median_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero | practical_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3_base | P1b_tuned_30 | total_objective_bdt | 54 | 45.22 | 0.00 | 18.29 | 75.00 | 48.15 | True | Mean ≥ 25 (CI straddles) |
| P3_base | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | -0.69 | -19.74 | -28.76 | 30.93 | 70.37 | False | Below 25 BDT |
| P3_base | P1b_tuned_30 | critical_ens_kwh | 54 | 0.02 | 0.00 | 0.00 | 0.03 | 1.85 | True | — (kWh) |
| P3_h24_cvar25 | P3_base | total_objective_bdt | 54 | 0.78 | 0.53 | -18.57 | 19.07 | 29.63 | False | Below 25 BDT |
| P3_h24_cvar25 | P3_base | adjusted_operating_cost_bdt | 54 | -2.65 | 0.53 | -27.80 | 22.50 | 29.63 | False | Below 25 BDT |
| P3_h24_cvar25 | P3_base | critical_ens_kwh | 54 | -0.01 | 0.00 | -0.03 | 0.01 | 9.26 | False | — (kWh) |
| P3_h24_cvar25 | P1b_tuned_30 | total_objective_bdt | 54 | 45.99 | 0.00 | 23.47 | 71.47 | 42.59 | True | Mean ≥ 25 (CI straddles) |
| P3_h24_cvar25 | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | -3.35 | -12.68 | -39.90 | 31.09 | 66.67 | False | Below 25 BDT |
| P3_h24_cvar25 | P1b_tuned_30 | critical_ens_kwh | 54 | 0.01 | 0.00 | 0.00 | 0.01 | 0.00 | True | — (kWh) |

## 4. Stage 4 — Exp C: Larger `24 kWh` Battery Sweep (`N = 54`, `seed = 202704`, `v1.1` Prices)
| policy_name | n_scenarios | mean_total_obj_bdt | median_total_obj_bdt | p95_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | pct_all_crit_served | mean_noncrit_ens_kwh | mean_gen_starts | mean_gen_runtime_hours | mean_fuel_litres | mean_batt_throughput_kwh | total_solver_failures | total_fallback_steps | mean_solve_ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1b_tuned_30 | 54 | 2501.59 | 2290.95 | 3517.13 | 2485.21 | 0.0000 | 0 | 100.00 | 0.33 | 0.44 | 2.15 | 2.36 | 45.99 | 0 | 0 | 0.00 |
| P3_base | 54 | 2534.50 | 2355.10 | 3606.45 | 2477.67 | 0.0052 | 3 | 94.44 | 1.08 | 0.76 | 2.80 | 2.97 | 33.06 | 0 | 0 | 41.42 |
| P3_h24_cvar25 | 54 | 2564.66 | 2406.93 | 3703.38 | 2512.77 | 0.0024 | 2 | 96.30 | 1.01 | 0.85 | 3.26 | 3.47 | 31.59 | 0 | 0 | 67.44 |

### Exp C Paired Bootstrap Comparisons (95% CI, 2,000 Resamples)
| policy_a | policy_b | metric | n_scenarios | mean_diff | median_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero | practical_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3_base | P1b_tuned_30 | total_objective_bdt | 54 | 32.91 | -5.38 | 8.63 | 61.42 | 53.70 | True | Mean ≥ 25 (CI straddles) |
| P3_base | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | -7.54 | -28.95 | -32.64 | 19.54 | 68.52 | False | Below 25 BDT |
| P3_base | P1b_tuned_30 | critical_ens_kwh | 54 | 0.01 | 0.00 | 0.00 | 0.01 | 0.00 | False | — (kWh) |
| P3_h24_cvar25 | P3_base | total_objective_bdt | 54 | 30.15 | 4.43 | 10.81 | 53.60 | 14.81 | True | Mean ≥ 25 (CI straddles) |
| P3_h24_cvar25 | P3_base | adjusted_operating_cost_bdt | 54 | 35.10 | 3.49 | 12.50 | 62.69 | 14.81 | True | Mean ≥ 25 (CI straddles) |
| P3_h24_cvar25 | P3_base | critical_ens_kwh | 54 | -0.00 | 0.00 | -0.01 | 0.00 | 5.56 | False | — (kWh) |
| P3_h24_cvar25 | P1b_tuned_30 | total_objective_bdt | 54 | 63.07 | -0.14 | 28.10 | 103.00 | 50.00 | True | Full CI ≥ 25 BDT |
| P3_h24_cvar25 | P1b_tuned_30 | adjusted_operating_cost_bdt | 54 | 27.56 | -28.86 | -9.25 | 69.77 | 66.67 | False | Mean ≥ 25 (CI straddles) |
| P3_h24_cvar25 | P1b_tuned_30 | critical_ens_kwh | 54 | 0.00 | 0.00 | 0.00 | 0.01 | 0.00 | False | — (kWh) |

## 5. Summary Figure
`reports/figures/11_v1_3_exploratory_summary.png`
