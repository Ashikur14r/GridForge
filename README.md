# GridForge

Open-source Python simulation benchmark for backup-power scheduling (utility grid, battery energy storage, and diesel generator) at a **hypothetical** small business in Bangladesh.

## Current Project Status (v1.2 Live)
- **Complete & Deployed:** Phases 0–8 complete — PGCB hourly dataset audited (`92,650` rows, `2015-04-19`–`2025-06-17`), causal stress features, 9-family synthetic outage generator, Willans-line physics simulator (`v1.1.0`), 7 dispatch policies, frozen held-out run (`run_b160db1a`, commit `f8ab08d`, `135` unseen scenarios, `0` solver failures), block-aware cluster bootstrap check (`block_bootstrap_check.csv`), and Light-Mode interactive dashboard.
- **Live URLs:** [Vercel Primary](https://gridforge-ashikur3.vercel.app) · [GitHub Pages Mirror](https://ashikur14r.github.io/GridForge/) · Offline copy: `reports/index.html`.
- **Headline Honest Findings (`run_b160db1a`):**
  - `P3_stoch_mpc` vs. `P2_det_mpc` (**H2 Confirmed**): `-189.21 BDT` average total objective (block-aware 95% CI `[-237.15, -130.96]`, exceeds `25 BDT` practical threshold).
  - `P3_stoch_mpc` vs. `P1b_tuned_30` (**H1 Not Confirmed on mean**): `+32.74 BDT` average total objective (`+25.20 BDT` adjusted operating cost; P3 wins `55.6%` of individual scenarios but trails on mean due to rare extreme bursts such as the `+775.01 BDT` failure case).
  - **24 kWh Sensitivity Caveat (`N = 18`):** Observed `+17.02 BDT` advantage for P3 is below the pre-registered `25 BDT` practical bar with no saved CI; directional clue only.

## Architecture Overview
```mermaid
flowchart LR
    A["PGCB Hourly Data\n(UCI ID 1175, Observed)"] --> B["Data Audit\nsrc/audit_pgcb.py"]
    B --> C["Causal Stress Features\nTrain-Only Quantiles"]
    C --> D["24h Block Resampler\n9 Synthetic Outage Families"]
    D --> E["Hourly Physics Simulator\nGrid + BESS + Diesel"]
    F["7 Dispatch Policies\nP1/P1b/P1c, P2, P3, P3-Mis, P4(LB)"] --> E
    E --> G["Evaluation & Block-Aware CIs\nrun_b160db1a CSVs + Check"]
    G --> H["Interactive Dashboard\nreports/index.html (Light Mode)"]
```

## Research Question
Under identical demand, equipment, tariff, fuel-cost, and grid-availability scenarios, does an uncertainty-aware backup dispatch policy (`P3`) reduce total objective and critical energy not served compared with fixed-threshold (`P1`), validation-tuned (`P1b`), time-aware (`P1c`), and deterministic-forecast (`P2`) policies, benchmarked against a perfect-information lower-bound oracle (`P4`)?

## Scope and Honest Limits
- **Synthetic site outages:** [PGCB hourly data (UCI ID 1175)](https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)) provides historical grid-stress context. BPDB daily data is a supporting cross-check reference and was not fed into `run_b160db1a`. All site-level outages are synthetic scenarios. No result may be described as a measured outage or real-world savings at a real shop.
- **Not a controller or predictor:** GridForge is not a national digital twin, not a real-time controller, and not a feeder-level outage predictor. It must never be connected to real electrical equipment.
- **Operating cost only:** Results compare operating costs and unserved-energy penalties for fixed equipment, not capital payback.
- **Evidence labels:** Every number, table, and chart carries one explicit label: `observed source data`, `derived feature`, `engineering assumption`, `scenario parameter`, or `simulation result`.

## Quickstart & Clean Installation
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps
pytest -v
ruff check src tests
```

## Reproducing Every Published Figure & Artifact
| Artifact / Figure | Exact Command | Output Path |
| --- | --- | --- |
| Raw PGCB Excel Archive | `python src/download_pgcb.py` | `data/raw/pgcb_uci_1175/` *(gitignored)* |
| Figure `01` & PGCB Audit | `python src/audit_pgcb.py` | `reports/pgcb_audit.md`, `reports/figures/01_pgcb_audit_overview.png` |
| Figures `02`–`04` (Stress & Synthetic Traces) | `python src/build_phase2_diagnostics.py` | `reports/figures/02_*.png` – `04_*.png` |
| Frozen Held-Out Run + Figures `05`–`10` | `python src/run_heldout_experiment.py` | `reports/experiment_results/run_b160db1a/`, `reports/figures/06`–`10` |
| Re-render Figures `06`–`10` from Saved CSVs | `python src/replot_results.py` | `reports/figures/06_*.png` – `10_*.png` |
| Block-Aware Bootstrap Check | `python src/block_bootstrap_check.py` | `reports/experiment_results/run_b160db1a/block_bootstrap_check.csv` |
| Offline Interactive Dashboard | `python src/build_dashboard.py` | `reports/index.html` |

## Repository Layout
- `configs/` — YAML configuration files (`base_case.yaml`, `stress_scenarios.yaml`, `experiment.yaml`) with units, categories, sources, and sensitivity ranges.
- `data/` — `raw/` (read-only downloaded datasets, excluded from Git), `processed/`, `synthetic/`.
- `docs/` — [Project Handover Note](docs/GridForge_Project_Handover_Note.md), [Pre-Registration](docs/PREREGISTRATION.md), [Hackathon Pitch](docs/HACKATHON_PITCH.md), and historical `archive/`.
- `reports/` — Data provenance, PGCB audit reports, `FINAL_REPORT.md`, `index.html`, figures, and frozen experiment outputs.
- `src/gridforge/` — Modular package (`data`, `features`, `scenarios`, `simulation`, `policies`, `evaluation`, `visualization`).
- `tests/` — Unit, invariant, edge-case, leakage, statistical, and dashboard integrity tests.

## Key Links
- **Primary Live Dashboard (Vercel):** https://gridforge-ashikur3.vercel.app
- **GitHub Pages Mirror:** https://ashikur14r.github.io/GridForge/
- **Final Held-Out Report:** [reports/FINAL_REPORT.md](reports/FINAL_REPORT.md)
- **Hackathon Pitch & 3-Min Demo Script:** [docs/HACKATHON_PITCH.md](docs/HACKATHON_PITCH.md)
- **License:** MIT (`LICENSE`)
