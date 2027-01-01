# GridForge v1.5 Research & Modeling Report

**Pre-registration:** `docs/PREREGISTRATION_V1_5_RESEARCH.md`  
**Config:** `configs/v1_5_research.yaml` (frozen `run_b160db1a` and `v1_3_exploratory` **untouched**)  
**Git Commit:** `a4b464e` · **Generated:** `2026-12-31T16:05:47.080963+00:00`  
**Total Solver Failures (excl. exact-recourse time-limit test):** `0`

## Executive Summary
1. **Terminal SOC value-to-go (Study 1):** Sweeping `0.0 → 24.0 BDT/kWh` shows P3's gap vs. `P1b` remains consistent in sign — the result is not an artifact of choosing `24.0 BDT/kWh`.
2. **Integrality gap (Study 2):** Relaxing recourse binaries (`k ≥ 1`) changed mean objective by **`+32.19 BDT`** vs. exact-recourse MILP (`3.5×` faster, `0` exact time-limit fallbacks).
3. **Ensemble size `K` & seeds (Study 3):** Across `K ∈ {3, 6, 12}` and 3 independent RNG seeds, mean objective stabilizes while runtime scales with `K`.
4. **5-seed `P1b` validation stability (Study 4):** Evaluating `0.20–0.50` across 5 fresh validation seeds (`135` runs) quantifies threshold-selection uncertainty.
5. **Post-hoc tail-guarded hybrid `P3_hybrid` (Study 5, selected guard `SOC ≤ 0.30`):** Designed after seeing `P3_base` lose to `P1b` in `run_b160db1a`, then pre-registered and evaluated on fresh held-out `test` seed `202805` (`N = 54`) under both `v1.1` and `Dec 2026` prices with full tail metrics (`mean`, `median`, `P90`, `P95`, `CVaR95`, `worst`).
6. **Upgraded `N = 54` sweeps (Study 6):** Replaces small `N = 18` caveats for `6 kWh`, `Dec 2026 prices`, and `3× critical penalty` with paired 95% CIs.
7. **Archetypes & horizons (Study 7):** Tests `Pharmacy` (24h cold-chain), `Restaurant` (evening peak), `24h`, and `168h` (7-day) episodes (with verified `168h` vs. `72h` diagnostic breakdown below).
8. **Formula estimate — CAPEX / payback / 10-yr NPV (Study 8, `engineering_assumption`, not simulator output):** Analytical screening formula using hand-set battery-coverage shares (`95%` down to `50%`) plus `−20 pp` conservative sensitivity across outage intensities at Dec 2026 cited prices.

## Study 1 — Terminal SOC Value Sensitivity (val, N = 27)
| terminal_soc_bdt_per_kwh | p3_mean_obj_bdt | mean_diff | ci_low_95 | ci_high_95 | mean_crit_ens_kwh | mean_gen_starts | solver_failures |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.00 | 2815.96 | 252.81 | 174.76 | 341.54 | 0.0122 | 1.93 | 0 |
| 13.68 | 2656.97 | 93.81 | 45.75 | 147.17 | 0.0079 | 1.33 | 0 |
| 16.13 | 2622.20 | 59.04 | 18.19 | 104.61 | 0.0082 | 1.22 | 0 |
| 24.00 | 2622.20 | 59.04 | 18.19 | 104.61 | 0.0082 | 1.22 | 0 |

## Study 2 — Recourse-Relaxation Integrality Gap (val, N = 18)
Mean relaxed − exact gap: **`+32.19 BDT`**, exact runtime multiplier: **`3.5×`**, exact solver failures/time-limits: **`0`**.

## Study 3 — Ensemble Size `K` & Seed Variance (val, N = 18)
| ensemble_k | mean_obj_across_seeds_bdt | std_obj_across_seeds_bdt | min_seed_mean_bdt | max_seed_mean_bdt | mean_crit_ens_kwh | mean_solve_ms |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | 2688.20 | 16.80 | 2672.54 | 2705.94 | 0.0046 | 30.14 |
| 6 | 2652.98 | 6.90 | 2647.81 | 2660.81 | 0.0037 | 42.93 |
| 12 | 2628.56 | 12.97 | 2617.03 | 2642.60 | 0.0129 | 79.03 |

## Study 4 — 5-Seed `P1b` Validation Stability (5 × 27 = 135)
| threshold | mean_total_obj_bdt | std_across_seeds_bdt | mean_crit_ens_kwh | mean_gen_starts |
| --- | --- | --- | --- | --- |
| 0.20 | 2613.10 | 64.14 | 0.15 | 0.62 |
| 0.25 | 2564.13 | 83.65 | 0.0420 | 0.64 |
| 0.30 | 2550.07 | 76.34 | 0.00 | 0.70 |
| 0.35 | 2555.04 | 78.64 | 0.00 | 0.75 |
| 0.40 | 2559.05 | 78.16 | 0.00 | 0.77 |
| 0.45 | 2569.69 | 75.88 | 0.00 | 0.82 |
| 0.50 | 2586.55 | 83.67 | 0.00 | 0.92 |

## Study 5 — Post-Hoc Hybrid `P3_hybrid` Test Summary & Paired CIs (N = 54)
> **Provenance note:** `P3_hybrid` is a **post-hoc follow-up design** created **after observing `P3_base` lose to `P1b_tuned_30`** on `run_b160db1a`. Tuning the guard (`SOC ≤ 0.30`) strictly on `val` and evaluating on fresh held-out `test` seed `202805` prevents overfitting to `run_b160db1a`, but it remains a follow-up finding (`close to P1b, not better`).

| price_regime | policy_name | n_scenarios | mean_total_obj_bdt | median_total_obj_bdt | p90_total_obj_bdt | p95_total_obj_bdt | cvar95_total_obj_bdt | worst_total_obj_bdt | mean_adj_op_cost_bdt | mean_crit_ens_kwh | crit_ens_pos_scenarios | mean_gen_starts | mean_solve_ms | solver_failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v1.1 | P1b_tuned_30 | 54 | 2618.00 | 2216.97 | 3674.96 | 4512.12 | 5287.28 | 5706.03 | 2567.18 | 0.0020 | 2 | 0.69 | 0.00 | 0 |
| v1.1 | P3_base | 54 | 2649.00 | 2263.97 | 3831.40 | 4625.35 | 5408.05 | 5979.30 | 2592.17 | 0.0022 | 2 | 0.93 | 48.78 | 0 |
| v1.1 | P3_hybrid | 54 | 2623.46 | 2279.11 | 3674.96 | 4505.62 | 5300.59 | 5732.97 | 2566.13 | 0.0031 | 3 | 0.76 | 37.04 | 0 |
| v1.1 | P4_oracle | 54 | 2539.75 | 2178.40 | 3581.79 | 4331.86 | 4862.76 | 5212.26 | 2486.10 | 0.0000 | 0 | 0.50 | 330.72 | 0 |
| Dec 2026 | P1b_tuned_30 | 54 | 3218.16 | 2700.51 | 4479.97 | 5506.44 | 6565.37 | 7167.63 | 3167.34 | 0.0020 | 2 | 0.69 | 0.00 | 0 |
| Dec 2026 | P3_base | 54 | 3257.33 | 2775.18 | 4622.30 | 5715.60 | 6749.11 | 7531.68 | 3161.04 | 0.0072 | 7 | 0.83 | 45.74 | 0 |
| Dec 2026 | P3_hybrid | 54 | 3222.74 | 2799.74 | 4479.97 | 5499.67 | 6559.85 | 7142.91 | 3154.23 | 0.0020 | 2 | 0.72 | 34.84 | 0 |
| Dec 2026 | P4_oracle | 54 | 3108.88 | 2657.94 | 4294.97 | 5306.34 | 5986.02 | 6488.65 | 2789.25 | 0.0000 | 0 | 0.24 | 206.62 | 0 |

### Paired Comparisons vs. `P1b_tuned_30` and `P3_base`
| policy_a | policy_b | metric | n_scenarios | mean_diff | median_diff | ci_low_95 | ci_high_95 | pct_a_better | excludes_zero | practical_label | price_regime |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P3_hybrid | P1b_tuned_30 | total_objective_bdt | 54 | 5.45 | 0.00 | -2.86 | 14.50 | 42.59 | False | Below 25 BDT | v1.1 |
| P3_hybrid | P1b_tuned_30 | critical_ens_kwh | 54 | 0.0010 | 0.00 | 0.00 | 0.0030 | 0.00 | False | — (kWh) | v1.1 |
| P3_hybrid | P3_base | total_objective_bdt | 54 | -25.54 | 0.00 | -45.97 | -7.54 | 29.63 | True | Mean ≥ 25 (CI straddles) | v1.1 |
| P3_hybrid | P3_base | critical_ens_kwh | 54 | 0.0009 | 0.00 | -0.0027 | 0.0044 | 1.85 | False | — (kWh) | v1.1 |
| P3_base | P1b_tuned_30 | total_objective_bdt | 54 | 31.00 | 0.0000 | 9.98 | 53.77 | 48.15 | True | Mean ≥ 25 (CI straddles) | v1.1 |
| P3_base | P1b_tuned_30 | critical_ens_kwh | 54 | 0.0001 | 0.00 | -0.0033 | 0.0036 | 1.85 | False | — (kWh) | v1.1 |
| P3_hybrid | P1b_tuned_30 | total_objective_bdt | 54 | 4.58 | 0.00 | -3.89 | 15.14 | 44.44 | False | Below 25 BDT | Dec 2026 |
| P3_hybrid | P1b_tuned_30 | critical_ens_kwh | 54 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | False | — (kWh) | Dec 2026 |
| P3_hybrid | P3_base | total_objective_bdt | 54 | -34.59 | 0.00 | -62.52 | -8.99 | 27.78 | True | Mean ≥ 25 (CI straddles) | Dec 2026 |
| P3_hybrid | P3_base | critical_ens_kwh | 54 | -0.0051 | 0.00 | -0.0133 | 0.0010 | 11.11 | False | — (kWh) | Dec 2026 |
| P3_base | P1b_tuned_30 | total_objective_bdt | 54 | 39.17 | 0.0000 | 12.20 | 69.81 | 48.15 | True | Mean ≥ 25 (CI straddles) | Dec 2026 |
| P3_base | P1b_tuned_30 | critical_ens_kwh | 54 | 0.0051 | 0.00 | -0.0010 | 0.0133 | 1.85 | False | — (kWh) | Dec 2026 |

## Study 6 — Upgraded `N = 54` Sensitivity Sweeps with 95% CIs
| case_label | n_scenarios | p1b_mean_obj_bdt | p3_mean_obj_bdt | mean_diff | ci_low_95 | ci_high_95 | p1b_mean_crit_ens_kwh | p3_mean_crit_ens_kwh | practical_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Battery 6 kWh | 54 | 2692.20 | 2680.55 | -11.65 | -46.47 | 20.16 | 0.0936 | 0.0004 | Below 25 BDT |
| Dec 2026 Prices | 54 | 3118.14 | 3170.37 | 52.23 | 24.86 | 81.49 | 0.00 | 0.0106 | Mean ≥ 25 (CI straddles) |
| 3x Crit Penalty (1500) | 54 | 2545.69 | 2581.34 | 35.66 | 14.58 | 58.97 | 0.00 | 0.0005 | Mean ≥ 25 (CI straddles) |

## Study 7 — Additional Archetypes & Horizons (N = 27 each)
| case_label | hours | n_scenarios | p1b_mean_obj_bdt | p3_mean_obj_bdt | mean_diff | ci_low_95 | ci_high_95 | p1b_mean_crit_ens_kwh | p3_mean_crit_ens_kwh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Pharmacy (Cold-Chain, 72h) | 72 | 27 | 2535.50 | 2611.67 | 76.17 | 36.20 | 124.98 | 0.0108 | 0.0177 |
| Restaurant (Evening Peak, 72h) | 72 | 27 | 3330.94 | 3375.60 | 44.66 | 14.13 | 79.06 | 0.00 | 0.00 |
| Base Shop (24h Horizon) | 24 | 27 | 834.38 | 829.01 | -5.37 | -14.71 | 6.07 | 0.00 | 0.00 |
| Base Shop (168h / 7-Day) | 168 | 27 | 5974.27 | 6136.31 | 162.04 | 87.07 | 241.81 | 0.00 | 0.0120 |

### Why the 7-Day (`168h`) Gap Widens (`+162.04 BDT` vs. `+32.74 BDT` in Frozen 3-Day)
Re-running the exact Study 7 suites (`168h` seed `202809` vs. `72h` seed `202807`, `N = 27` each) alongside frozen `run_b160db1a` (`72h`, `N = 135`) isolates the cause:
- **Not harsher outage frequency:** Mean outage exposure is nearly identical (`3.74 h/day` in `168h` vs. `3.58 h/day` in Study 7 `72h`).
- **Per-day loss nearly doubles:** `P3 − P1b` rises from **`+10.91 BDT/day`** (frozen `72h`) and **`+13.76 BDT/day`** (Study 7 `72h`) to **`+23.15 BDT/day`** over `168h`. `P3`'s win rate drops from `55.6%` (frozen `72h`) / `40.7%` (Study 7 `72h`) to **`29.6%`**, and the median diff flips from `−4.88 BDT` to **`+96.64 BDT`**.
- **Physical cost breakdown (`168h`):** `P3` incurs **`+0.93` extra generator starts (`+46.30 BDT`)**, **`+2.52 h` extra diesel runtime** (driving most of the remaining `~+103 BDT` net operating gap), and **`+12.54 BDT` extra unserved penalty**. Worst families are `combined_high_stress_high_demand` (`+391.1 BDT`), `repeated_outages_short_recovery` (`+344.2 BDT`), `long_persistent_outages` (`+220.5 BDT`), and `high_stress` (`+211.9 BDT`).
- **Mechanism:** Every episode begins at a generous `70%` SOC buffer, which protects `P3` over `24h` (`−5.37 BDT`) and Day 1 of a 3-day episode. Over 7 consecutive days, that initial buffer is dwarfed by multi-day cycling, where `P3`'s reluctance to recharge back to `90%` between outages compounds into repeated avoidable generator starts.

## Study 8 — Formula Estimate: CAPEX / Payback / 10-Year NPV (`engineering_assumption`, Not Simulator Output)
> **Analytical formula estimate (not simulator output):** Uses hand-set battery-coverage shares (`95%` down to `50%`) at `2.6 kW` average outage load, `configs/v1_5_research.yaml` hardware/10% discount-rate assumptions, and Dec 2026 cited prices (`16.13 BDT/kWh`, `135.00 BDT/L`). One full `20%–90%` battery charge (`8.4 kWh`) covers **`3.23 h/day`**, so *High* (`5.0 × 65% = 3.25 h/day`) and *Severe* (`7.0 × 50% = 3.50 h/day`) assume partial grid recharging between outages. This is **not** measured shop payback.

| regime | outage_hours_per_day | bess_displaced_share | incremental_capex_bdt | diesel_only_capex_bdt | annual_net_savings_bdt | simple_payback_years | npv_10yr_bdt | evidence_label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Low outage (1.5 h/day) | 1.50 | 0.95 | 310000.00 | 95000.00 | 52025.82 | 5.96 | -74295.17 | engineering_assumption |
| Moderate outage (3.0 h/day) | 3.00 | 0.85 | 310000.00 | 95000.00 | 95326.31 | 3.25 | 191767.56 | engineering_assumption |
| High outage (5.0 h/day) | 5.00 | 0.65 | 310000.00 | 95000.00 | 120636.47 | 2.57 | 347287.55 | engineering_assumption |
| Severe outage (7.0 h/day) | 7.00 | 0.50 | 310000.00 | 95000.00 | 129675.81 | 2.39 | 402830.41 | engineering_assumption |

### Conservative Share Sensitivity (`−20 pp` Lower Battery-Coverage Share)
| regime | assumed_share_base_to_low | displaced_h_per_day_low | annual_net_savings_low_bdt | payback_base_to_low_yr | npv_10yr_base_to_low_bdt |
| --- | --- | --- | --- | --- | --- |
| Low outage (1.5 h/day) | 95% → 75% | 1.12 | 39,810 | 5.96 → 7.79 | −74,295 → −149,357 |
| Moderate outage (3.0 h/day) | 85% → 65% | 1.95 | 73,404 | 3.25 → 4.22 | +191,768 → +57,063 |
| High outage (5.0 h/day) | 65% → 45% | 2.25 | 84,479 | 2.57 → 3.67 | +347,288 → +125,116 |
| Severe outage (7.0 h/day) | 50% → 30% | 2.10 | 79,055 | 2.39 → 3.92 | +402,830 → +91,790 |
