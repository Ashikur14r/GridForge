# GridForge — Project Handover Pack

> **Historical Archive Notice (v0.1):** Pre-implementation specification preserved for provenance only. For current implemented status (v1.2), live results, and reproduction instructions, see the root [README.md](../../README.md) and [reports/FINAL_REPORT.md](../../reports/FINAL_REPORT.md).

**Project status:** Research design and implementation specification (historical v0.1 snapshot — superseded by live v1.2 implementation).  
**Version:** 0.1  
**Date:** 30 December 2026  
**Primary audience:** Student project team, technical mentors, judges,
and AI coding/research assistants.

## What this project is

GridForge is a reproducible simulation and evaluation project for
backup-power scheduling at a hypothetical small business in Bangladesh.
The simulated site has three energy sources or resources:

1.  Utility grid connection.
2.  Battery energy storage system (BESS).
3.  Diesel generator.

The project investigates whether dispatch decisions that account for
forecast uncertainty can reduce operating cost while protecting critical
loads, compared with a simple fixed-threshold controller.

**GridForge is not a national digital twin, a real-time grid control
system, or a feeder-level outage predictor.** National PGCB/BPDB data
will provide historical context for grid stress. Site-level grid
availability and outages will be generated as explicitly synthetic
scenarios. No result may be described as a measured outage at a real
shop.

## Research question

> Under the same demand, equipment, tariff, fuel-cost, and
> grid-availability scenarios, can an uncertainty-aware backup dispatch
> policy reduce operating cost and critical energy not served compared
> with a conventional fixed-threshold backup controller?

## Project boundary

### In scope

- Audit public Bangladesh electricity datasets.
- Construct a documented national grid-stress feature, only if the
  source variables support it.
- Generate synthetic grid-availability scenarios conditioned on
  historical grid-stress patterns.
- Simulate a small-business load with critical and non-critical demand.
- Model grid, battery, and diesel-generator constraints.
- Implement and compare fixed-rule, deterministic forecast-based,
  uncertainty-aware, and perfect-information benchmark policies.
- Evaluate cost, reliability, fuel use, battery throughput, generator
  cycling, and regret.
- Provide a reproducible local demonstration and clear visualizations.

### Out of scope

- Controlling real electrical equipment.
- Predicting outages for a named shop, feeder, or neighbourhood.
- Claiming synthetic outages are historical events.
- Building a national power-grid digital twin.
- Claiming global novelty for stochastic optimization, MPC, or battery
  dispatch.
- Giving electrical installation advice or specifying a real
  installation design.

## Core experiment

| Item                 | Initial choice                                                                               |
|----------------------|----------------------------------------------------------------------------------------------|
| Facility             | Simulated small business (shop/office archetype)                                             |
| Backup configuration | Grid + battery + diesel generator                                                            |
| Time step            | 1 hour                                                                                       |
| Historical context   | PGCB hourly generation dataset; BPDB daily dataset for cross-checking                        |
| Baseline             | P1 fixed-threshold controller                                                                |
| Comparators          | P2 deterministic forecast policy; P3 uncertainty-aware policy; P4 perfect-information oracle |
| Evaluation           | Same held-out scenarios and same equipment/cost assumptions for every policy                 |
| Primary outcomes     | Total operating cost and critical energy not served                                          |
| Budget constraint    | Zero-cost/open-source-first; local execution preferred                                       |

## Important evidence labels

Every number and statement in the project must be labelled as one of:

- **Observed source data:** directly present in a cited public dataset.
- **Derived feature:** calculated from source data using a documented
  formula.
- **Engineering assumption:** selected for the simulation because no
  site-specific measurement exists.
- **Scenario parameter:** varied deliberately in sensitivity analysis.
- **Simulation result:** produced by the model; not an observed
  real-world outcome.

Do not mix these categories in charts or written claims.

## Current status and next action

The data sources have been identified, but the actual file-level audit
is still pending. The next task is to download the PGCB dataset, inspect
its documentation and schema, validate
timestamps/units/missingness/duplicates, and save an audit report. Do
not write the dispatch optimizer before this audit and the simulator
specification are reviewed.

See: - `01_DATA_AUDIT_PROTOCOL.md` - `02_SIMULATION_MODEL_SPEC.md` -
`03_EXPERIMENT_PROTOCOL.md` - `04_IMPLEMENTATION_AND_HANDOVER.md`

## Source starting points

- UCI PGCB Hourly Generation Dataset:
  https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset
- BPDB daily data paper/data record:
  https://data.mendeley.com/datasets/x7r7wdb39k/1
- Official tariff information must be checked against the applicable
  tariff order and consumer category before using a numerical tariff in
  a claimed Bangladesh-specific result.

Dataset metadata, versions, and licensing must be rechecked at download
time and recorded in the audit report.
