# GridForge

[![CI](https://github.com/Ashikur14r/GridForge/actions/workflows/ci.yml/badge.svg)](https://github.com/Ashikur14r/GridForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12 | 3.14](https://img.shields.io/badge/python-3.12%20%7C%203.14-3776AB.svg)](pyproject.toml)
[![Live Dashboard](https://img.shields.io/badge/demo-live%20dashboard-0284c7.svg)](https://gridforge-flax.vercel.app)

Open-source Python simulation benchmark for backup-power scheduling (utility grid, battery energy storage, and diesel generator) at a **hypothetical** small business in Bangladesh.

![GridForge Benchmark Overview](site/og_card.png)

## 10-Second Summary (`run_b160db1a`, frozen `v1.1` physics · `v1.5.0` release)
- **`−189.21 BDT`** vs. Single-Forecast Planner (`P2`) — **Confirmed** (block-aware 95% CI `[-237.15, -130.96]`, Full CI ≥ 25 BDT).
- **`+32.74 BDT`** vs. Tuned Threshold Rule (`P1b`) — **Honest null on mean** (`+32.74 BDT` total objective, block-aware CI `[+19.12, +45.79]`; `+25.20 BDT` adjusted operating cost, block-aware CI `[+11.41, +37.58]`; mean ≥ 25 BDT, CI straddles), despite `P3` winning `55.6%` of individual scenarios.
- **`135` unseen scenarios · `0` solver failures** (drawn from `200` distinct days out of `338` eligible held-out PGCB 24h blocks, `2024-07-01` to `2025-06-17`).
- **24 kWh Sensitivity Caveat (`N = 18`):** Observed `+17.02 BDT` advantage for `P3` sat below `25 BDT`; **direction reversed and statistically significant at `N = 54` in `v1.3` Exp C** (`+32.91 BDT` in `P1b`'s favor, 95% CI `[+8.63, +61.42]` — refuted the `N = 18` flip, while the lower CI bound remains below the `25 BDT` practical threshold).

## v1.3 Exploratory Addendum (Pre-Registered at `c52e236`, Fresh Seeds)
Kept strictly separate from frozen `run_b160db1a` (`seed = 202699`). See [reports/V1_3_ADDENDUM_REPORT.md](reports/V1_3_ADDENDUM_REPORT.md) and [docs/PRICE_AND_EQUIPMENT_SOURCES.md](docs/PRICE_AND_EQUIPMENT_SOURCES.md):
- **Val Tuning (`N = 27`, `val_seed = 202701`):** `P3_base` selected by pre-registered guardrail (`P3_h24_cvar25` had lower obj. `2518.27` vs `2525.25` but missed `crit_ens ≤ base + 0.005` by `0.0015 kWh`, so it ran as a secondary exploratory arm).
- **Exp A (`N = 54`, `seed = 202703`, v1.1 prices):** Replicates frozen null (`P3_base − P1b = +38.65 BDT`, CI `[+14.19, +65.83]`); `P3_h24_cvar25 − P3_base = −2.06 BDT` (CI `[−21.08, +15.39]`, n.s.).
- **Exp B (`N = 54`, cited Dec 2026 Bangladesh prices: `16.13 BDT/kWh` incl. 5% VAT + `135.00 BDT/L` diesel):** `P1b`'s lead **widens** (`P3_base − P1b = +45.22 BDT`, CI `[+18.29, +75.00]`).
- **Exp C (`N = 54`, `seed = 202704`, `24 kWh` battery):** **Refutes** the `N = 18` apparent flip (`P3_base − P1b = +32.91 BDT`, CI `[+8.63, +61.42]`; `P3_h24_cvar25 − P1b = +63.07 BDT`, Full CI ≥ 25 BDT). **0 solver failures** across all 4 stages.

## v1.5 Research & Modeling Cycle (Fresh Seeds `202801–202815`)
See [reports/V1_5_RESEARCH_REPORT.md](reports/V1_5_RESEARCH_REPORT.md) and [docs/PREREGISTRATION_V1_5_RESEARCH.md](docs/PREREGISTRATION_V1_5_RESEARCH.md) — frozen `run_b160db1a` and `v1_3_exploratory` remain untouched (`0` core and `0` exact-recourse solver failures):
- **Recourse Integrality Gap (Study 2):** Relaxing recourse binaries (`k ≥ 1`) added **`+32.19 BDT`** mean gap vs. exact-recourse MILP (`3.5×` faster) — explaining a major share of the frozen `P3 − P1b` deficit.
- **Post-Hoc Tail-Guarded Hybrid `P3_hybrid` (Study 5, `SOC ≤ 0.30`):** Designed after seeing `P3_base` lose to `P1b` in `run_b160db1a`, then tested on fresh `N = 54` sets — beat `P3_base` by **`−25.54 BDT`** (v1.1) and **`−34.59 BDT`** (Dec 2026), narrowing the gap vs `P1b` to `+5.45` / `+4.58 BDT` (CIs include `0`; close to `P1b`, not better).
- **5-Seed `P1b` Stability (Study 4):** `0.30` ranked #1 across `5 × 27 = 135` validation runs (`2,550.07 BDT`, `0.0000 kWh` crit ENS).
- **Upgraded `N = 54` Sweeps, Archetypes & Payback Formula Estimate (Studies 6–8):** `6 kWh` cut `P1b` crit ENS `0.0936 → 0.0004 kWh` (`99.6%`, obj `−11.65 BDT`, CI crosses `0`); `P1b` led `Pharmacy` (`+76.17`), `Restaurant` (`+44.66`), and `168h` (`+162.04`, `+23.15 BDT/day` as the initial `70%` SOC buffer wears off across multi-day cycling). Study 8 is an **analytical formula estimate (not simulator output)** using hand-set battery-coverage shares (`3.25 yr` base → `4.22 yr` at `−20 pp` share for `3 h/day` outages).

## Architecture Overview
```mermaid
flowchart LR
    A["PGCB Hourly Data\n(UCI ID 1175, Observed)"] --> B["Data Audit\nsrc/audit_pgcb.py"]
    B --> C["Causal Stress Features\nTrain-Only Quantiles"]
    C --> D["24h Block Resampler\n9 Synthetic Outage Families"]
    D --> E["Hourly Physics Simulator\nGrid + BESS + Diesel"]
    F["7 Dispatch Policies\nP1/P1b/P1c, P2, P3, P3-Mis, P4(LB)"] --> E
    E --> G["Evaluation & Block-Aware CIs\nrun_b160db1a CSVs + Check"]
    G --> H["Interactive Dashboard\nsite/index.html + research.html"]
```

## Research Question
Under identical demand, equipment, tariff, fuel-cost, and grid-availability scenarios, does an uncertainty-aware backup dispatch policy (`P3`) reduce total objective and critical energy not served compared with fixed-threshold (`P1`), validation-tuned (`P1b`), time-aware (`P1c`), and deterministic-forecast (`P2`) policies, benchmarked against a perfect-information lower-bound oracle (`P4`)?

## Scope and Honest Limits
- **Synthetic site outages:** [PGCB hourly data (UCI ID 1175)](https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)) provides historical grid-stress context. BPDB daily data is a supporting cross-check reference and was not fed into `run_b160db1a`. All site-level outages are synthetic scenarios. No result may be described as a measured outage or real-world savings at a real shop.
- **Not a controller or predictor:** GridForge is not a national digital twin, not a real-time controller, and not a feeder-level outage predictor. It must never be connected to real electrical equipment.
- **Total Objective vs. Operating Cost:** Headline comparisons evaluate operating cost (grid + diesel + battery wear + generator starts) + terminal battery valuation + unserved-energy penalties for fixed equipment; Study 8's 10-year CAPEX/payback table is an **analytical formula estimate (not simulator output)** using hand-set battery-coverage shares, not verified shop payback.
- **Evidence labels:** Every assumption, parameter, and headline metric carries an explicit evidence label (`observed source data`, `derived feature`, `engineering assumption`, `scenario parameter`, or `simulation result`); all benchmark figures and tables are labeled `simulation_result` evaluated on `scenario_parameter` inputs anchored to `observed_source_data`.

## Quickstart & Clean Installation

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e . --no-deps
pytest -v
ruff check src tests
```

**Linux / macOS (Bash/Zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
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
| v1.3 Exploratory Addendum | `python src/run_v1_3_exploratory.py` | `reports/experiment_results/v1_3_exploratory/`, `reports/V1_3_ADDENDUM_REPORT.md`, `reports/figures/11_*.png` |
| v1.5 Research Cycle (Studies 1–8) | `python src/run_v1_5_research.py` | `reports/experiment_results/v1_5_research/`, `reports/V1_5_RESEARCH_REPORT.md`, `reports/figures/12_*.png` |
| Offline & Production Dashboard + Social Preview Card | `python src/build_dashboard.py` | `site/index.html`, `site/research.html`, `site/assets/`, `site/gridforge_offline.html`, `site/og_card.png` |
| Visual Design System Gallery | `python src/build_styleguide.py` | `docs/styleguide.html` (standalone; reuses the dashboard stylesheet) |
| A-to-Z Bangla Master Guide PDF | `python src/build_bangla_guide.py` | `docs/GridForge_Complete_Guide_Bangla.pdf` |

## Repository Layout
- `configs/` — YAML configuration files (`base_case.yaml`, `stress_scenarios.yaml`, `experiment.yaml`, `v1_5_research.yaml`) with units, categories, sources, and sensitivity ranges.
- `data/` — `raw/` (read-only downloaded datasets, excluded from Git), `processed/`, `synthetic/`.
- `docs/` — [Design System Guide](docs/DESIGN_SYSTEM.md) + [Visual Styleguide](docs/styleguide.html), [Bangla Master Guide PDF](docs/GridForge_Complete_Guide_Bangla.pdf), [Project Handover Note](docs/GridForge_Project_Handover_Note.md), [Pre-Registration](docs/PREREGISTRATION.md), [Hackathon Pitch](docs/HACKATHON_PITCH.md), and historical `archive/`.
- `site/` — Whitelisted public Vercel deployment directory (`index.html`, `research.html`, hashed `assets/`, standalone `gridforge_offline.html`, `og_card.png`, SEO files). Raw experiment data in `reports/experiment_results/` is tracked in Git for reproducibility and not served by Vercel.
- `src/gridforge/` — Modular package (`data`, `features`, `scenarios`, `simulation`, `policies`, `evaluation`, `visualization`).
- `tests/` — Unit, invariant, edge-case, leakage, statistical, and dashboard integrity tests.

## Key Links & Citation
- **Primary Live Dashboard (Vercel):** https://gridforge-flax.vercel.app *(100% offline single-file backup: `site/gridforge_offline.html`)*
- **Final Held-Out Report (`run_b160db1a`):** [reports/FINAL_REPORT.md](reports/FINAL_REPORT.md)
- **v1.3 Exploratory Addendum Report:** [reports/V1_3_ADDENDUM_REPORT.md](reports/V1_3_ADDENDUM_REPORT.md)
- **v1.5 Research Cycle Report:** [reports/V1_5_RESEARCH_REPORT.md](reports/V1_5_RESEARCH_REPORT.md)
- **Pre-Registration:** [docs/PREREGISTRATION.md](docs/PREREGISTRATION.md) · [v1.3 Addendum Pre-Registration](docs/PREREGISTRATION_V1_3_ADDENDUM.md) · [v1.5 Research Pre-Registration](docs/PREREGISTRATION_V1_5_RESEARCH.md)
- **Bangla Master Guide (A-to-Z PDF):** [docs/GridForge_Complete_Guide_Bangla.pdf](docs/GridForge_Complete_Guide_Bangla.pdf)
- **Hackathon Pitch & 3-Min Demo Script:** [docs/HACKATHON_PITCH.md](docs/HACKATHON_PITCH.md)
- **Design System:** [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) · [Visual Styleguide](docs/styleguide.html) ("Quiet Precision" — tokens, components, do/don't)
- **Citation:** See [CITATION.cff](CITATION.cff) · **License:** MIT (`LICENSE`) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md)
