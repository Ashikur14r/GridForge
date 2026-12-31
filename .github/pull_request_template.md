## Summary
-

## Scientific & Safety Checklist
- [ ] Frozen runs (`run_b160db1a/`, `v1_3_exploratory/`, `run_ca654341/`) and `data/raw/` are untouched.
- [ ] Synthetic outages are clearly distinguished from observed PGCB data.
- [ ] `ruff check .`, `ruff format --check .`, and `pytest -v` pass locally.
- [ ] If UI/assets changed, `site/` and `docs/styleguide.html` were rebuilt and `tests/audit/browser_audit.mjs` passes with zero inline `style=` / `on*=` attributes.
