# Changelog

All notable changes to GridForge are documented in this file.
Every phase gate sign-off and assumption change is recorded here alongside config and doc updates.

## [1.5.0] - 2026-12-31

### Added
- **Pre-registered `v1.5` research & modeling cycle** (`configs/v1_5_research.yaml`, `docs/PREREGISTRATION_V1_5_RESEARCH.md`, `src/run_v1_5_research.py`, `reports/experiment_results/v1_5_research/`, `reports/V1_5_RESEARCH_REPORT.md`, `reports/figures/12_v1_5_research_summary.png`), strictly separate from frozen `run_b160db1a` and `v1_3_exploratory` (0 core & 0 exact-recourse solver failures):
  - **Study 1 (Terminal SOC sensitivity):** `0.0 → 24.0 BDT/kWh` (`16.13` and `24.0` match identically at `+59.04 BDT` on val `N=27`).
  - **Study 2 (Integrality gap):** Relaxing recourse binaries (`k ≥ 1`) added **`+32.19 BDT`** mean gap vs. exact-recourse MILP (`3.5×` faster, `0` exact failures).
  - **Study 3 (Ensemble `K` × seed variance):** `K ∈ {3, 6, 12}` × 3 policy seeds (`std = 6.90 BDT` at `K=6`).
  - **Study 4 (5-seed `P1b` validation stability):** `0.30` ranked #1 across 5 fresh validation seeds (`135` runs, `2,550.07 BDT`, `0.0000 kWh` crit ENS).
  - **Study 5 (Causal tail-guarded `P3_hybrid`, `run_p3_hybrid_mpc`):** Selected `SOC ≤ 0.30` guard on val; on fresh held-out `N=54` test sets, beat `P3_base` by **`−25.54 BDT`** (v1.1) and **`−34.59 BDT`** (Dec 2026), narrowing the gap vs `P1b` to `+5.45` / `+4.58 BDT` (95% CIs straddle 0).
  - **Study 6 (Upgraded `N=54` sweeps with CIs):** `6 kWh` (`−11.65 BDT`, crit ENS `0.0936 → 0.0004 kWh`), `Dec 2026` (`+52.23 BDT`), `3× penalty` (`+35.66 BDT`).
  - **Study 7 (Archetypes & horizons):** `Pharmacy` (`+76.17`), `Restaurant` (`+44.66`), `24h` (`−5.37`), `168h` (`+162.04`).
  - **Study 8 (Illustrative 10-yr CAPEX/payback/NPV, `engineering_assumption`):** Positive NPV at ≥3 h/day outages under Dec 2026 cited prices (`3.25 yr` payback, `+192k BDT`).
- **Single-source-of-truth `claims.json` & tail metrics:** `src/dashboard/build.py` emits `site/assets/claims.json`, adds `P90`, `CVaR 95%`, and `Worst Run` columns to the headline table, and removes hardcoded `*.XX BDT` benchmark prose from `template.html`.
- **Broadened audits & test coverage:** Added `tests/test_builders_and_plots.py`, `tests/test_v1_5_research.py`, `320×568` overflow + keyboard checks in `tests/audit/browser_audit.mjs`, weekly CI schedule + `pytest-cov` (`--cov-fail-under=65`) in `.github/workflows/ci.yml`, and packaging docs in `CONTRIBUTING.md`.

## [1.4.2] - 2026-12-31

### Fixed
- **Browser-audit dark-mode axe scan (`tests/audit/browser_audit.mjs`):** Added `renderLazySections()` scroll-warming before dark-mode and mobile axe scans so offscreen `.card-lazy { content-visibility: auto }` sections recompute computed theme colors before axe reads the full DOM.
- **Windows CRLF noise (`.gitattributes`):** Marked generated `reports/favicon.svg`, `reports/robots.txt`, and `reports/sitemap.xml` as `-text` so local Windows rebuilds leave a clean `git status`.

## [1.4.1] - 2026-12-31

### Fixed
- **Cross-OS build-freshness determinism (`src/dashboard/build.py`, `.gitattributes`):** Stopped re-encoding `apple-touch-icon.png` with Pillow/zlib on every build (now copies the checked-in static `src/dashboard/assets/apple-touch-icon.png`), omitted the unused base64 `apple-touch-icon` tag from `gridforge_offline.html`, marked `*.png`/`*.webp`/`*.woff2` as `binary`, and extended `build-freshness` in `.github/workflows/ci.yml` to check `reports/apple-touch-icon.png` and untracked generated files.
- **Playwright ESM resolution (`tests/audit/`):** Added pinned `tests/audit/package.json` + `tests/audit/package-lock.json`, moved `tests/browser_audit.mjs` to `tests/audit/browser_audit.mjs`, ignored `node_modules/`, and replaced `NODE_PATH` with `npm --prefix tests/audit ci` in CI.
- **Dark-mode axe transition race:** Enabled `reducedMotion: "reduce"` + double `requestAnimationFrame` settling before axe scans, added a mobile (`390×844`) axe scan, and enforced zero external requests during `file://` offline load.
- **Docs & test hardening:** Updated `CHANGELOG.md` Geist OFL path (`src/dashboard/assets/fonts/OFL.txt`, published to `reports/assets/fonts/Geist-OFL.txt`), added `pip check` and switched Ruff to `.` in CI, switched reproducibility test to `default_run_dir()`, and added an explicit naive-vs-aware fixture test for `_latest_run_dir()`.

## [1.4.0] - 2026-12-31

### Added
- **CI quality gates (`.github/workflows/ci.yml`):**
  - Added least-privilege `permissions: contents: read`.
  - Added `build-freshness` job running `build_dashboard.py` + `build_styleguide.py` and asserting `git diff --exit-code` on generated text artifacts.
  - Added in-repo Playwright + `@axe-core/playwright` browser audit (`tests/browser_audit.mjs`) covering desktop `1440×900` & mobile `390×844` overflow, axe light+dark scans, compare mode, lightbox focus/Escape, Dark Mode reload persistence, and `file://` offline loading.
- **Dashboard & styleguide guardrails (`tests/test_dashboard.py`):** Added tests for pinned `default_run_dir()` (`run_b160db1a`), timezone-aware `_latest_run_dir()`, `build_styleguide()` data parity, `pillow` declaration, and `requires-python = ">=3.12"`.
- **"Quiet Precision" UI redesign (minimal editorial design system):**
  - Self-hosted **Geist Sans variable font** (latin subset, `woff2`, 28 KB, SIL OFL 1.1 license at `src/dashboard/assets/fonts/OFL.txt`, published to `reports/assets/fonts/Geist-OFL.txt`) with `preload`, content-hashed filename, and base64 inlining inside the single-file offline backup. No third-party font requests; stays within strict `font-src 'self'` CSP and performance budgets.
  - **Design guidance:** `docs/DESIGN_SYSTEM.md` (principles, light/dark token tables, type/spacing/radius/elevation/motion scales, component anatomy, accessibility contract, voice, do/don't, implementation map) plus a standalone visual gallery `docs/styleguide.html`, generated from the live stylesheet by `src/build_styleguide.py`.
  - Sticky full-width **top bar** with a translucent wash, section navigation with IntersectionObserver scrollspy (`aria-current`), and CSS mask icons for theme/actions (no emoji, no icon font), plus custom select/`<details>` chevrons, figure "Zoom" pill, dark blurred lightbox scrim, and a theme-aware chart palette.
- `tests/test_dashboard.py`: assertions for font preload, hashed font asset, bundled OFL license, resolved CSS URL, and inlined offline data URI.

### Changed
- Rewrote `src/dashboard/assets/dashboard.css` around semantic design tokens for the **"Quiet Precision"** system ("Air & Scale"): cool paper/ink canvases, **borderless** white cards separated by tone and soft ambient shadow, a deliberately larger type scale (fluid 40–64 px hero, 28–38 px section titles, 16 px body / 14 px dense data, 36–48 px tabular KPI values), a single cobalt accent, and semantic colour reserved for meaning. Hairlines are kept only where they carry meaning (table rows, open disclosures, provenance rule). Every class from the template, tables, and chart JS is restyled, including `.fam-*`, `.bar-*`, `.pol-*`, `.winner-banner`, `.tooltip*`, `.lightbox*`, `.swatch-*`, and `.badge-*`.
- Rebuilt the **first view** as an editorial hero on the bare canvas: uppercase eyebrow with dot, 40–64 px question heading, 18 px lead, inline "In short" facts with semantic dots, one primary + one soft secondary action, three borderless KPI sheets with 36–48 px numbers, an amber fill-only scope notice, and a border-top provenance disclosure — no backdrop aurora, spotlight grid, gradient ink, or glass panels.
- Unified nested card anatomy (`.guide-card`, `.strat-card`, `.fam-card`, `.limit-box`, `.gloss-item`, `.pol-card`, `.how-step`) on `--card-2` with 14–18 px radii, no borders or shadows, and 650-weight titles; `.guide-card` picks use full semantic ink at full size (never tinted text on tinted fills).
- Recolored brand assets to match the flat cobalt system: `favicon.svg` and `apple-touch-icon.png` (solid cobalt tile, white bolt), a borderless paper/white/inset-tile `og_card.png`, and `theme-color` metas (`#f2f4f7` light / `#08090c` dark).
- Mobile (`≤980px`) top bar switches to the two-row layout with section navigation as a horizontally scrollable pill row; secondary text links collapse at `≤560px` so the first row stays on one line. The hero gained a 28 px canvas gap before the first section card and tighter top padding on tablets.

### Fixed
- **Offline backup download (`R1`):** `vercel.json` now sends `Content-Disposition: attachment; filename="gridforge_offline.html"` for `/gridforge_offline.html`, so the single-file backup downloads instead of being blocked by the site CSP (`font-src 'self'` / inline data URIs).
- **Mobile anchor offset (`R2`):** `dashboard.js` measures the real top bar height with `ResizeObserver` and writes `--topbar-h`; `scroll-margin-top` on `.card`/`.hero` uses it, so CTA jumps no longer hide section headings under the wrapped mobile bar.
- **Cross-OS byte reproducibility (`R3`):** `src/dashboard/build.py` LF-normalizes CSS/JS/font/text assets before hashing and writes HTML/SEO text with `newline="\n"`; `.gitattributes` pins `src/dashboard/assets/**` to `text eol=lf`.
- **Table total-row contrast:** `.sub-code`/`.unit` inside `.row-total` now step up to `--muted` on `--accent-soft`, keeping axe-core at 0 violations in both themes.
- **Amber badge contrast & borderless fallbacks:** light `--warn` darkened to `#a64b07` so 12 px `.badge-warn` text clears 4.5:1 on `--warn-soft`; `forced-colors` and print modes restore 1 px `CanvasText`/grey boundaries on borderless cards so separation survives without shadows.
- **Sensitivity layout:** the tornado chart now spans the full card width above the results table instead of sharing a row with it (it was rendered at ~477 px wide on desktop with unreadably small labels and a stretched empty tile). At full width the labels are legible, the table fits its seven columns without horizontal scroll at desktop widths, and the mobile layout is unchanged.
- **Python compatibility & direct dependencies:** Aligned `requires-python = ">=3.12"`, Ruff `target-version = "py312"`, README badge, and CI matrix (`3.12`, `3.14`) with pinned `requirements-dev.txt`; CI now installs `requirements-dev.txt` directly, and `pillow>=10.0` is declared explicitly in `pyproject.toml`.
- **Single source of truth & `datetime` safety:** Pinned dashboard default builder to `run_b160db1a` (`DEFAULT_RUN_ID` with CLI override), replaced hardcoded `#tldr` numbers with CSV-computed template values, and made `_latest_run_dir()` timezone-aware (`timezone.utc`).
- **PR #1 review polish:** Read `geist-sans-latin-variable.woff2` as raw binary (no `_lf()`), marked `*.woff2 binary` and `docs/styleguide.html -text linguist-generated=true` in `.gitattributes`, parenthesized `ISC004` strings and synced sample metrics in `src/build_styleguide.py`, darkened light `--subtle` to `#5d677a`, and set `aria-current="location"` in nav scrollspy.

## [1.3.0] - 2026-12-31

### Added
- **Pre-registered `v1.3` Exploratory Addendum (`c52e236`, fresh seeds, frozen `run_b160db1a` untouched):**
  - `docs/PREREGISTRATION_V1_3_ADDENDUM.md` and `docs/PRICE_AND_EQUIPMENT_SOURCES.md` (clickable dated BERC LT-E, BPDB, BPC, EMRD, and PGCB UCI ID 1175 citations).
  - Executed `src/run_v1_3_exploratory.py` (`0` solver failures across all 4 stages): `Exp A` (`N = 54`, `seed = 202703`, v1.1 prices), `Exp B` (`N = 54`, cited Dec 2026 Bangladesh prices `16.13 BDT/kWh` incl. 5% VAT & `135.00 BDT/L` diesel), and `Exp C` (`N = 54`, `seed = 202704`, `24 kWh` battery replication that reversed and refuted the earlier `N = 18` apparent flip: `P3_base − P1b = +32.91 BDT`, 95% CI `[+8.63, +61.42]`).
  - Saved `reports/V1_3_ADDENDUM_REPORT.md` and `reports/figures/11_v1_3_exploratory_summary.png`.
- **Dashboard Architecture Split & Production Hardening (`src/dashboard/`):**
  - Extracted monolithic HTML/CSS/JS template from `src/build_dashboard.py` into `src/dashboard/{build.py,tables.py}` and `src/dashboard/assets/{template.html,dashboard.css,dashboard.js,theme-init.js}`.
  - Added external hashed CSS/JS/JSON and WebP figure assets (`reports/assets/`) alongside a 100% self-contained single-file offline backup (`reports/gridforge_offline.html`).
  - Added SEO & sharing metadata artifacts: `robots.txt`, `sitemap.xml`, `favicon.svg`, `apple-touch-icon.png`, canonical URL, `theme-color`, `og:image` dimensions/alt, and JSON-LD.
  - Added strict `Content-Security-Policy` (`script-src 'self'`, zero inline scripts/handlers), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options: DENY`, and long-lived immutable asset caching in `vercel.json`.
  - Upgraded accessibility and theming: WCAG AA+ contrast tokens, unified light/dark CSS variable palette across figures/captions/legend swatches/buttons/SVG charts, `localStorage` theme persistence (defaulting to Light Mode), skip link, `<main>` landmark, focus-managed lightbox dialog, keyboard hour scrubbing on charts, focusable scrollable tables with dynamic overflow hints, `@media print`, and `prefers-reduced-motion`.

### Fixed
- Retired dead `.github/workflows/pages.yml` workflow (Vercel `https://gridforge-flax.vercel.app/` is the canonical host).
- Corrected `README.md` block-aware CI for adjusted operating cost (`[+11.41, +37.58]`, distinct from total objective `[+19.12, +45.79]`).
- Corrected `reports/V1_3_ADDENDUM_REPORT.md` validation P95 wording (`P3_h24_cvar25` is second-lowest among P3 variants behind `P3_h24` `3534.91`) and removed the duplicate copy inside `reports/experiment_results/v1_3_exploratory/`.
- Fixed mobile chart horizontal panning (`touch-action: pan-x pan-y`) and Hero KPI Card 3 label/unit mismatch (`Mean Unmet Critical Load (P3)` in `kWh / run`).
- Updated `CHANGELOG.md` Vercel URL reference to `https://gridforge-flax.vercel.app/` and enabled `ruff format --check` + expanded Ruff lint rules in CI.

## [0.1.0] - 2026-12-30

### Added
- **Phase 0 (Level 0 Scaffold):** Initialized repository layout (`src/gridforge/`, `configs/`, `data/`, `docs/`, `notebooks/`, `reports/`, `tests/`).
- Archived the consolidated handover note and specification documents under `docs/`.
- Added structured YAML configuration templates (`configs/base_case.yaml`, `configs/stress_scenarios.yaml`, `configs/experiment.yaml`) with explicit units, evidence categories, rationales, and sensitivity ranges.
- Added `pyproject.toml`, `.gitignore`, `requirements.txt`, and initial scaffold unit tests (`tests/test_scaffold.py`).
- **Phase 1 (Level 1 Data Audit — Gate Passed):**
  - Downloaded immutable PGCB Hourly Generation Dataset archive (UCI ID 1175, DOI `10.24432/C59P6V`) via `src/download_pgcb.py` and recorded SHA-256 checksums.
  - Built reproducible offline audit script `src/audit_pgcb.py` and generated `reports/data_provenance.md`, `reports/pgcb_audit.md`, `reports/pgcb_column_dictionary.csv`, `reports/pgcb_quality_summary.csv`, `reports/figures/01_pgcb_audit_overview.png`, and `data/processed/pgcb_audited.csv`.
  - Resolved demand-semantics stop condition: `demand_mw` behaves as unconstrained generation-end demand (`load_shedding / (demand_mw - generation_mw)` median = `0.9545`), confirming a transparent national grid-stress feature is defensible once extreme entry-typo rows are flagged.
  - Set chronological split dates in `configs/experiment.yaml` (`train_start: 2022-01-01`, `val_start: 2023-07-01`, `test_start: 2024-07-01`).
- **Phase 2 (Synthetic Site Inputs & Scenarios — Gate Passed):**
  - Implemented causal national grid-stress feature & train-only regime classifier (`src/gridforge/features/stress.py`).
  - Implemented contiguous-block resampling, small-business diurnal+AR(1) demand profile, and configurable low/medium/high Markov outage generator across all 9 scenario families (`src/gridforge/scenarios/generator.py`).
  - Verified zero future leakage, split purity, determinism, load invariants, and mapping monotonicity (`tests/test_scenarios.py`).
  - Generated diagnostic plots (`reports/figures/02_stress_feature_over_time.png`, `03_synthetic_availability_traces.png`, `04_synthetic_demand_profile.png`) via `src/build_phase2_diagnostics.py`.
- **Phase 3 (Physical Simulator & Invariants — Gate Passed):**
  - Locked open physics rules in `configs/base_case.yaml` (`allow_gen_battery_charging: true`, `terminal_soc.rule: tariff_valuation`, `throughput_definition: charge_plus_discharge`).
  - Implemented single-source-of-truth hourly simulator `step()` and `run_episode()` (`src/gridforge/simulation/simulator.py`) with loud `InfeasibleActionError` checks, explicit battery losses, critical-first load priority, curtailment tracking, and exact energy balance.
  - Verified all physical invariants, edge cases, and 50 random 72h property trajectories (`tests/test_simulator.py`).
- **Phase 4 (Baselines P1/P1b/P1c & P4 MILP Oracle — Gate Passed):**
  - Implemented deterministic, strictly causal `P1` (fixed 25%), `P1b` (validation-tuned 35%), and `P1c` (time-aware evening reserve) baselines (`src/gridforge/policies/baselines.py`).
  - Implemented `P4` perfect-information MILP oracle using `scipy.optimize.milp` (HiGHS) executed through `simulator.step()` (`src/gridforge/policies/oracle.py`), achieving 35 ms mean solve time on 72h episodes and exact objective agreement (`< 1e-4 BDT`) with zero negative regret across 90 validation scenarios.
  - Verified all 6 Appendix D edge cases, causality/zero-leakage, min-on-time enforcement, and non-negative regret (`tests/test_baselines_and_oracle.py`).
  - Recorded validation-tuned `p1b_gen_start_soc_fraction: 0.35` in `configs/base_case.yaml` via `src/tune_baselines.py`.
- **Phase 5 & 6 (P2 Deterministic MPC & P3 Uncertainty-Aware Stochastic MPC — Gate Passed):**
  - Implemented shared causal `ForecastModel` (`src/gridforge/policies/forecast.py`) enforcing an identical information set for `P2` and `P3` and supporting misspecification testing.
  - Implemented `P2` deterministic rolling-horizon MPC and `P3` 2-stage stochastic rolling-horizon MPC with optional Rockafellar-Uryasev CVaR tail-risk term (`src/gridforge/policies/mpc.py`), solver logging, and feasible `P1b` fallback.
  - Verified zero future leakage, determinism, CVaR feasibility, and non-negative regret (`tests/test_mpc_policies.py`, 17/17 tests passing).
  - Benchmarked all policies on 27 validation 72h scenarios (`src/benchmark_validation_mpc.py`): 0 solver failures across 5,832 MILP solves; `P2` 8.6 ms/step (regret 38.2 BDT), `P3` 17.4 ms/step (regret 28.9 BDT) vs `P1b` (104.1 BDT) and `P1` (131.0 BDT).
- **Phase 7 (Level 4 & 5 Frozen Held-Out Evaluation — Gate Passed):**
  - Pre-registered hypotheses and froze `configs/experiment.yaml` (`docs/PREREGISTRATION.md`, config SHA-256 `ca654341...`).
  - Implemented paired bootstrap CIs, regret accounting, and failure-case detection (`src/gridforge/evaluation/metrics.py`, `tests/test_evaluation.py`) plus publication plots 5–10 (`src/gridforge/visualization/plots.py`).
  - Executed frozen 180-scenario held-out evaluation (`2024-07-01` to `2025-06-17`, 243 distinct 24h source blocks, seed `202699`) + 8 sensitivity sweeps via `src/run_heldout_experiment.py`, saving all outputs under `reports/experiment_results/run_ca654341/` and `reports/FINAL_REPORT.md`.
  - Honest verdicts: H1 confirmed (`P3` beats `P1b` by `-75.10 BDT`, 95% CI `[-83.90, -66.68]`); H2 statistically significant (`-5.32 BDT` vs `P2`) but below the 25 BDT meaningfulness threshold; H3 confirmed (`P3_misspec_low` degrades only `+2.57 BDT`, still `-72.52 BDT` better than `P1b`); sensitivity revealed `140 BDT/L` diesel break-even flip (`-19.93 BDT`).
- **Phase 8 (Offline Static HTML Demo Dashboard — v1.0 Release Complete):**
  - Built self-contained offline dashboard generator (`src/build_dashboard.py`) reading strictly from saved `run_ca654341` outputs and `configs/base_case.yaml`, producing `reports/dashboard.html` with interactive scenario/policy SVG timeline, paired bootstrap tables, Pareto/regret/sensitivity figures, failure-case spotlight, assumptions panel, and CSV summary export.
  - Added compliance test (`tests/test_dashboard.py`, 19/19 tests passing) and updated `README.md` with full reproduction commands.
  - Upgraded `reports/dashboard.html` UI with sticky navigation, Dark/Light theme toggle, synchronized dual-panel SVG Dispatch Explorer with interactive hour hover tooltip and series toggles, 9-family interactive breakdown cards, click-to-zoom figure lightbox, filterable assumptions table, and collapsible Judge Q&A (Appendix N).
- **v1.1.0 (Tier 2 Physics + Tier 1 Audit Fixes — Live on Vercel):**
  - **Physics upgrade (fixed v1.0 phantom idling):** Added Willans-line no-load diesel burn (`fuel_idle_litres_per_hour = 0.35 L/h` + `fuel_litres_per_kwh = 0.28 L/kWh`), binding `min_on_time_hours = 2`, realistic LFP battery wear (`4.0 BDT/kWh` charge+discharge), truncated-horizon backup value-to-go (`24.0 BDT/kWh`), and convex CVaR weighting (`src/gridforge/policies/oracle.py`, `src/gridforge/policies/mpc.py`).
  - **Re-tuned `P1b` strictly on validation split:** Selected `0.30` (`P1b_tuned_30`) via `src/tune_baselines.py`.
  - **Frozen v1.1 held-out run (`run_b160db1a`, clean pre-run commit `f8ab08d`):** 135 scenarios (200 distinct PGCB 24h blocks), 0 solver failures across all 7 policies, realistic generator runtimes (1.65–5.32 h, zero phantom idling), exact 4-decimal critical ENS reporting + `crit_ens_pos_scenarios`, and Related Work section in `reports/FINAL_REPORT.md`.
  - **Honest v1.1 verdicts:** H2 strongly confirmed (`P3` beats `P2` by `-189.21 BDT`, 95% CI `[-230.28, -149.67]`); H1 NOT confirmed on mean (`P3` wins 55.6% of scenarios vs `P1b_tuned_30`, but trails on mean by `+32.74 BDT` due to heavy-tail outlier `+775.01 BDT` with 6 vs 2 gen starts); at 24 kWh battery `P3` flips `+17.02 BDT` ahead of `P1b`.
  - **Packaging, CI & Dashboard Polish:** Installed `gridforge` editable in `.venv`, added MIT `LICENSE` and `.github/workflows/ci.yml`, deduplicated HTML to single `reports/index.html`, fixed SVG aspect-ratio text stretching (`preserveAspectRatio="xMidYMid meet"`), added mobile touch scrubbing, all 9 family scenarios + all 7 policies in Explorer, inline SVG favicon, Open Graph tags, and fixed `vercel.json` root `Cache-Control` header.
- **v1.2.0 (Plain-English Light-Mode UI Redesign):**
  - Switched default dashboard theme to clean **Light Mode** (`data-theme="light"`, toggleable to Dark Mode).
  - Replaced cryptic bare codes (`P1b_tuned_30`, `P3_stoch_mpc`, etc.) across all headings, cards, tooltips, dropdowns, and tables with plain-English names alongside subtle code badges (`Tuned Threshold Rule (30%)`, `Uncertainty-Aware Planner`, `Hindsight Theoretical Best`, etc.).
  - Added 3-step **How It Works** explainer in the hero, **Meet the 7 Backup Strategies** visual guide, plain-English chart panel titles (`Power Supply & Shop Demand (kW)`, `Battery Charge Level (%)`), and human-readable table/metric labels.
  - Added `.github/workflows/pages.yml` GitHub Pages mirror (later retired in `v1.3.0` in favor of Vercel) and set primary Vercel URL to `https://gridforge-flax.vercel.app/`.
