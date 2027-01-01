# GridForge — Experiment Pre-Registration (v1.1 Physics-Upgraded Run)

**Date:** 2026-12-30  
**Status:** Frozen BEFORE running the v1.1 held-out test split (`2024-07-01` to `2025-06-17`).  
**Compliance:** Handover Note Section 10, Section 19 (Level 4), and Section 30 (#8).

## Changelog from v1.0 (`run_ca654341`)
Post-run audit of v1.0 revealed a critical physics artifact: proportional-only diesel fuel (`0 L/h` idle burn) + `10 BDT/kWh` battery degradation allowed MILP policies (`P2`, `P3`, `P4`) to exploit 0-kW phantom generator idling (`~25 h` runtime) to avoid the `50 BDT` restart fee. v1.1 fixes the root cause in physics BEFORE re-evaluating on the held-out set:
1. **Willans-line diesel fuel curve:** `fuel_idle_litres_per_hour = 0.35 L/h` + `fuel_litres_per_kwh = 0.28 L/kWh` (1.75 L/h at rated 5 kW = 0.35 L/kWh, higher specific burn at low load).
2. **Binding generator minimum on-time:** `min_on_time_hours = 2` (actively binds on a 1-hour step).
3. **Realistic LFP battery wear proxy:** `degradation_cost_bdt_per_kwh = 4.0 BDT/kWh` on charge + discharge (~8 BDT/kWh round-trip).
4. **Re-tuned `P1b` strictly on validation split:** selected threshold `0.30` (`P1b_tuned_30`) via `src/tune_baselines.py` (never tuned on test).

## 1. Frozen Experiment Design
- **Held-out test split:** `2024-07-01` to `2025-06-17` (PGCB audited exact-hour data; 338 distinct contiguous 24h source blocks; strictly unseen during stress-model fitting and `P1b` threshold tuning).
- **Test seed:** `202699` (distinct from `development_seed: 202601`).
- **Sample size:** `15` scenarios per family × `9` scenario families = **135 held-out 72-hour episodes** (nominal `medium` stress-to-outage mapping).
- **Shared MPC settings:** `horizon_hours = 12`, truncated-horizon backup value-to-go `terminal_soc_value_bdt_per_kwh = 24.0` (above `(13+4)/0.95 = 17.89 BDT/kWh` grid+wear charging cost and below diesel cost; exact `tariff_valuation` used at true episode end), `P3` uses `n_scenarios = 6`, `cvar_weight = 0.0` (selected over `0.25` on validation due to `0.0000` Crit ENS vs `0.0029` at identical objective).
- **Policies compared on identical scenarios & physics:**
  - `P1_fixed_25`: untuned fixed 25% SOC generator-start threshold.
  - `P1b_tuned_30`: validation-tuned 30% SOC threshold (strongest fixed-threshold baseline under v1.1 physics).
  - `P1c_time_aware`: time-aware evening reserve baseline (30% off-peak / 50% peak 13:00–22:00).
  - `P2_det_mpc`: deterministic rolling-horizon MPC (`H=12h`, `value_to_go=24.0 BDT/kWh`) using shared causal `ForecastModel`.
  - `P3_stoch_mpc`: 2-stage stochastic rolling-horizon MPC (`H=12h`, `S=6` scenarios, `cvar_weight=0.0`, `value_to_go=24.0 BDT/kWh`) using the exact same `ForecastModel`.
  - `P3_misspec_low`: misspecification stress test where `P3` plans with mismatched outage beliefs (`low` mapping) against true `medium`-mapping outages.
  - `P4_oracle`: perfect-information full-horizon MILP lower bound (reported separately as a bound, never as a deployable competitor).

## 2. Primary Metrics & Minimum Meaningful Difference
1. **Total Objective (`total_objective_bdt`)**: `adjusted_operating_cost_bdt + unserved_penalty_bdt` (BDT/episode).
2. **Adjusted Operating Cost (`adjusted_operating_cost_bdt`)**: physical operating cost plus terminal SOC valuation (BDT/episode).
3. **Critical Energy Not Served (`critical_ens_kwh`)**: unmet critical load (kWh/episode), reported to **4 decimal places** plus exact count of scenarios with `critical_ens_kwh > 1e-6`.

A difference between two policies is declared **meaningful** only if:
- The 95% paired bootstrap confidence interval (2,000 resamples, scenario as unit) excludes zero, AND
- The magnitude is at least **25 BDT/episode (~1% of mean cost)** on cost/objective OR **0.05 kWh/episode** on critical ENS.

## 3. Pre-Registered Hypotheses
- **H1 (vs. Strongest Simple Baselines):** `P3_stoch_mpc` reduces `total_objective_bdt` by at least 25 BDT/episode relative to both `P1b_tuned_30` and `P1c_time_aware` without worsening `critical_ens_kwh`.
- **H2 (Value of Uncertainty vs. Point Forecast):** `P3_stoch_mpc` achieves lower `total_objective_bdt` than `P2_det_mpc` under identical causal `ForecastModel` inputs.
- **H3 (Misspecification Robustness):** `P3_misspec_low` suffers measurable performance degradation relative to well-specified `P3_stoch_mpc`, and we will report honestly whether it still beats `P1b_tuned_30`.

## 4. Honesty & Anti-Cherry-Picking Commitment
- Null or negative results on any hypothesis (or any sensitivity slice) will be reported openly without retuning thresholds, penalties, forecasts, or seeds on the held-out test set.
- At least one concrete failure case where `P3_stoch_mpc` loses to a simpler policy will be plotted and analyzed.
- Code and configs are committed to Git **before** running `src/run_heldout_experiment.py` so `metadata.json` records the exact reproducible commit SHA.
- All results are operating-cost comparisons under **synthetic** site outage scenarios for fixed equipment; no claim of measured shop outages or guaranteed real-world savings will be made.

## 5. Dated Erratum (2027-01-01) — Battery Wear Rationale Shorthand
- **Frozen file preserved:** `configs/base_case.yaml` (`SHA-256 b160db1a998e...`) is intentionally left byte-immutable so the frozen run hash and `SHA256SUMS` manifests remain valid.
- **Numerical parameter unchanged:** `degradation_cost_bdt_per_kwh = 4.0` BDT/kWh (charge + discharge throughput) is unchanged across `run_b160db1a`.
- **Rationale arithmetic correction:** The original inline comment in `configs/base_case.yaml` wrote `~120k BDT 12 kWh pack over ~3,000 cycles => ~8 BDT/kWh round-trip`, which misstates the arithmetic (`120,000 / (3,000 × 12) = 3.33 BDT/kWh` discharge-only, or `~2.08 BDT/kWh` on charge + discharge throughput at 80% DoD). The verified Bangladesh LiFePO4 basis supporting `4.0 BDT/kWh` is **`~225,000 BDT / (3,000 × 19.2 kWh charge+discharge) = 3.91 ≈ 4.0 BDT/kWh`** (see `docs/PRICE_AND_EQUIPMENT_SOURCES.md`). Note that a lower wear rate would favor `P1b_tuned_30` even further because `P1b` cycles more battery energy (`30.64 kWh`) than `P3_stoch_mpc` (`23.18 kWh`).
