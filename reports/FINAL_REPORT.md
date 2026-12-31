# GridForge — Held-Out Evaluation Report (v1.1.0, Updated Documentation v1.3)

**Run ID:** `run_b160db1a` *(first 8 hex characters of the frozen YAML config SHA-256 hash)*  
**Config SHA-256:** `b160db1a998e7d1d2c4a35a5623e22146812cb90abb50927657df9ba8072cee4` | **Git Commit:** `f8ab08d` *(exact code snapshot that produced the saved CSVs)*  
**Solver:** `scipy.optimize.milp (HiGHS)` (SciPy `1.18.1`, Python `3.14.10`, time limit `2,000 ms` per hourly MPC solve)  
**Physics Model:** Willans-line diesel fuel (`0.35 L/h` idle + `0.28 L/kWh` slope), `min_on_time_hours = 2`, LFP battery wear `4.0 BDT/kWh` (charge + discharge throughput).  
**Evidence Label:** All metrics below are `simulation_result` evaluated on `scenario_parameter` synthetic site outages conditioned on `observed_source_data` (PGCB `2024-07-01` to `2025-06-17` held-out dates).

## 1. Scope, Sampling & Honest Claim Statement
Under these stated synthetic scenarios and fixed-equipment assumptions for a hypothetical Bangladesh small business (12 kWh BESS, 5 kW inverter, 5 kW diesel generator, 72-hour episodes), we compare causal backup dispatch policies on **135 held-out test scenarios** (`9 families × 15 scenarios`, seed `202699`).

**Why 338 available blocks vs. 200 distinct sampled days?**  
The chronological held-out split (`2024-07-01` to `2025-06-17`) contains **338 eligible midnight-aligned 24-hour PGCB blocks** (`199` normal-stress, `127` moderate-stress, `12` high-stress) from the [PGCB Hourly Generation Dataset (UCI ID 1175)](https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)). Each 72-hour scenario draws 3 blocks (`135 × 3 = 405` total block draws with replacement stratified by family regime), touching **200 distinct 24-hour days**. BPDB daily data (Mendeley `x7r7wdb39k/1`) was reserved as a supporting cross-check reference only and was **not** used in `run_b160db1a`.

**How Cost vs. Total Objective are defined:**
- **Raw Operating Cost (BDT):** Grid electricity + Diesel fuel + Battery wear (`4.0 BDT/kWh` on **total charge + discharge throughput**) + Generator start fees (`50 BDT/start`).
- **Adjusted Operating Cost (BDT):** Raw Operating Cost + **Terminal Battery Valuation** (credits/charges ending SOC relative to 70% starting SOC so policies cannot "cheat" by draining the battery at hour 72).
- **Total Objective (BDT):** Adjusted Operating Cost + **Unserved-Energy Penalties** (`500 BDT/kWh` critical load, `50 BDT/kWh` non-critical load).

**Not claimed:** These results do **not** represent measured shop outages, feeder-level outage forecasts, capital payback, or guaranteed real-world savings for any real business.

## 2. Main Held-Out Test Results (135 Synthetic Scenarios)
| Backup Strategy | Avg Total Objective (BDT) | Median Total Objective | 95th Percentile (P95) | Adjusted Operating Cost | Unmet Critical (kWh) | Runs with Unmet Critical Load | All Critical Served (%) | Unmet Non-Critical (kWh) | Mean Gen Starts | Gen Runtime (h) | Diesel (L) | Battery Throughput (Chg+Dis, kWh) | Gap vs. P4 (BDT) | Min Regret | Solver Fails |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1_fixed_25 | 2534.02 | 2271.21 | 3878.30 | 2445.50 | 0.0408 | 18 | 86.7% | 1.36 | 0.69 | 2.40 | 2.78 | 30.89 | 88.48 | 8.93 | 0 |
| P1b_tuned_30 | 2520.53 | 2279.29 | 3878.30 | 2468.15 | 0.0006 | 2 | 98.5% | 1.04 | 0.76 | 2.60 | 2.98 | 30.64 | 74.99 | 13.31 | 0 |
| P1c_time_aware | 2529.31 | 2279.29 | 3955.57 | 2505.27 | 0.0001 | 1 | 99.3% | 0.48 | 0.90 | 2.86 | 3.41 | 29.35 | 83.77 | 13.31 | 0 |
| P2_det_mpc | 2742.47 | 2497.79 | 4527.34 | 2659.95 | 0.0312 | 29 | 78.5% | 1.34 | 1.76 | 5.32 | 6.49 | 8.21 | 296.93 | -0.00 | 0 |
| P3_stoch_mpc | 2553.27 | 2298.47 | 3940.20 | 2493.35 | 0.0080 | 12 | 91.1% | 1.12 | 0.96 | 3.27 | 3.67 | 23.18 | 107.73 | -0.00 | 0 |
| P3_misspec_low | 2583.50 | 2332.97 | 4172.26 | 2521.76 | 0.0079 | 8 | 94.1% | 1.16 | 1.10 | 3.75 | 4.11 | 20.63 | 137.96 | -0.00 | 0 |
| P4_oracle | 2445.54 | 2200.81 | 3761.52 | 2379.20 | 0.0000 | 0 | 100.0% | 1.33 | 0.41 | 1.65 | 2.53 | 24.71 | 0.00 | 0.00 | 0 |

*Note: `P4_oracle` uses perfect future knowledge and is strictly a lower-bound reference, not a deployable competitor. Critical ENS is reported to **4 decimal places** alongside `Runs with Unmet Critical Load` (count out of 135 scenarios with `critical_ens_kwh > 1e-6`). Battery throughput is total energy charged plus discharged (wear is billed on both).*

## 3. Paired Bootstrap Comparisons: Statistical vs. Practical Significance (2,000 Resamples)
Pre-registered practical significance threshold (`docs/PREREGISTRATION.md`): **≥ 25.00 BDT** per 3-day episode. Labels distinguish **`Full CI ≥ 25 BDT`** (entire 95% CI clears ±25 BDT), **`Mean ≥ 25 (CI straddles)`** (point estimate ≥ 25 BDT, but 95% CI includes values < 25 BDT), and **`Below 25 BDT`**.

| Strategy A | Strategy B | Metric | Avg Diff (A − B) | Scenario 95% CI | A Won (%) | Excl. 0 (Statistical)? | Practical (≥ 25 BDT)? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3_stoch_mpc | P1_fixed_25 | total_objective_bdt | +19.24 | [+0.60, +40.75] | 57.8% | Yes | Below 25 BDT |
| P3_stoch_mpc | P1b_tuned_30 | total_objective_bdt | +32.74 | [+15.89, +53.33] | 55.6% | Yes | Mean ≥ 25 (CI straddles) |
| P3_stoch_mpc | P1c_time_aware | total_objective_bdt | +23.95 | [+6.62, +44.50] | 63.0% | Yes | Below 25 BDT |
| P3_stoch_mpc | P2_det_mpc | total_objective_bdt | -189.21 | [-230.28, -149.67] | 60.0% | Yes | Full CI ≥ 25 BDT |
| P3_misspec_low | P1b_tuned_30 | total_objective_bdt | +62.98 | [+41.23, +89.55] | 57.0% | Yes | Full CI ≥ 25 BDT |
| P3_misspec_low | P3_stoch_mpc | total_objective_bdt | +30.24 | [+19.94, +41.78] | 24.4% | Yes | Mean ≥ 25 (CI straddles) |
| P3_stoch_mpc | P1b_tuned_30 | adjusted_operating_cost_bdt | +25.20 | [+7.05, +48.42] | 63.7% | Yes | Mean ≥ 25 (CI straddles) |
| P3_stoch_mpc | P1_fixed_25 | critical_ens_kwh | -0.0328 | [-0.0569, -0.0122] | 12.6% | Yes | — (kWh) |
| P3_stoch_mpc | P1b_tuned_30 | critical_ens_kwh | +0.0073 | [+0.0022, +0.0136] | 0.7% | Yes | — (kWh) |

### Block-Aware Cluster Bootstrap Check (Additive File: `block_bootstrap_check.csv`)
**Method (block-incidence weighted cluster bootstrap):** Each 72h episode draws 3 contiguous 24h blocks from 338 eligible held-out days (`405` draws touching `200` distinct days). In each of `2,000` resamples, `200` distinct source days are drawn with replacement (multinomial count `c_d`). Every episode `i` spanning days `(d1, d2, d3)` receives normalized weight `w_i = (c_{d1} + c_{d2} + c_{d3}) / 3`, and the weighted mean difference is computed across paired scenarios — explicitly accounting for multi-day episodes and reused days (`src/block_bootstrap_check.py`, exact 135/135 scenario ID match):

| Strategy A | Strategy B | Metric | Avg Diff (BDT) | Scenario 95% CI | Block-Aware 95% CI | Block Excl. 0? | Practical (≥ 25 BDT)? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3_stoch_mpc | P2_det_mpc | total_objective_bdt | -189.21 | [-230.28, -149.67] | [-237.15, -130.96] | Yes | Full CI ≥ 25 BDT |
| P3_stoch_mpc | P1b_tuned_30 | total_objective_bdt | +32.74 | [+15.89, +53.33] | [+19.12, +45.79] | Yes | Mean ≥ 25 (CI straddles) |
| P3_stoch_mpc | P1b_tuned_30 | adjusted_operating_cost_bdt | +25.20 | [+7.05, +48.42] | [+11.41, +37.58] | Yes | Mean ≥ 25 (CI straddles) |
| P3_stoch_mpc | P1c_time_aware | total_objective_bdt | +23.95 | [+6.62, +44.50] | [+10.85, +36.10] | Yes | Below 25 BDT |
| P3_stoch_mpc | P1_fixed_25 | total_objective_bdt | +19.24 | [+0.60, +40.75] | [+9.67, +29.23] | Yes | Below 25 BDT |
| P3_misspec_low | P3_stoch_mpc | total_objective_bdt | +30.24 | [+19.94, +41.78] | [+20.55, +38.76] | Yes | Mean ≥ 25 (CI straddles) |

*Conclusion:* **All headline statistical verdicts hold under block-aware resampling.** Additionally, distinguishing practical from statistical significance clarifies that `P3` vs. `P1c` (`+23.95 BDT`) and `P3` vs. `P1` (`+19.24 BDT`) exclude zero statistically yet sit **below** the 25 BDT practical threshold.

### Pre-Registered Hypothesis Verdicts (vs. `docs/PREREGISTRATION.md`)
- **H1 (`P3_stoch_mpc` vs. `P1b_tuned_30` & `P1c_time_aware` — NOT CONFIRMED on mean):** `+32.74 BDT` average total objective vs. `P1b_tuned_30` (block-aware 95% CI `[+19.12, +45.79]`, P3 wins `55.6%` of runs; adjusted operating cost diff `+25.20 BDT`), and `+23.95 BDT` vs. `P1c_time_aware` (`< 25 BDT` practical bar, P3 wins `63.0%`).
- **H2 (`P3_stoch_mpc` vs. `P2_det_mpc` — CONFIRMED):** `-189.21 BDT` average total objective (block-aware 95% CI `[-237.15, -130.96]`, P3 wins `60.0%`) under identical causal `ForecastModel` inputs.
- **H3 (Misspecification Robustness):** `P3_misspec_low` (planning with `low` outage beliefs on `medium` outages) degraded by `+30.24 BDT` vs. `P3_stoch_mpc` (block-aware 95% CI `[+20.55, +38.76]`).

## 4. Solver Runtime & Fallback Summary (`scenario_results.csv`)
| Policy | Mean Solve (ms) | 95th Percentile (P95) | Max (ms) | Time Limit | Solver Failures | Fallback Steps |
| --- | --- | --- | --- | --- | --- | --- |
| P1_fixed_25 / P1b_tuned_30 / P1c_time_aware | 0.00 | 0.00 | 0.00 | Rule | 0 | 0 |
| P2_det_mpc | 16.60 | 21.99 | 25.30 | 2,000 ms | 0 | 0 |
| P3_stoch_mpc | 24.35 | 28.82 | 45.18 | 2,000 ms | 0 | 0 |
| P3_misspec_low | 24.11 | 28.11 | 38.06 | 2,000 ms | 0 | 0 |
| P4_oracle | 119.86 | 533.54 | 1131.28 | Full-episode MILP | 0 | 0 |

*Hardware & timing methodology:* Measured with `time.perf_counter()` on Windows 11 (`AMD64`, 12 logical cores, `AuthenticAMD`), Python `3.14.10`, SciPy `1.18.1` (`scipy.optimize.milp` / HiGHS). `P2`/`P3` report per-scenario mean solve time across 72 hourly steps (`2,000 ms` limit per step); `P4_oracle` solves one full 72-hour MILP per scenario.

## 5. Sensitivity Analysis (`P3_stoch_mpc` vs. `P1b_tuned_30`, Small `N = 18` Sweeps)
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

**24 kWh Sensitivity Qualification:** The observed `+17.02 BDT` advantage for `P3` at 24 kWh battery capacity was measured on **only `N = 18` scenarios**, falls **below the pre-registered `25 BDT` practical threshold**, and has **no saved per-scenario confidence interval** in this sweep. It should be described as a directional clue warranting a larger follow-up experiment, **not** a confirmed flip point.

## 6. Failure Case Analysis & Cost-Component Breakdown (Mandatory Transparency)
- **Worst `P3` scenario vs. `P1b_tuned_30`:** `test_medium_combined_high_stress_high_demand_0008_s1437816832` (`P3 - P1b_tuned_30 = +775.01 BDT` total objective).
- **Plot:** `reports/figures/10_p3_failure_case_timeline.png`.

| Component | P1b_tuned_30 | P3_stoch_mpc | Delta (P3 − P1b) | P4_oracle (LB) |
| --- | --- | --- | --- | --- |
| Grid Electricity Cost (BDT) | 1,932.95 | 1,580.61 | -352.33 | 1,887.24 |
| Diesel Fuel Cost (BDT) | 1,403.22 | 2,368.94 | +965.71 | 1,391.63 |
| Battery Wear Cost (BDT) | 431.79 | 238.23 | -193.56 | 418.85 |
| Generator Start Fees (BDT) | 100.00 | 300.00 | +200.00 | 100.00 |
| **Raw Operating Cost (BDT)** | **3,867.96** | **4,487.78** | **+619.82** | **3,797.73** |
| Terminal Battery Valuation (BDT) | 36.40 | 82.11 | +45.71 | 82.11 |
| **Adjusted Operating Cost (BDT)** | **3,904.36** | **4,569.89** | **+665.52** | **3,879.83** |
| Unserved-Energy Penalty (BDT) | 183.53 | 293.02 | +109.49 | 141.46 |
| **Total Objective (BDT)** | **4,087.89** | **4,862.90** | **+775.01** | **4,021.29** |
| *Physical Ops (Gen Starts / Runtime / Fuel)* | *2 / 9 h / 13.4 L* | *6 / 20 h / 22.6 L* | *+4 / +11 h / +9.2 L* | *2 / 8 h / 13.3 L* |
| *Critical / Non-Critical ENS (kWh)* | *0.000 / 3.67 kWh* | *0.000 / 5.86 kWh* | *0.000 / +2.19 kWh* | *0.000 / 2.83 kWh* |

**Root Cause:** In this severe back-to-back outage episode, `P3` imported less grid power (`-352 BDT`) and cycled the battery less (`59.6` vs. `107.9 kWh` throughput), leaving lower reserve when follow-on outages arrived beyond its 12-hour horizon. That caused **6 generator starts (20 h runtime)** vs. **2 starts (9 h)** for `P1b`, driving `+966 BDT` extra diesel fuel, `+200 BDT` start fees, and `+109 BDT` non-critical penalty — while both kept critical unmet energy at `0.000 kWh`.

## 7. Related Work & Context
Hybrid battery–diesel microgrid dispatch with mixed-integer generator commitment and rolling-horizon stochastic model predictive control (SMPC) is a well-established literature (e.g., Parisio et al., *IEEE TCST* 2014; Sachs & Sawodny, *IEEE TSTE* 2016; Willans-line no-load fuel curves). GridForge does **not** claim algorithmic invention of SMPC; its contribution is a reproducible, leakage-tested, open-source Bangladesh-context benchmark anchored on audited PGCB national grid-stress records (Islam, Turja & Habib, *Springer* 2025; UCI ID 1175) with mandatory misspecification, sensitivity, block-aware CIs, and failure-case reporting.

## 8. Limitations & Next Validation Steps
1. **Synthetic site outages:** National PGCB load-shedding provides grid-stress context only; feeder-level outages use configurable Markov mappings tested across `low`/`medium`/`high` sensitivity levels.
2. **Small high-stress block pool:** The held-out split has 12 distinct high-stress (`dominant_regime == 2`) 24h blocks; block-aware bootstrapping is reported alongside scenario-level CIs above.
3. **Unverified illustrative prices & hourly resolution:** Electricity tariff (`13 BDT/kWh`), diesel price (`105 BDT/L`), LFP wear (`4.0 BDT/kWh`), and fuel curve require validation against dated Bangladesh tariff/equipment documents. Sub-hour outages (<1h) and startup transients are omitted.
4. **Small sensitivity sample (`N = 18`):** Future work should evaluate larger sensitivity sweeps, longer planning horizons (`H = 24h`), more sampled future paths, and terminal valuation choices strictly outside the frozen test set.
5. **Real-world validation:** Collect anonymized 15-minute meter and outage records from a volunteer small shop in Bangladesh and evaluate GridForge out-of-sample.

## 9. Reproduction Commands
```powershell
pip install -e ".[dev]"
python src/download_pgcb.py
python src/audit_pgcb.py
python src/run_heldout_experiment.py
python src/block_bootstrap_check.py
python src/build_dashboard.py
```

## 10. Follow-Up Pointer — `v1.3` Exploratory Addendum (Separate Fresh Seeds)
Frozen `run_b160db1a` above remains immutable. A pre-registered follow-up testing `H = 24h` / `CVaR > 0`, **dated Dec 2026 Bangladesh prices** (`16.13 BDT/kWh` incl. 5% VAT, `135.00 BDT/L` diesel), and a **larger `N = 54` `24 kWh` sweep with 95% CIs** is published separately in [`reports/V1_3_ADDENDUM_REPORT.md`](V1_3_ADDENDUM_REPORT.md) with citations in [`docs/PRICE_AND_EQUIPMENT_SOURCES.md`](../docs/PRICE_AND_EQUIPMENT_SOURCES.md). Summary: `P3_h24_cvar25` did not close the gap (`−2.06 BDT`, n.s.), cited Dec 2026 prices widened `P1b`'s lead (`+45.22 BDT`), and the `N = 54` `24 kWh` sweep refuted the `N = 18` apparent flip (`+32.91 BDT`, 95% CI `[+8.63, +61.42]`, `0` solver failures).
