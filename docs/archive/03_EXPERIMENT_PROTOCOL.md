# 03 — Baseline and Comparative Experiment Protocol

## 1. Research objective

Compare four backup dispatch policies under identical simulated
conditions. The principal question is whether using forecasts and
forecast uncertainty improves the trade-off between cost and
critical-load reliability.

The project contribution is not the invention of MPC or stochastic
dispatch. The defensible contribution is a transparent
Bangladesh-context scenario benchmark, a reproducible small-business
hybrid backup simulation, and a careful evaluation of uncertainty-aware
decisions under explicitly stated data limitations.

## 2. Policies

### P1 — Fixed-threshold rule (baseline)

Uses current grid availability, current SOC, equipment constraints, and
fixed SOC thresholds. No forecast or future information.

### P2 — Deterministic forecast-based policy

Uses a single point forecast for load and/or grid availability over a
defined horizon. It schedules battery and generator actions using
expected values. It must obey the same equipment and information
constraints as P3.

### P3 — Uncertainty-aware policy

Uses a set or distribution of plausible future scenarios. It accounts
for uncertainty when selecting battery reserve and generator dispatch.
Candidate method: scenario-based rolling-horizon optimization /
stochastic MPC.

Do not assume that more uncertainty must always trigger generator start.
The controller should compare expected cost, outage risk, and reserve
value under its objective.

### P4 — Perfect-information oracle

Uses the realized future demand and grid availability for the evaluation
horizon to compute a hindsight benchmark under the same physical
constraints and cost model. It is not operationally deployable and must
be labelled as a lower-bound reference, not a competitor.

## 3. Fair-comparison rules

All policies must use: - Same demand series. - Same grid-availability
scenario. - Same equipment parameters. - Same tariffs, fuel price, fuel
curve, and degradation cost. - Same initial SOC and generator state. -
Same time resolution. - Same terminal SOC treatment. - Same unmet-energy
accounting.

Only the information available to the policy and its decision method
should differ.

The final held-out scenarios must not be used for: - Threshold tuning. -
Forecast calibration. - Scenario mapping calibration. - Cost-weight
selection. - Hyperparameter selection.

## 4. Data split and leakage prevention

Use chronological splits: - Training/development period: feature
construction and model fitting. - Validation period: policy and
parameter selection. - Held-out test period: final comparison.

Exact date boundaries are selected after the dataset audit. Never
randomly shuffle a time series for the final chronological evaluation.

Synthetic scenario seeds must be saved. Use distinct seeds for
development and held-out scenarios. Re-run all policies against the same
test scenario set.

## 5. Scenario design

Minimum scenario families: - Normal grid conditions. - Moderate grid
stress. - High grid stress. - Short outages. - Long persistent
outages. - Repeated outages with short recovery intervals. - High
demand. - Forecast error / demand spikes. - Combined high-stress and
high-demand cases.

Do not imply that these are observed site events. They are controlled
synthetic scenarios, informed by historical national context where
possible.

A reasonable initial development set is 100 scenarios per stress family,
but compute limits and time may require fewer. The final number should
be fixed before final testing and justified. Use enough independent
seeds to avoid basing conclusions on a single lucky scenario.

## 6. Metrics

### Primary

1.  Total operating cost (BDT).
2.  Critical energy not served (kWh).

### Secondary

- Non-critical energy not served (kWh).
- Generator fuel use (litres).
- Generator runtime (hours).
- Generator starts (count).
- Battery charge/discharge throughput (kWh).
- Minimum SOC and time spent near reserve.
- Grid energy imported (kWh).
- Battery degradation proxy cost (BDT).
- Runtime and solve failures for optimization policies.

### Regret

For each scenario:

``` text
cost_regret = policy_total_cost - oracle_total_cost
critical_outage_regret =
    policy_critical_energy_not_served
    - oracle_critical_energy_not_served
```

Oracle regret can be negative only if the oracle implementation or
accounting is inconsistent, or if the oracle objective differs.
Investigate rather than silently clipping negative values.

Report mean, median, standard deviation, 90th/95th percentile, worst
case, and confidence intervals where appropriate. Show the distribution,
not only a single average.

## 7. Objective-function design

A policy may optimize an objective such as:

``` text
minimize:
    expected operating cost
  + critical_unserved_energy_penalty
  + optional noncritical_unserved_energy_penalty
  + optional risk term
```

The risk term could be CVaR or another documented tail-risk measure. Do
not add a complicated risk metric until the deterministic model and
P1/P2 comparisons are working.

Penalty values are normative assumptions, not physical facts. Show
sensitivity to them. Consider reporting a Pareto curve between cost and
critical energy not served rather than selecting one arbitrary penalty
and calling it universally optimal.

## 8. Statistical comparison

For paired comparisons, calculate per-scenario differences: - P3 cost
minus P1 cost. - P3 critical energy not served minus P1. - P3 cost
regret and outage regret.

Use paired bootstrap confidence intervals or another suitable paired
method. Explain the sampling unit (scenario/day/episode). Do not treat
correlated hourly points as independent samples.

Report whether P3 improves reliability at higher cost, reduces cost
without worsening reliability, or improves both. Do not claim a policy
is superior if it only wins under one narrow parameter setting.

## 9. Sensitivity analysis

At minimum vary: - Battery capacity. - Battery inverter power. - Initial
SOC. - SOC minimum/maximum. - Generator rating. - Generator fuel
consumption. - Diesel price. - Grid tariff. - Battery degradation
proxy. - Grid-stress-to-site-outage mapping. - Critical-load fraction. -
Forecast error magnitude. - Unserved-energy penalty / risk aversion.

The goal is to identify which conclusions remain stable and which depend
heavily on assumptions.

## 10. Ablation tests

Useful ablations: - P3 with uncertainty scenarios removed (should
approach a deterministic policy). - P3 with no reserve/risk term. - P3
with perfect forecasts versus realistic forecasts. - P3 with grid-stress
conditioning disabled. - Alternative scenario persistence assumptions.

Ablation results help show what part of the method contributes to
performance.

## 11. Required plots

1.  Historical PGCB variables and data-quality gaps.
2.  Validated grid-stress feature over time.
3.  Synthetic grid-availability traces by stress regime.
4.  Small-business demand profile, critical vs non-critical.
5.  Example dispatch timeline: grid, battery, generator, load, SOC.
6.  Cost vs critical energy not served scatter or Pareto plot.
7.  Policy metric distributions across test scenarios.
8.  Regret distributions.
9.  Sensitivity/tornado plot for key assumptions.
10. One failure-case timeline where the uncertainty-aware policy
    performs poorly.

Every plot must state whether values are observed, derived, assumed, or
simulated.

## 12. Minimum result standard

A credible result must: - Compare all policies on the same held-out
scenarios. - Include uncertainty intervals or distributions. - Include
at least one failure case. - Include sensitivity to site-outage mapping
and fuel/battery assumptions. - Disclose the oracle’s perfect future
knowledge. - Avoid claiming that synthetic results prove real-world
savings. - Include reproducible code, configuration, and seeds.
