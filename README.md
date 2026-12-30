# GridForge

Open-source Python simulation benchmark for backup-power scheduling (utility grid, battery energy storage, and diesel generator) at a **hypothetical** small business in Bangladesh.

## Research Question
Under identical demand, equipment, tariff, fuel-cost, and grid-availability scenarios, does an uncertainty-aware backup dispatch policy (`P3`) reduce total operating cost and critical energy not served compared with fixed-threshold (`P1`), validation-tuned (`P1b`), time-aware (`P1c`), and deterministic-forecast (`P2`) policies, benchmarked against a perfect-information lower-bound oracle (`P4`)?

## Scope and Honest Limits
- **Synthetic site outages:** National PGCB hourly and BPDB daily datasets provide historical grid-stress context only. All site-level outages are synthetic scenarios. No result may be described as a measured outage or real-world savings at a real shop.
- **Not a controller or predictor:** GridForge is not a national digital twin, not a real-time controller, and not a feeder-level outage predictor. It must never be connected to real electrical equipment.
- **Operating cost only:** Results compare operating costs for fixed equipment, not capital payback.
- **Evidence labels:** Every number, table, and chart carries one explicit label: `observed source data`, `derived feature`, `engineering assumption`, `scenario parameter`, or `simulation result`.

## Repository Layout
- `configs/` — YAML configuration files (`base_case.yaml`, `stress_scenarios.yaml`, `experiment.yaml`) with units, categories, sources, and sensitivity ranges.
- `data/` — `raw/` (read-only downloaded datasets, excluded from Git), `processed/`, `synthetic/`.
- `docs/` — [Project Handover Note](docs/GridForge_Project_Handover_Note.md) and archived specification files.
- `reports/` — Data provenance, PGCB audit reports, column dictionary, quality summary, and experiment outputs.
- `src/gridforge/` — Modular package (`data`, `features`, `scenarios`, `simulation`, `policies`, `evaluation`, `visualization`).
- `src/audit_pgcb.py` — Reproducible Phase 1 dataset audit script.
- `tests/` — Unit, invariant, edge-case, and leakage tests.

## Quickstart & Reproducibility
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps
pytest

# Reproduce end-to-end from raw PGCB data:
python src/download_pgcb.py
python src/audit_pgcb.py
python src/run_heldout_experiment.py
python src/build_dashboard.py
```

## Key Outputs
- **Primary Live Dashboard (Vercel):** https://gridforge-ashikur3.vercel.app
- **GitHub Pages Mirror:** https://ashikur14r.github.io/GridForge/ *(auto-deployed via `.github/workflows/pages.yml`; 100% offline local backup: `reports/index.html`)*
- **Final Held-Out Report (v1.1):** `reports/FINAL_REPORT.md` (run `run_b160db1a`, commit `f8ab08d`)
- **Offline Interactive Demo Dashboard:** `reports/index.html` (self-contained, open directly in any browser; reads strictly from saved `reports/experiment_results/run_b160db1a/` outputs)
- **Pre-Registration & Audit:** `docs/PREREGISTRATION.md`, `reports/pgcb_audit.md`, `reports/data_provenance.md`
- **Hackathon Pitch Guide:** `docs/HACKATHON_PITCH.md`
- **License:** MIT (`LICENSE`)
