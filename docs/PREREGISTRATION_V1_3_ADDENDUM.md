# GridForge — Pre-Registration Addendum (v1.3 Exploratory Study)

**Status:** Pre-registered **prior to execution** (committed before running `src/run_v1_3_exploratory.py`).  
**Frozen Primary Benchmark:** `reports/experiment_results/run_b160db1a/` (`v1.1.0`, `seed = 202699`, `135` held-out scenarios) remains **100% immutable and untouched**.  
**Price & Equipment Basis:** See `docs/PRICE_AND_EQUIPMENT_SOURCES.md`.

---

## 1. Motivation (Diagnosed Failure Mode in `run_b160db1a`)
In the frozen `v1.1` held-out evaluation, `P3_stoch_mpc` (`H = 12h`, `beta = 0.0`, `6` sampled paths) decisively beat deterministic `P2` (`−189.21 BDT`, Full CI ≥ 25 BDT) but trailed tuned rule `P1b_tuned_30` by **`+32.74 BDT`** on mean total objective (`55.6%` individual wins). In its single worst episode (`test_medium_combined_high_stress_high_demand_0008_s1437816832`, `+775.01 BDT`), `P3` started the generator **6 times (20 h)** vs **2 times (9 h)** for `P1b` because repeated outages arrived beyond the 12-hour lookahead with zero risk aversion (`cvar_weight = 0.0`).

Additionally, two questions remained open after `v1.1`:
1. How do `P1b` and `P3` perform under **dated late-2026 Bangladesh tariffs** (`16.13 BDT/kWh` incl. 5% VAT and `135.00 BDT/L` diesel) vs. the `v1.1` placeholder prices?
2. Does the small-sample `24 kWh` sensitivity result (`+17.02 BDT` across `N = 18` runs, no CI) hold up on a **larger fresh-seed sample (`N = 54`) with 95% paired bootstrap CIs**?

---

## 2. Pre-Registered Experimental Design

### Stage 1 — Validation-Only Candidate Selection (`val` split, ZERO test leakage)
- **Data split:** `val` (`2023-07-01` to `2024-06-30`), **`val_seed = 202701`**, `9 families × 3 = 27` scenarios (`72 h`, medium outage map, `v1.1` prices).
- **Fixed policies:** All share the exact same causal `ForecastModel` (`medium` map), `n_scenarios = 6`, `cvar_alpha = 0.80`, `terminal_soc_value_bdt_per_kwh = 24.0`, and `fallback_p1b_threshold = 0.30`.
- **Candidates (5 total):**
  1. `P3_base`: `horizon_hours = 12`, `cvar_weight = 0.0` (frozen `v1.1` reference)
  2. `P3_cvar25`: `horizon_hours = 12`, `cvar_weight = 0.25`
  3. `P3_cvar50`: `horizon_hours = 12`, `cvar_weight = 0.50`
  4. `P3_h24`: `horizon_hours = 24`, `cvar_weight = 0.0`
  5. `P3_h24_cvar25`: `horizon_hours = 24`, `cvar_weight = 0.25`
- **Frozen Selection Rule:** Pick the single candidate (`P3_v1_3_selected`) with the **lowest validation mean `total_objective_bdt`** among candidates satisfying `mean_crit_ens_kwh <= P3_base_val_crit_ens + 0.005` (tie-break: lower `mean_gen_starts`, then simpler config in list order above). `P1b_tuned_30` is evaluated on `val` for reference only — never re-tuned.

### Stage 2 — Experiment A: Fresh-Seed Algorithmic Evaluation (`v1.1` Prices)
- **Data split:** `test` (`2024-07-01` to `2025-06-17`), **fresh `seed = 202703`** (distinct from frozen `202699`), `9 families × 6 = 54` scenarios, `v1.1` prices (`13.00 BDT/kWh`, `105.00 BDT/L`), `12 kWh` battery.
- **Policies:** `P1b_tuned_30`, `P3_base`, `P3_v1_3_selected` *(if distinct from `P3_base`, else note no change)*, `P4_oracle` (lower bound only).
- **Primary paired comparisons (`2,000` bootstrap resamples):** `P3_v1_3_selected − P3_base`, `P3_v1_3_selected − P1b_tuned_30`, `P3_base − P1b_tuned_30` on `total_objective_bdt`, `adjusted_operating_cost_bdt`, and `critical_ens_kwh`.

### Stage 3 — Experiment B: Cited Dec 2026 Bangladesh Prices (`16.13 BDT/kWh`, `135.00 BDT/L`)
- **Data split & scenarios:** Exact same `54` fresh scenarios (`seed = 202703`), `12 kWh` battery.
- **Updated prices (per `docs/PRICE_AND_EQUIPMENT_SOURCES.md`):**
  - `grid_tariff_bdt_per_kwh = 16.13` (BERC mid-2026 LT-E `15.36` + 5% VAT)
  - `diesel_price_bdt_per_litre = 135.00` (BPC Sept–Dec 2026 extraordinary gazette)
- **Policies:** `P1b_tuned_30`, `P3_base`, `P3_v1_3_selected`.
- **Primary paired comparisons (`2,000` bootstrap resamples):** Same pairs on `total_objective_bdt`, `adjusted_operating_cost_bdt`, and `critical_ens_kwh`.

### Stage 4 — Experiment C: Larger-Sample `24 kWh` Battery Sweep (`N = 54` with 95% CIs)
- **Data split:** `test` (`2024-07-01` to `2025-06-17`), **fresh `seed = 202704`**, `9 families × 6 = 54` scenarios, `batt_capacity_kwh = 24.0`, `v1.1` prices (`13.00 BDT/kWh`, `105.00 BDT/L`).
- **Policies:** `P1b_tuned_30`, `P3_base`, `P3_v1_3_selected`.
- **Primary question:** With `3×` the sample size of the `v1.1` `N = 18` sweep and full per-scenario 95% paired bootstrap CIs, does `P3` beat `P1b` by **`≥ 25 BDT`** practically (`Full CI ≥ 25 BDT`, `Mean ≥ 25 (CI straddles)`, or `Below 25 BDT`)?

---

## 3. Practical Significance & Honest Reporting Contract
- Practical threshold remains **`25.00 BDT`** per 72-hour episode, classified identically to `v1.2`: **`Full CI ≥ 25 BDT`**, **`Mean ≥ 25 (CI straddles)`**, or **`Below 25 BDT`**.
- **All outcomes will be published verbatim** — whether `P3_v1_3_selected` improves on `P3_base`, fails to flip `H1`, or confirms that `24 kWh` remains below `25 BDT`.
- All outputs are written exclusively to `reports/experiment_results/v1_3_exploratory/`, `reports/V1_3_ADDENDUM_REPORT.md`, and `reports/figures/11_v1_3_exploratory_summary.png`.
