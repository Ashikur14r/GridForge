# 04 — Implementation Plan, Repository Contract, and AI Handover Rules

## 1. Recommended repository layout

``` text
gridforge/
├── README.md
├── configs/
│   ├── base_case.yaml
│   ├── stress_scenarios.yaml
│   └── experiment.yaml
├── data/
│   ├── raw/                 # immutable source files; do not commit large files
│   ├── processed/
│   └── synthetic/
├── docs/
│   ├── 01_DATA_AUDIT_PROTOCOL.md
│   ├── 02_SIMULATION_MODEL_SPEC.md
│   ├── 03_EXPERIMENT_PROTOCOL.md
│   └── 04_IMPLEMENTATION_AND_HANDOVER.md
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   └── 02_scenario_exploration.ipynb
├── reports/
│   ├── data_provenance.md
│   ├── pgcb_audit.md
│   └── experiment_results/
├── src/
│   └── gridforge/
│       ├── data/
│       ├── features/
│       ├── scenarios/
│       ├── simulation/
│       ├── policies/
│       ├── evaluation/
│       └── visualization/
├── tests/
├── requirements.txt
└── .gitignore
```

Keep raw datasets out of Git if they are large or redistribution terms
are unclear. Commit scripts, documentation, small synthetic fixtures,
and configuration files.

## 2. Implementation phases and gates

### Phase 0 — Freeze scope

- Confirm facility archetype and hybrid configuration.
- Accept the scope and limitations in the README.
- Keep all numerical assumptions in config. **Gate:** no hidden
  site-specific or measured-data claims.

### Phase 1 — Dataset audit

- Download source files.
- Record provenance and hashes.
- Inspect schema, definitions, units, timestamps, missingness,
  duplicates, ranges, and structural breaks.
- Decide whether a stress feature is defensible. **Gate:** reviewed
  audit report and column dictionary.

### Phase 2 — Synthetic site inputs

- Implement deterministic small-business demand profile.
- Separate critical and non-critical demand.
- Implement grid-availability scenario generation.
- Save random seeds and scenario metadata. **Gate:** scenarios are
  reproducible and clearly labelled synthetic.

### Phase 3 — Physical simulator

- Implement grid import, battery, generator, energy balance, load
  priority, costs, and state transitions.
- Add invariant tests. **Gate:** all tests pass and energy balance
  closes.

### Phase 4 — P1 baseline

- Implement exact fixed-threshold rule.
- Test edge cases: grid return during generator minimum runtime, empty
  battery, full battery, generator capacity shortfall, outage at
  opening, repeated outages. **Gate:** deterministic and reproducible P1
  results.

### Phase 5 — P2 forecast policy

- Define forecast inputs and horizon.
- Establish simple forecast baselines before complex ML.
- Ensure forecasts use only information available at decision time.
  **Gate:** no future-data leakage.

### Phase 6 — P3 uncertainty-aware policy

- Generate calibrated scenario sets.
- Implement rolling-horizon stochastic/scenario optimization.
- Start with a small horizon and few scenarios.
- Log solver status, objective, constraints, and fallback behaviour.
  **Gate:** feasible decisions, stable runtime, and documented failure
  handling.

### Phase 7 — P4 oracle and evaluation

- Implement hindsight benchmark under the same physical constraints.
- Run all policies on identical held-out scenarios.
- Calculate metrics, regret, paired comparisons, and sensitivity.
  **Gate:** fair comparison and complete reporting.

### Phase 8 — Demonstration interface

- Only after the model is stable, build charts or a small dashboard.
- Show scenario assumptions and policy decisions.
- Provide an exportable result summary. **Gate:** interface values trace
  back to saved experiment outputs.

## 3. Suggested technical stack

Start simple: - Python 3. - pandas, NumPy. - matplotlib or Plotly. -
pytest. - PyYAML or JSON for configuration. - SciPy or PuLP for
optimization; select one after checking the actual formulation and
solver availability.

Do not start with a React frontend, FastAPI service, database, cloud
deployment, or complex ML model. A reproducible Python CLI and notebook
are enough for the first scientific result. Add a frontend only if it
improves the final demonstration.

## 4. Minimum coding standards

- Use type hints for public functions.
- Keep data loading, scenario generation, simulation, policies, and
  evaluation separate.
- Use explicit units in variable names or docstrings.
- Avoid global mutable state.
- Use seeded random generators (`numpy.random.default_rng(seed)`).
- Save config, seed, code version, and scenario identifiers with every
  result.
- Log solver failures; never silently replace an infeasible action.
- Add tests for physical constraints and accounting.
- Keep a `CHANGELOG.md` or concise experiment log.

## 5. AI assistant / contributor instructions

Any AI or human contributor must follow these rules:

1.  Read all handover documents before changing the model.
2.  Do not invent dataset columns, units, tariff rates, generator fuel
    curves, or outage histories.
3.  Treat all provisional numerical values as assumptions until sourced
    or sensitivity-tested.
4.  Do not describe synthetic site outages as real Bangladesh shop
    outages.
5.  Do not claim GridForge controls the national grid or predicts local
    feeder outages.
6.  Do not write the optimizer before the data audit, simulator, and P1
    baseline pass their gates.
7.  Do not change the research question, site archetype, or equipment
    configuration without documenting the change.
8.  Do not compare policies on different scenarios or different cost
    assumptions.
9.  Do not let P2/P3 access future realized data; only P4 may use
    perfect future information.
10. Explain every modelling choice in plain language and add tests for
    it.
11. When changing an assumption, update the config, docs, and experiment
    version.
12. Report uncertainty and failure cases; do not cherry-pick favourable
    plots.

## 6. Current decision register

| Decision           | Current state                             | Notes                                 |
|--------------------|-------------------------------------------|---------------------------------------|
| Facility           | Small business                            | Confirmed by project owner            |
| Backup system      | Grid + battery + diesel generator         | Confirmed                             |
| Time step          | 1 hour                                    | Initial experiment design             |
| Historical context | PGCB hourly, BPDB daily cross-check       | Pending actual audit                  |
| Site outage data   | Not available                             | Use synthetic scenarios only          |
| Battery capacity   | 12 kWh                                    | Provisional assumption                |
| Inverter rating    | 5 kW                                      | Provisional assumption                |
| Generator rating   | 5 kW                                      | Provisional assumption                |
| Critical load      | 1.2 kW                                    | Provisional assumption                |
| Baseline           | Fixed SOC threshold, generator at 25% SOC | Provisional; formalize and test       |
| Tariff             | Configurable                              | Do not hardcode unverified rate       |
| Fuel curve         | Configurable                              | Source or sensitivity-test            |
| Optimizer          | Not started                               | Wait for audit and baseline simulator |

## 7. Open questions to resolve from evidence

- What are the exact PGCB column names, units, and definitions in the
  downloaded version?
- Does its demand variable mean served demand or unconstrained demand?
- What timestamp convention and timezone does the source use?
- Which data period is sufficiently complete for chronological testing?
- Can a defensible grid-stress feature be constructed?
- How should national stress regimes map to synthetic site-level outage
  scenarios?
- What tariff category is appropriate for the archetype, and what
  effective tariff schedule applies?
- What generator fuel curve can be sourced credibly?
- What critical-load penalty or reliability target is justified, and how
  sensitive are results to it?

## 8. Definition of done for the first research milestone

The project is ready to begin dispatch-optimizer work only when: -
Dataset audit is complete and reviewed. - Site demand and
grid-availability scenarios are reproducible. - Simulation equations and
constraints are implemented. - Energy-balance and component invariant
tests pass. - P1 baseline runs deterministically. - Baseline results are
saved with config and seeds. - The experiment protocol and held-out test
design are frozen.

Until then, the correct task is model/data validation, not adding AI
features or polishing the dashboard.
