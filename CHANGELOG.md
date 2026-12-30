# Changelog

All notable changes to GridForge (GridTwin BD) are documented in this file.
Every phase gate sign-off and assumption change is recorded here alongside config and doc updates.

## [0.1.0] - 2026-12-30

### Added
- **Phase 0 (Level 0 Scaffold):** Initialized repository layout (`src/gridtwin/`, `configs/`, `data/`, `docs/`, `notebooks/`, `reports/`, `tests/`).
- Archived the consolidated handover note and specification documents under `docs/`.
- Added structured YAML configuration templates (`configs/base_case.yaml`, `configs/stress_scenarios.yaml`, `configs/experiment.yaml`) with explicit units, evidence categories, rationales, and sensitivity ranges.
- Added `pyproject.toml`, `.gitignore`, `requirements.txt`, and initial scaffold unit tests (`tests/test_scaffold.py`).
- **Phase 1 (Level 1 Data Audit — Gate Passed):**
  - Downloaded immutable PGCB Hourly Generation Dataset archive (UCI ID 1175, DOI `10.24432/C59P6V`) via `src/download_pgcb.py` and recorded SHA-256 checksums.
  - Built reproducible offline audit script `src/audit_pgcb.py` and generated `reports/data_provenance.md`, `reports/pgcb_audit.md`, `reports/pgcb_column_dictionary.csv`, `reports/pgcb_quality_summary.csv`, `reports/figures/01_pgcb_audit_overview.png`, and `data/processed/pgcb_audited.csv`.
  - Resolved demand-semantics stop condition: `demand_mw` behaves as unconstrained generation-end demand (`load_shedding / (demand_mw - generation_mw)` median = `0.9545`), confirming a transparent national grid-stress feature is defensible once extreme entry-typo rows are flagged.
  - Set chronological split dates in `configs/experiment.yaml` (`train_start: 2022-01-01`, `val_start: 2023-07-01`, `test_start: 2024-07-01`).
