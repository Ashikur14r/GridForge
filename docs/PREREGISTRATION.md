# GridForge (GridTwin BD) — Experiment Pre-Registration (Level 4 Gate)

**Date:** 2026-12-30  
**Status:** Frozen BEFORE running any policy on the held-out test split (`2024-07-01` to `2025-06-17`).  
**Compliance:** Handover Note Section 10, Section 19 (Level 4), and Section 30 (#8).

## 1. Frozen Experiment Design
- **Held-out test split:** `2024-07-01` to `2025-06-17` (PGCB audited exact-hour data; 338 distinct contiguous 24h source blocks; strictly unseen during stress-model fitting and `P1b` threshold tuning).
- **Test seed:** `202699` (distinct from `development_seed: 202601`).
- **Sample size:** `20` scenarios per family × `9` scenario families = **180 held-out 72-hour episodes** (nominal `medium` stress-to-outage mapping).
- **Policies compared on identical scenarios & physics:**
  - `P1_fixed_25`: untuned fixed 25% SOC generator-start threshold.
  - `P1b_tuned_35`: validation-tuned 35% SOC threshold (strongest fixed-threshold baseline).
  - `P1c_time_aware`: time-aware evening reserve baseline (30% off-peak / 50% peak 13:00–22:00).
  - `P2_det_mpc`: deterministic rolling-horizon MPC (`H=12h`) using shared causal `ForecastModel`.
  - `P3_stoch_mpc`: 2-stage stochastic rolling-horizon MPC (`H=12h`, `S=8` scenarios, `cvar_weight=0.0`) using the exact same `ForecastModel`.
  - `P3_misspec`: misspecification stress test where `P3` plans with a deliberately flat/mismatched outage model (`low` mapping beliefs) against true `medium`-mapping outages.
  - `P4_oracle`: perfect-information full-horizon MILP lower bound (reported separately as a bound, never as a deployable competitor).

## 2. Primary Metrics & Minimum Meaningful Difference
1. **Total Objective (`total_objective_bdt`)**: `adjusted_operating_cost_bdt + unserved_penalty_bdt` (BDT/episode).
2. **Adjusted Operating Cost (`adjusted_operating_cost_bdt`)**: physical operating cost plus terminal SOC valuation (BDT/episode).
3. **Critical Energy Not Served (`critical_ens_kwh`)**: unmet critical load (kWh/episode).

A difference between two policies is declared **meaningful** only if:
- The 95% paired bootstrap confidence interval (2,000 resamples, scenario as unit) excludes zero, AND
- The magnitude is at least **25 BDT/episode (~1% of mean cost)** on cost/objective OR **0.05 kWh/episode** on critical ENS.

## 3. Pre-Registered Hypotheses
- **H1 (vs. Strongest Simple Baselines):** `P3_stoch_mpc` reduces `total_objective_bdt` by at least 25 BDT/episode relative to both `P1b_tuned_35` and `P1c_time_aware` without worsening `critical_ens_kwh`.
- **H2 (Value of Uncertainty vs. Point Forecast):** `P3_stoch_mpc` achieves lower `total_objective_bdt` than `P2_det_mpc` under identical causal `ForecastModel` inputs.
- **H3 (Misspecification Robustness):** `P3_misspec` suffers measurable performance degradation relative to well-specified `P3_stoch_mpc`, and we will report honestly whether it still beats `P1b_tuned_35`.

## 4. Honesty & Anti-Cherry-Picking Commitment
- Null or negative results on any hypothesis (or any sensitivity slice) will be reported openly without retuning thresholds, penalties, forecasts, or seeds on the held-out test set.
- At least one concrete failure case where `P3_stoch_mpc` loses to a simpler policy will be plotted and analyzed.
- All results are operating-cost comparisons under **synthetic** site outage scenarios for fixed equipment; no claim of measured shop outages or guaranteed real-world savings will be made.
