---
description: Standing project rules for GridForge — auto-update the Bangla Master Guide PDF on every website change, preserve UI/CSP/branding standards, and protect frozen scientific runs.
---

# GridForge Workspace Rules

## 1. Auto-Update Bangla Master Guide PDF (No Permission Needed)
- Whenever **any** website content, UI layout, section, chart, table, or metric (`src/dashboard/**`, `site/**`, `reports/figures/**`) is added, changed, or updated:
  1. Rebuild the site and styleguide (`python src/build_dashboard.py` and `python src/build_styleguide.py`).
  2. Update any affected Bangla explanation, screenshot target, or glossary entry in `src/build_bangla_guide.py`.
  3. **Automatically** run `python src/build_bangla_guide.py` (using `.venv\Scripts\python.exe` on Windows; `_capture_ui_screenshots()` defaults to `force_refresh=True`) so `docs/GridForge_Complete_Guide_Bangla.pdf` stays 100% synced with fresh screenshots — **do not ask permission first**.
  4. Visually inspect any newly modified PDF pages before reporting completion.

## 2. Brand, URL & UI Contract
- **Sole project name:** `GridForge` (`gridforge`). Never introduce `GridTwin` anywhere except negative test assertions.
- **Primary live URL:** `https://gridforge-flax.vercel.app/` (deployed strictly from the whitelisted `site/` directory; raw `reports/experiment_results/` must stay unserved).
- **Theme default:** Light Mode (`data-theme="light"`) default with Dark Mode toggle persisted in `localStorage`.
- **Two-layer copy style:** Use plain, topic-first English in top navigation, section headings, and lead prose; keep commit SHAs, run IDs, SHA-256 prefixes, and RNG seeds inside collapsible provenance drawers and the footer.
- **Strict CSP:** `script-src 'self'` and `style-src 'self'` — zero inline `style=` or `on*=` attributes in generated HTML or JS templates.

## 3. Scientific Immutability & Honesty
- Never edit frozen files inside `data/raw/`, `reports/experiment_results/run_b160db1a/`, `reports/experiment_results/v1_3_exploratory/`, `reports/experiment_results/v1_5_research/`, `reports/experiment_results/run_ca654341/`, or frozen v1.1 configs (`configs/base_case.yaml`, `configs/stress_scenarios.yaml`, `configs/experiment.yaml`).
- Always keep site-level outages clearly labeled as **synthetic scenarios** conditioned on observed PGCB national grid-stress data (UCI ID 1175), and report negative results honestly.

## 4. Verification Before Finishing Edits
- Run:
  - `ruff check .`
  - `ruff format --check .`
  - `pytest -v`
- Keep `claims.json` as the single source of truth for headline dashboard metrics (avoid hardcoding `*.XX BDT` benchmark claims in `src/dashboard/assets/template.html`).
