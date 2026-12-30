# 01 — Dataset Audit Protocol

## 1. Purpose

The dataset audit determines which historical variables can safely
support a national grid-stress context feature. It must be completed
before scenario generation. The audit is not allowed to infer local
feeder outages from national load-shedding values.

## 2. Candidate sources

### Primary: PGCB Hourly Generation Dataset (UCI)

Starting URL:
https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset

Reported repository metadata previously identified this as an hourly
Bangladesh power-system dataset with approximately 92,650 observations
and 14 features, licensed CC BY 4.0. These details are provisional until
verified against the downloaded version and its metadata.

### Supporting: BPDB Daily Electricity Dataset

Starting URL: https://data.mendeley.com/datasets/x7r7wdb39k/1

Previously described as daily reports covering 21 November 2019 to 30
December 2024, with national/divisional demand, generation,
load-shedding and other system context. Verify exact columns, date
coverage, units, version, and licence from the downloaded record.

Use BPDB for daily/regional cross-checks only unless its resolution
supports a specific additional analysis. Do not upsample daily data into
fabricated hourly observations.

## 3. Required audit outputs

Create and retain:

- `data/raw/` — unmodified downloaded source files.
- `data/processed/` — cleaned copies, never overwrite raw files.
- `reports/pgcb_audit.md` — human-readable audit.
- `reports/pgcb_column_dictionary.csv` — actual column names,
  definitions, units, type, and use decision.
- `reports/pgcb_quality_summary.csv` — missingness, duplicates, range
  checks, and timestamp gaps.
- `reports/data_provenance.md` — download date, source URL, version,
  licence, file hash, and transformations.
- `src/audit_pgcb.py` — reproducible audit script.

## 4. Audit procedure

### Step A — Provenance

Record: - Repository and dataset title. - Exact download URL and access
date. - Version or release identifier. - Licence and attribution
requirements. - Original filename, byte size, and SHA-256 hash. -
Whether the downloaded data differs from the repository preview.

Do not modify raw data.

### Step B — Schema and semantics

For every column, record: - Exact source name. - Meaning from the source
documentation (not guessed from its name). - Unit. - Data type. -
Whether it is observed, forecast, calculated, or an identifier. -
Whether it is suitable for the proposed analysis. - Known caveats.

Pay special attention to the definitions of demand, generation,
load-shedding, imports, and time. Demand may represent served demand
rather than unconstrained demand during load-shedding. Do not calculate
a stress ratio until this is resolved.

### Step C — Timestamp integrity

Check: - Parseability and timezone convention. - Earliest and latest
timestamp. - Duplicate timestamps. - Missing hourly timestamps. -
Non-hourly intervals. - Daylight-saving or clock changes, if relevant. -
Whether timestamps refer to the start or end of an interval.

Do not silently fill missing timestamps. Report them and document any
later treatment.

### Step D — Numeric quality

For every numeric column: - Missing count and percentage. - Minimum,
maximum, mean, median, standard deviation. - Negative values. - Zero
runs. - Extreme values and abrupt jumps. - Implausible unit changes or
scale changes. - Internal consistency across related columns, where
definitions permit.

A statistical outlier is not automatically an error. Inspect source
context before removing it.

### Step E — Energy-balance and semantic checks

Only perform checks supported by documented definitions. Examples: -
Compare reported total generation with the sum of source-level
generation if they are defined on the same basis. - Compare generation,
imports, demand, and load-shedding only if the accounting definitions
are compatible. - Do not assume that arithmetic identity must hold when
transmission losses, auxiliary consumption, imports, or reporting
conventions differ.

### Step F — Structural changes

Plot time series and inspect: - Missing-data clusters. - Changes in
reporting frequency. - Abrupt shifts in units or column definitions. -
Long periods of constant or repeated values. - Changes in generation mix
and reporting coverage.

Any structural break should be documented. A model should not learn a
reporting artefact as if it were a real physical pattern.

## 5. Grid-stress feature policy

The first audit must preserve source variables without prematurely
collapsing them into one score.

A candidate feature may use: - Validated load-shedding amount or rate. -
Demand pressure, if demand semantics are clear. - Recent persistence of
stress. - Season/hour context, where supported.

The formula must be selected only after variable definitions are
confirmed. Record the formula, units, normalization window, missing-data
treatment, and limitations.

If the dataset does not support a defensible stress score, use a simpler
transparent feature or do not derive one. A weakly defined score is
worse than no score.

## 6. Scenario-generation policy

National grid-stress data will condition a synthetic site-level
grid-availability process. It will not be interpreted as the probability
that a specific shop loses supply.

Preferred initial method: 1. Derive a validated hourly or daily stress
sequence. 2. Group observations into stress regimes or quantiles using
training data only. 3. Resample contiguous historical blocks within
regimes to preserve temporal persistence. 4. Map those regimes to
configurable synthetic site-availability probabilities or outage
durations. 5. Generate multiple synthetic availability traces using
recorded random seeds. 6. Calibrate and report the mapping as an
assumption, not an observed feeder relationship.

Do not sample every hour independently as the only method: it destroys
outage persistence and can create unrealistic rapid on/off switching.

The mapping from national stress to site outage behaviour is a major
uncertainty. Run low-, medium-, and high-sensitivity mappings. Do not
tune this mapping using the final test outcomes.

## 7. Initial audit script

Install:

``` bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install ucimlrepo pandas numpy matplotlib
```

Starter script:

``` python
from ucimlrepo import fetch_ucirepo
import pandas as pd

dataset = fetch_ucirepo(id=1175)
features = dataset.data.features
targets = dataset.data.targets

print("Metadata:", dataset.metadata)
print("\\nVariable definitions:")
print(dataset.variables.to_string())

df = pd.concat([features, targets], axis=1)
print("\\nColumns:", df.columns.tolist())
print("\\nShape:", df.shape)
print("\\nHead:")
print(df.head(10).to_string())
print("\\nDtypes:")
print(df.dtypes)
print("\\nMissing:")
print(df.isna().sum())
print("\\nDuplicate rows:", df.duplicated().sum())
print("\\nNumeric summary:")
print(df.describe(include="all").T.to_string())

df.to_csv("data/pgcb_raw_export.csv", index=False)
```

This is only a schema-inspection starter. It is not a completed audit.
Confirm the API response and create the `data/` directory before
running.

## 8. Audit acceptance criteria

The audit is complete only when: - The downloaded file and source
version are recorded. - Every column used in analysis has a verified
definition and unit. - Timestamp coverage and gaps are quantified. -
Missingness, duplicates, invalid values, and structural changes are
reported. - The meaning and limitations of demand/load-shedding are
explained. - The stress-feature formula is justified or explicitly
rejected. - A reviewer can reproduce the report from raw data.

## 9. Stop conditions

Stop and revise the design if: - The data’s demand or load-shedding
semantics cannot be established. - Timestamp coverage is too incomplete
for the proposed analysis. - The data does not support a defensible
stress feature. - The proposed mapping from national stress to synthetic
local availability is presented as measured fact.

A stop condition does not necessarily end the project. It may require a
more modest scenario design with clearly declared synthetic assumptions.
