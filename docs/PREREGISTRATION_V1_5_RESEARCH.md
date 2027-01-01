# GridForge v1.5 Research Addendum — Pre-Registration

**Status:** Pre-registered before executing `src/run_v1_5_research.py`  
**Frozen Primary Run (UNTOUCHED):** `reports/experiment_results/run_b160db1a/` (`seed 202699`, `v1.1.0` physics)  
**v1.3 Addendum (UNTOUCHED):** `reports/experiment_results/v1_3_exploratory/` (`seeds 202701, 202703, 202704`)  
**Configuration File:** `configs/v1_5_research.yaml`  
**Output Directory:** `reports/experiment_results/v1_5_research/`

## 1. Non-Contamination & Fresh-Seed Rules
All v1.5 studies use strictly disjoint RNG seeds (`202801`–`202815`) and chronological `val` / `test` splits from `data/processed/pgcb_audited.csv`. Nothing from `run_b160db1a` or `v1_3_exploratory` is modified or re-tuned on the frozen held-out test set.

## 2. Pre-Registered Studies (Audit Items #10–#13)

| Study | Question | Split & Seed | Key Metrics |
| --- | --- | --- | --- |
| **1. Terminal SOC Sensitivity** | How sensitive is `P3 − P1b` to MPC truncated-horizon `terminal_soc_value_bdt_per_kwh` ∈ `{0.0, 13.68, 16.13, 24.0}`? | `val`, seed `202801`, `N = 27` | Mean diff, 95% CI, crit. ENS, gen starts |
| **2. Integrality Gap Check** | Does relaxing recourse binaries (`k ≥ 1`) introduce meaningful error vs. exact recourse MILPs (`time_limit = 4.0s`)? | `val`, seed `202802`, `N = 18` | Exact vs. relaxed obj gap (BDT), runtime ratio, solver fails |
| **3. Ensemble Size `K` & Seed Variance** | How sensitive is `P3` to `K ∈ {3, 6, 12}` and policy RNG seeds `{1001, 2002, 3003}`? | `val`, seed `202802`, `N = 18` | Mean obj, across-seed std, solve ms |
| **4. 5-Seed `P1b` Threshold Stability** | Is `P1b`'s `0.30` threshold stable across 5 independent validation seeds (`{0.20..0.50}`)? | `val`, seeds `202811–202815`, `5 × 27 = 135` | Per-fold best threshold, mean/std objective |
| **5. Tail-Guarded Hybrid `P3_hybrid` (post-hoc follow-up)** | Designed after seeing `P3_base` lose to `P1b` in `run_b160db1a`: does a strictly causal guard (fallback to `P1b` on `stress_regime ≥ 2` or `SOC ≤ guard`) reduce tail losses vs. `P3_base`? | Tune `guard ∈ {0.30, 0.35, 0.40}` on `val 202801`; test on fresh `test` seed `202805` (`N = 54`), v1.1 & Dec 2026 prices | Mean, median, P90, P95, CVaR95, worst, 95% CIs |
| **6. Upgraded `N = 54` Sweeps** | Replace small `N = 18` caveats with `N = 54` paired CIs for `6 kWh`, `Dec 2026 prices`, and `3× critical penalty (1500 BDT/kWh)`. | `test`, seed `202806`, `N = 54` each | `P3 − P1b` mean diff, 95% CI, crit. ENS |
| **7. Archetypes & Horizons** | Does the `P1b` vs. `P3` ranking hold for `Pharmacy` (24h cold-chain), `Restaurant` (evening peak), `24h`, and `168h` (7-day)? | `test`, seed `202807`, `N = 27` each | `P3 − P1b` mean diff, 95% CI, crit. ENS |
| **8. CAPEX / Payback / 10-yr NPV (Formula Estimate)** | Under Dec 2026 prices, illustrative hardware costs, and hand-set battery-coverage shares (`95%`–`50%`), what is the analytical simple payback & 10-yr NPV of BESS+Diesel vs. Diesel-only? | Analytical formula estimate (**not simulator output**; derived from `configs/v1_5_research.yaml` & hand-set shares) | Annual savings, simple payback (yr), 10-yr NPV |

## 3. Practical Significance & Reporting Rules
- Practical threshold remains **`25.0 BDT`** per 72-hour episode (scaled proportionally when reporting non-72h horizons).
- Negative results are reported verbatim: if `P3_hybrid` fails to beat `P1b` on mean, `P1b` remains the recommended practical default.
- Study 8 financial outputs carry the explicit label `engineering_assumption` (**analytical formula estimate, not simulator output** — illustrative screening only, **not** investment advice or verified field payback).
- Study 5 (`P3_hybrid`) is explicitly documented as a **post-hoc follow-up design** created after observing `P3_base` lose to `P1b_tuned_30` in frozen `run_b160db1a`; fresh `val`/`test` seeds prevent overfitting to `run_b160db1a`, but it remains a follow-up finding.
