# 02 — Small-Business Hybrid Backup Simulation Specification

## 1. Purpose and boundary

Model one hypothetical small business supplied by: - Utility grid. -
Battery energy storage system (BESS). - Diesel generator.

The model is an hourly energy-management simulation. It is not an
electrical power-flow model and does not represent voltage, frequency,
protection coordination, phase imbalance, power factor, harmonics, or
equipment transient behaviour.

## 2. Initial site archetype

Use a generic small shop/office operating approximately 09:00–22:00.
This is a synthetic archetype, not measured consumption from a named
business.

### Provisional parameters

| Parameter                                 |                                    Initial value | Status                                                           |
|-------------------------------------------|-------------------------------------------------:|------------------------------------------------------------------|
| Time step                                 |                                           1 hour | Fixed experiment design                                          |
| Operating window                          |                                      09:00–22:00 | Assumption                                                       |
| Average active load during business hours |                                       about 3 kW | Assumption; profile must be generated                            |
| Peak load                                 |                                       about 6 kW | Assumption                                                       |
| Critical load                             |                                     about 1.2 kW | Assumption; subset of total load                                 |
| Battery nominal capacity                  |                                           12 kWh | Scenario assumption                                              |
| Battery SOC lower bound                   |                                              20% | Assumption                                                       |
| Battery SOC upper bound                   |                                              90% | Assumption                                                       |
| Battery inverter power                    |                                             5 kW | Assumption                                                       |
| Charge efficiency                         |                                              95% | Assumption                                                       |
| Discharge efficiency                      |                                              95% | Assumption                                                       |
| Generator rated output                    |                                             5 kW | Assumption                                                       |
| Generator minimum on-time                 |                                           1 hour | Simplification                                                   |
| Generator startup delay                   |                                0 in hourly model | Simplification; no sub-hour resolution                           |
| Grid import limit                         | configurable; initially sufficient for site peak | Assumption                                                       |
| Grid tariff                               |                                     configurable | Must be validated for a real tariff category                     |
| Diesel price                              |                                     configurable | Scenario input; verify source/date if called Bangladesh-specific |
| Generator fuel curve                      |                                     configurable | Must be sourced or varied in sensitivity analysis                |
| Battery degradation cost                  |                    configurable ৳/kWh throughput | Proxy, not warranty-life prediction                              |

Do not call these values industry-standard or measured. Keep them in one
configuration file with a `source_or_rationale` field.

## 3. Time and units

Use hourly intervals, with: - Power in kW. - Energy in kWh. - Battery
state of charge (SOC) as a fraction from 0 to 1. - Fuel in litres. -
Money in BDT (৳). - Time in local Bangladesh time only if the source
timestamps support that interpretation; retain original timestamps and
timezone metadata.

For a one-hour interval, average kW numerically equals kWh over that
interval. Keep power and energy variables named distinctly.

## 4. Demand model

Create three demand series: - `critical_load_kw[t]` -
`noncritical_load_kw[t]` -
`total_load_kw[t] = critical_load_kw[t] + noncritical_load_kw[t]`

Critical demand is a subset of the business’s total demand, not
additional demand.

Initial daily shape: - Closed hours: low standby demand, unless the
scenario specifies zero. - Opening ramp: demand increases before/at
opening. - Business hours: variable load with a morning, afternoon, or
evening pattern. - Closing: load falls toward standby.

Add controlled day-to-day variation and optional temperature/cooling
sensitivity only if it can be implemented transparently. Record the
random seed.

The first version should use a deterministic base profile plus seeded
noise. Generate a separate critical-load profile and ensure it never
exceeds total load.

## 5. Grid availability model

`grid_available[t]` is a binary synthetic site-level input (1 = grid
supply available, 0 = unavailable). Optionally add `grid_capacity_kw[t]`
to model a constrained but not fully unavailable grid.

The site-level availability trace must be generated from a documented
scenario model informed by historical national stress. It is not
directly observed in PGCB/BPDB data.

Preserve outage persistence. A block-bootstrap or regime-conditioned
Markov process is preferable to independent hourly coin flips. Compare
low-, medium-, and high-stress mappings.

## 6. Battery model

State variable: - `soc_kwh[t]`, bounded by `soc_min_kwh` and
`soc_max_kwh`.

For a one-hour interval: - Charging input power is limited by inverter
rating and available grid/generator surplus. - Discharging output power
is limited by inverter rating and available load. - Charge/discharge
efficiencies are applied consistently. - Simultaneous charging and
discharging is prohibited.

Example energy update:

``` text
if charging:
    soc_next = soc_now + charge_power_kw * dt_hours * eta_charge
if discharging:
    soc_next = soc_now - discharge_power_kw * dt_hours / eta_discharge
```

The resulting SOC must be clamped only for numerical tolerance. If a
requested action violates a bound, the controller must be corrected or
the action curtailed; do not hide infeasibility by silently clipping
large violations.

Round-trip efficiency for 95% charge and 95% discharge efficiency is
approximately 90.25%.

Battery degradation can initially be represented by:
`degradation_cost = battery_throughput_kwh * degradation_cost_per_kwh`.
Define throughput consistently, preferably charge energy plus discharge
energy or discharged energy only, and keep that definition fixed across
policies.

## 7. Generator model

State variables: - `generator_on[t]` - `generator_runtime_hours` -
`generator_start_count`

Constraints: - Output between zero and rated power when on. - Output
zero when off. - Minimum on-time is respected. - Generator cannot
provide more than its rating. - Fuel use depends on output and runtime
through a configurable fuel curve.

For the first prototype, a linear fuel curve may be used:
`fuel_litres = generator_energy_kwh * litres_per_kwh`. This is a
transparent simplification, not a precise diesel-generator performance
model. Later, replace it with a sourced piecewise curve if credible data
is available.

A generator with a minimum stable loading constraint may be introduced
later. Do not add it until the simple model is validated.

## 8. Energy balance and load priority

At every time step, total supplied energy must not exceed available
sources or equipment limits.

Dispatch priority for unmet demand: 1. Critical load. 2. Non-critical
load.

Record separately: - `critical_energy_not_served_kwh` -
`noncritical_energy_not_served_kwh`

The controller must not claim that all demand was served when source
capacity is insufficient. Any unmet energy must be explicitly recorded.

Grid import, generator output, battery discharge, and battery charge
must be accounted for in the energy balance. Avoid double-counting
generator energy used to serve load and charge the battery.

## 9. Cost model

Total operating cost:

``` text
total_cost =
    grid_energy_cost
  + diesel_fuel_cost
  + battery_degradation_cost
  + generator_start_cost_if_used
  + unserved_energy_penalty_if_used
```

Report physical cost components separately. If an unserved-energy
penalty is used to rank policies, disclose its value and run sensitivity
analysis. Do not hide a large penalty inside an unexplained total.

Grid tariff should be a configurable time-of-use or flat rate. Do not
hardcode a tariff until the correct customer category, effective date,
demand charge, VAT/tax treatment, and billing assumptions are verified.
The first simulation may use a labelled illustrative tariff.

Generator fuel price and fuel curve must be configurable. State the date
and source for any value called current or Bangladesh-specific.

Battery degradation cost is an economic proxy. It must not be presented
as a precise estimate of replacement cost or cycle life.

## 10. Initial P1 baseline controller

P1 is a deterministic fixed-threshold rule. It must not use future
information or forecast uncertainty.

Initial rule: 1. If grid is available, serve load from grid up to the
import limit. 2. If grid is available and SOC is below a configured
charge target, charge from remaining grid capacity, without exceeding
battery charge power or SOC maximum. 3. If grid is unavailable,
discharge battery to serve load, subject to inverter power and SOC
minimum. 4. If the grid is unavailable and SOC reaches the 25%
generator-start threshold, start the generator. 5. When the generator is
on, serve load subject to generator capacity; if spare output and SOC
headroom exist, charging may be allowed only if explicitly enabled in
the configuration. 6. When grid returns, transfer to grid and stop the
generator subject to minimum runtime. Define where surplus generator
output goes during a required minimum runtime. 7. If available sources
cannot meet all demand, serve critical load first and record unmet
critical and non-critical energy.

The rule needs an exact transition table and unit tests before it is
accepted. The 25% threshold is an initial tunable assumption, not an
optimized value. Do not tune it on the final test set.

## 11. Required model invariants

Unit tests must verify: - SOC never falls below minimum or exceeds
maximum. - Battery charge/discharge power never exceeds inverter
limits. - Battery never charges and discharges simultaneously. -
Generator output never exceeds rating. - Generator output is zero when
off. - Grid import never exceeds grid import limit. - Critical and
non-critical unmet energy are non-negative. - Critical load is always a
subset of total load. - Energy balance closes within a defined numerical
tolerance. - No policy uses future realized values except the oracle. -
Identical scenario and policy inputs produce identical outputs with the
same seed.

## 12. Configuration management

Store parameters in `configs/base_case.yaml` or JSON. Include: -
Parameter name. - Value. - Unit. - Category (measured, derived,
assumption, scenario). - Source/rationale. - Sensitivity range.

Do not scatter assumptions through source code. Each experiment must
save a copy/hash of its configuration.
