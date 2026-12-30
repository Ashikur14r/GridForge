# PGCB Hourly Generation Dataset — Phase 1 Audit Report

**Evidence labels:** Raw counts and series are `observed_source_data`; completeness rates, residuals, and regime recommendations are `derived_feature` / audit diagnostics.

## 1. Executive Summary & Gate Recommendation
- **Raw shape:** `92,650` rows × `15` columns (`Sheet1` of `PGCB_date_power_demand.xlsx`).
- **Unparseable timestamps:** `0` rows.
- **Time span (exact-hour records):** `2015-04-19 00:00:00` to `2025-06-17 12:00:00` (naive timestamps; Bangladesh local time inferred from PGCB operational context, no timezone embedded).
- **Exact-hour vs. non-hourly records:** `88,469` exact-hour rows (`:00`), `4,181` non-hourly rows (minute counts: `{30: 4181}`, remarks top values: `{'<NaN>': 3560, 'Evening_Peak': 620, 'Day_Peak': 1}`).
- **Row ordering artefact:** Raw file is ordered forward by date but **backward by hour within each day**; chronological sorting is mandatory before any time-series operation.
- **Duplicates:** `160` exact duplicate rows; `432` duplicate timestamps overall (`423` among exact-hour rows).
- **Hourly completeness:** `88,046` unique exact-hour timestamps out of `89,101` expected hours (**98.82%** complete; `1,055` missing hours across `232` gap events; max single gap `517` hours).

## 2. Critical Semantic Finding: `demand_mw` vs `generation_mw` + `load_shedding`
A key Phase 1 stop condition (Handover Note Section 6) was determining whether `demand_mw` is **unconstrained demand** or **served demand**.

Across all `88,046` unique exact-hour rows, evaluating the residual `demand_mw - generation_mw - load_shedding`:
- Within ±1 MW: **84.68%** of all hours
- Within ±5 MW: **88.22%** of all hours
- Within ±50 MW: **96.50%** of all hours
- On hours with positive load-shedding (`load_shedding > 0`, `n = 14,133`):
  - `demand_mw ≈ generation_mw` (within ±5 MW): only **0.35%** (rules out served-demand equality).
  - Exact `demand_mw - generation_mw - load_shedding` within ±5 MW: **27.04%**.
  - Median residual: **+15.00 MW** (95th percentile absolute residual: **111.00 MW**).
  - Median ratio `load_shedding / (demand_mw - generation_mw)`: **0.9545** (~5–10% below 1.0, consistent with PGCB reporting generation-end shortfall vs. substation-end load-shedding after transmission/distribution losses).

**Conclusion on demand semantics:** `demand_mw` is **unconstrained (pre-shedding) generation-end national demand**, NOT served demand (`demand_mw ≈ generation_mw` on only 0.35% of load-shedding hours). The ~5–10% positive residual between `demand_mw - generation_mw` and `load_shedding` is consistent with transmission/distribution losses. Thus `shedding_ratio = load_shedding / demand_mw` is semantically valid, provided extreme entry-typo rows are flagged and handled transparently.

## 3. Structural Breaks & Data Quality Findings
- **Extreme entry-typo outliers (flagged via `flag_implausible_outlier`, never silently deleted):**
  - `generation_mw > 25,000 MW`: `1` exact-hour rows (max observed `64,526,500 MW`).
  - `demand_mw > 25,000 MW`: `6` exact-hour rows (max observed `156,050 MW`; 10× decimal/digit entry typos that also inflate `load_shedding`).
  - `load_shedding > 5,000 MW`: `16` exact-hour rows (max observed `65,359 MW`).
  - `demand_mw < 500 MW`: `7` exact-hour rows (min observed `6 MW`).
- **Missingness in newer generation/import columns:** `solar`, `wind`, `india_adani`, and `nepal` are `NaN` prior to commissioning/reporting (contradicting UCI's `has_missing_values: "no"` metadata flag).
- **Zeroed fuel breakdowns:** `16` exact-hour rows have `generation_mw > 0` while all fuel + import breakdown columns sum to `0` (concentrated in early years). We will **not** use the fuel-mix breakdown for stress modeling.
- **Non-hourly peak rows:** `4,181` rows are sub-hourly peak snapshots (e.g. `18:30`, `Evening_Peak`). For hourly modeling, we filter to exact-hour rows (`is_exact_hour == True`) and explicitly document the excluded peak snapshots.
- **Negative values:** Checked in `reports/pgcb_quality_summary.csv`.

### Yearly Completeness, Load-Shedding & Balance Diagnostics
| year | expected_hours | observed_hours | hourly_completeness_pct | mean_demand_mw | max_demand_mw | ls_positive_hours | ls_positive_pct | mean_ls_when_pos_mw | max_ls_mw | pct_balance_within_5mw | zero_fuel_sum_rows |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2015 | 6168 | 6062 | 98.28 | 5882.5 | 8177.0 | 22 | 0.36 | 349.5 | 1810.0 | 99.57 | 16 |
| 2016 | 8784 | 8753 | 99.65 | 6437.1 | 9036.0 | 35 | 0.4 | 208.8 | 387.0 | 99.55 | 0 |
| 2017 | 8760 | 8084 | 92.28 | 6935.0 | 80689.0 | 7 | 0.09 | 18976.1 | 65359.0 | 99.88 | 0 |
| 2018 | 8760 | 8688 | 99.18 | 7607.7 | 55639.0 | 12 | 0.14 | 4031.2 | 45068.0 | 99.83 | 0 |
| 2019 | 8760 | 8671 | 98.98 | 8329.6 | 12893.0 | 12 | 0.14 | 212.3 | 900.0 | 99.88 | 0 |
| 2020 | 8784 | 8768 | 99.82 | 8371.4 | 12892.0 | 6 | 0.07 | 2715.7 | 7348.0 | 99.79 | 0 |
| 2021 | 8760 | 8748 | 99.86 | 9387.5 | 13792.0 | 3 | 0.03 | 201.0 | 270.0 | 99.94 | 0 |
| 2022 | 8760 | 8745 | 99.83 | 10230.5 | 14782.0 | 2280 | 26.07 | 836.6 | 11672.0 | 74.82 | 0 |
| 2023 | 8760 | 8737 | 99.74 | 10843.7 | 117000.0 | 4971 | 56.9 | 551.2 | 3419.0 | 54.53 | 0 |
| 2024 | 8784 | 8773 | 99.87 | 11408.9 | 121000.0 | 5018 | 57.2 | 444.5 | 13800.0 | 58.32 | 0 |
| 2025 | 4021 | 4017 | 99.9 | 11580.5 | 17000.0 | 1767 | 43.99 | 94.0 | 2223.0 | 89.59 | 0 |

### Top 10 Largest Timestamp Gaps (Exact-Hour Series)
| gap_end | missing_hours |
| --- | --- |
| 2017-02-09 00:00:00 | 517 |
| 2017-12-16 22:00:00 | 26 |
| 2015-04-26 21:00:00 | 24 |
| 2017-05-05 00:00:00 | 18 |
| 2017-04-01 21:00:00 | 14 |
| 2017-12-18 07:00:00 | 12 |
| 2017-05-24 00:00:00 | 12 |
| 2019-11-06 00:00:00 | 12 |
| 2019-11-18 07:00:00 | 11 |
| 2019-11-08 07:00:00 | 11 |

## 4. Stress Feature Decision & Chronological Split Recommendation
- **Stress feature verdict:** **DEFENSIBLE (transparent national-context feature).**
  Because `demand_mw ≈ generation_mw + load_shedding` holds across >88.2% of hours, we can construct a transparent, interpretable national grid-stress feature using:
  1. `load_shedding_mw` (observed) and `shedding_ratio = load_shedding / demand_mw` (derived, clipped only if denominator is zero/invalid, with residuals logged), plus
  2. Persistence (e.g., rolling 24h mean / streak of positive load-shedding) and hour-of-day / seasonal context.
- **Important caveat (Section 7 & 21.1):** National load-shedding surged markedly from 2022–2024 compared to 2015–2021 (see yearly table above and `reports/figures/01_pgcb_audit_overview.png`). This structural shift must be respected when choosing chronological train / validation / test splits so all splits contain meaningful stress variation—and national stress **never** equals site outage probability; it only conditions configurable low/medium/high synthetic site-outage mappings.
- **Candidate chronological split window (for owner review):**
  Focus on the recent high-completeness era (e.g., **2019–2025**, where completeness is high and the 2022–2024 stress regime is represented), or inspect monthly completeness in 2022–2025 to pick clean train / validation / test boundaries without leakage.

## 5. Reproducibility
- Audit script: `src/audit_pgcb.py`
- Companion outputs:
  - `reports/data_provenance.md`
  - `reports/pgcb_column_dictionary.csv`
  - `reports/pgcb_quality_summary.csv`
  - `reports/figures/01_pgcb_audit_overview.png`
  - `data/processed/pgcb_audited.csv`
