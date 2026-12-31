# Contributing to GridForge

Thank you for helping improve GridForge!

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e . --no-deps
```

## Scientific & Repository Guardrails
1. **Frozen runs are immutable:** Never edit files inside `reports/experiment_results/run_b160db1a/`, `reports/experiment_results/v1_3_exploratory/`, `reports/experiment_results/run_ca654341/`, or `data/raw/`. Put new experiments in a new pre-registered directory with fresh seeds.
2. **Honest claims:** Never describe synthetic site outages as measured real-shop outages, and never suppress negative results.
3. **Single source of truth for UI:** Edit `src/dashboard/assets/` or `src/dashboard/`, then regenerate `site/` (`python src/build_dashboard.py`) and `docs/styleguide.html` (`python src/build_styleguide.py`). Never add inline `style=` or `on*=` attributes (strict CSP `style-src 'self'`, `script-src 'self'`).

## Packaging & Dependency Source of Truth
- **`pyproject.toml`** declares loose compatibility bounds for library users and optional `dev` extras (`pytest`, `pytest-cov`, `ruff`).
- **`requirements.txt` and `requirements-dev.txt`** are the exact pinned versions used in CI and reproducible builds.
- **`src/dashboard/`** is intentionally a separate static-site builder sibling to the core `src/gridforge/` simulation package (so dashboard assets, Jinja-free templates, and fonts never bloat library imports).

## Verification Before Opening a PR
```bash
ruff check .
ruff format --check .
pytest -v
python src/build_dashboard.py
python src/build_styleguide.py
node tests/audit/browser_audit.mjs   # after: npm --prefix tests/audit ci
```
