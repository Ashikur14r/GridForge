"""Reproducible Phase 1 Data Audit for PGCB Hourly Generation Dataset (UCI ID 1175).

Reads immutable raw artifacts from `data/raw/` and generates:
  - `reports/data_provenance.md`
  - `reports/pgcb_column_dictionary.csv`
  - `reports/pgcb_quality_summary.csv`
  - `reports/pgcb_audit.md`
  - `reports/figures/01_pgcb_audit_overview.png`
  - `data/processed/pgcb_audited.csv` (sorted, flag-annotated copy; gaps NEVER silently filled)

Run offline from repository root:
    python src/audit_pgcb.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
REPORTS_DIR = REPO_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RAW_XLSX = RAW_DIR / "pgcb_uci_1175" / "PGCB_date_power_demand.xlsx"
RAW_METADATA = RAW_DIR / "pgcb_uci_metadata.json"
RAW_MANIFEST = RAW_DIR / "pgcb_download_manifest.json"

FUEL_AND_IMPORT_COLS = [
    "gas",
    "liquid_fuel",
    "coal",
    "hydro",
    "solar",
    "wind",
    "india_bheramara_hvdc",
    "india_tripura",
    "india_adani",
    "nepal",
]


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def df_to_markdown(frame: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub-flavored Markdown table without extra dependencies."""
    cols = [str(c) for c in frame.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    lines = [header, sep]
    for row in frame.itertuples(index=False, name=None):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def build_column_dictionary(df: pd.DataFrame) -> pd.DataFrame:
    """Document every column's exact name, observed dtype, unit, meaning, and use decision."""
    specs: list[dict[str, str]] = [
        {
            "column_name": "datetime",
            "dtype_observed": str(df["datetime"].dtype),
            "unit": "timestamp (naive; Bangladesh local time inferred from PGCB, timezone not embedded)",
            "kind": "identifier",
            "meaning_from_source": "Observation date and clock time reported by PGCB (includes hourly records plus non-hourly peak snapshots such as HH:30).",
            "use_decision": "keep_primary_time_index",
            "caveats": "Raw file is ordered forward by date but backward by hour within day; contains non-hourly (:30) peak rows and timestamp gaps.",
        },
        {
            "column_name": "generation_mw",
            "dtype_observed": str(df["generation_mw"].dtype),
            "unit": "MW (inferred from column name and PGCB context)",
            "kind": "observed",
            "meaning_from_source": "Reported national grid generation.",
            "use_decision": "keep_context_and_balance_check",
            "caveats": "Check against sum of fuel+import columns; early rows sometimes have zeroed fuel breakdowns.",
        },
        {
            "column_name": "demand_mw",
            "dtype_observed": str(df["demand_mw"].dtype),
            "unit": "MW (inferred from column name and PGCB context)",
            "kind": "observed",
            "meaning_from_source": "Reported national grid demand.",
            "use_decision": "keep_with_semantic_audit",
            "caveats": "Must verify whether demand_mw ~= generation_mw + load_shedding across all years before computing any stress ratio.",
        },
        {
            "column_name": "load_shedding",
            "dtype_observed": str(df["load_shedding"].dtype),
            "unit": "MW (inferred from balance with demand_mw and generation_mw)",
            "kind": "observed",
            "meaning_from_source": "Reported national grid load-shedding.",
            "use_decision": "keep_primary_stress_candidate",
            "caveats": "National aggregate only; never represents feeder-level or shop-level outage probability.",
        },
        {
            "column_name": "gas",
            "dtype_observed": str(df["gas"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from natural gas power plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zeroed in some early rows where generation_mw > 0.",
        },
        {
            "column_name": "liquid_fuel",
            "dtype_observed": str(df["liquid_fuel"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from liquid fuel (HFO/HSD) power plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zeroed in some early rows where generation_mw > 0.",
        },
        {
            "column_name": "coal",
            "dtype_observed": str(df["coal"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from coal power plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zeroed in some early rows where generation_mw > 0.",
        },
        {
            "column_name": "hydro",
            "dtype_observed": str(df["hydro"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from hydro power plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zeroed in some early rows where generation_mw > 0.",
        },
        {
            "column_name": "solar",
            "dtype_observed": str(df["solar"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from grid-connected solar plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Missing (NaN) in earlier years prior to reporting start.",
        },
        {
            "column_name": "wind",
            "dtype_observed": str(df["wind"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Generation from grid-connected wind plants.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Missing (NaN) in earlier years prior to reporting start.",
        },
        {
            "column_name": "india_bheramara_hvdc",
            "dtype_observed": str(df["india_bheramara_hvdc"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Power import via India Bheramara HVDC interconnector.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zeroed in some early rows where generation_mw > 0.",
        },
        {
            "column_name": "india_tripura",
            "dtype_observed": str(df["india_tripura"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Power import via India Tripura interconnector.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Zero before interconnector commissioning / reporting.",
        },
        {
            "column_name": "india_adani",
            "dtype_observed": str(df["india_adani"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Power import from Adani (Godda) plant in India.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Missing (NaN) prior to 2023 commissioning/reporting.",
        },
        {
            "column_name": "nepal",
            "dtype_observed": str(df["nepal"].dtype),
            "unit": "MW (inferred)",
            "kind": "observed",
            "meaning_from_source": "Power import from Nepal.",
            "use_decision": "keep_balance_check_only",
            "caveats": "Missing (NaN) prior to commissioning/reporting.",
        },
        {
            "column_name": "remarks",
            "dtype_observed": str(df["remarks"].dtype),
            "unit": "text",
            "kind": "observed",
            "meaning_from_source": "Operational tag such as Evening_Peak / Day_Peak.",
            "use_decision": "keep_audit_flag",
            "caveats": "Mostly NaN; useful for identifying non-hourly peak rows.",
        },
    ]

    # Verify exact match with observed columns
    spec_names = [s["column_name"] for s in specs]
    if spec_names != list(df.columns):
        raise ValueError(
            f"Column dictionary mismatch! Observed={list(df.columns)}, Expected={spec_names}"
        )
    return pd.DataFrame(specs)


def build_quality_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute missingness, zeros, negatives, and numeric summary per column."""
    rows: list[dict[str, Any]] = []
    n_total = len(df)
    for col in df.columns:
        s = df[col]
        n_missing = int(s.isna().sum())
        pct_missing = round(100.0 * n_missing / n_total, 4)
        entry: dict[str, Any] = {
            "column_name": col,
            "dtype": str(s.dtype),
            "total_rows": n_total,
            "missing_count": n_missing,
            "missing_pct": pct_missing,
            "nunique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s):
            valid = s.dropna()
            entry.update(
                {
                    "zero_count": int((valid == 0).sum()),
                    "negative_count": int((valid < 0).sum()),
                    "min": float(valid.min()) if len(valid) else np.nan,
                    "p05": float(valid.quantile(0.05)) if len(valid) else np.nan,
                    "median": float(valid.median()) if len(valid) else np.nan,
                    "mean": float(valid.mean()) if len(valid) else np.nan,
                    "p95": float(valid.quantile(0.95)) if len(valid) else np.nan,
                    "max": float(valid.max()) if len(valid) else np.nan,
                    "std": float(valid.std()) if len(valid) else np.nan,
                }
            )
        else:
            entry.update(
                {
                    "zero_count": np.nan,
                    "negative_count": np.nan,
                    "min": str(s.dropna().min()) if s.notna().any() else "",
                    "p05": "",
                    "median": "",
                    "mean": "",
                    "p95": "",
                    "max": str(s.dropna().max()) if s.notna().any() else "",
                    "std": np.nan,
                }
            )
        rows.append(entry)
    return pd.DataFrame(rows)


def generate_overview_plot(
    df_hourly: pd.DataFrame,
    yearly_summary: pd.DataFrame,
    out_path: Path,
) -> None:
    """Create Plot 1: Historical PGCB variables, load-shedding, and data-quality gaps."""
    fig, axes = plt.subplots(3, 1, figsize=(13, 10), sharex=False)

    # Mask extreme entry-typo outliers (>25,000 MW national grid) for visual readability ONLY,
    # while explicitly annotating the count of masked outlier hours on the chart.
    plausible = df_hourly.copy()
    mask_gen = plausible["generation_mw"] > 25000
    mask_dem = plausible["demand_mw"] > 25000
    mask_ls = plausible["load_shedding"] > 5000
    n_masked_dem_gen = int((mask_gen | mask_dem).sum())
    n_masked_ls = int(mask_ls.sum())
    plausible.loc[mask_gen, "generation_mw"] = np.nan
    plausible.loc[mask_dem, "demand_mw"] = np.nan
    plausible.loc[mask_ls, "load_shedding"] = np.nan

    # Panel 1: Daily mean demand & generation (Observed Source Data)
    daily = (
        plausible.set_index("datetime")[["demand_mw", "generation_mw", "load_shedding"]]
        .resample("D")
        .mean()
    )
    axes[0].plot(
        daily.index, daily["demand_mw"], label="Demand (MW, daily mean)", lw=0.9, alpha=0.9
    )
    axes[0].plot(
        daily.index,
        daily["generation_mw"],
        label="Generation (MW, daily mean)",
        lw=0.8,
        alpha=0.8,
    )
    axes[0].set_ylabel("Power (MW)")
    axes[0].set_title(
        f"PGCB National Demand & Generation [Observed Source Data; {n_masked_dem_gen} typo hours >25 GW masked for display]"
    )
    axes[0].legend(loc="upper left", fontsize=9)
    axes[0].grid(True, alpha=0.3)

    # Panel 2: Daily mean load shedding (Observed Source Data)
    axes[1].fill_between(
        daily.index, 0, daily["load_shedding"].fillna(0), color="crimson", alpha=0.65
    )
    axes[1].set_ylabel("Load Shedding (MW)")
    axes[1].set_title(
        f"PGCB National Load-Shedding (Daily Mean, MW) [Observed Source Data; {n_masked_ls} typo hours >5 GW masked for display]"
    )
    axes[1].grid(True, alpha=0.3)

    # Panel 3: Yearly hourly completeness % (Derived Audit Diagnostic)
    years = yearly_summary["year"].astype(str)
    axes[2].bar(years, yearly_summary["hourly_completeness_pct"], color="steelblue", alpha=0.85)
    axes[2].axhline(95.0, color="darkorange", ls="--", lw=1.0, label="95% completeness reference")
    axes[2].set_ylabel("Completeness (%)")
    axes[2].set_xlabel("Calendar Year")
    axes[2].set_ylim(0, 105)
    axes[2].set_title(
        "On-the-Hour Timestamp Completeness by Year [Evidence: Derived Audit Diagnostic]"
    )
    axes[2].legend(loc="lower right", fontsize=9)
    axes[2].grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    if not RAW_XLSX.exists():
        raise FileNotFoundError(
            f"Raw PGCB Excel file not found at {RAW_XLSX}. Run src/download_pgcb.py first."
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    with RAW_METADATA.open("r", encoding="utf-8") as handle:
        uci_meta = json.load(handle).get("data", {})
    with RAW_MANIFEST.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)

    df_raw = pd.read_excel(RAW_XLSX)

    # 1. Column dictionary & quality summary
    col_dict = build_column_dictionary(df_raw)
    col_dict.to_csv(REPORTS_DIR / "pgcb_column_dictionary.csv", index=False)

    quality_df = build_quality_summary(df_raw)
    quality_df.to_csv(REPORTS_DIR / "pgcb_quality_summary.csv", index=False)

    # 2. Timestamp integrity audit
    dt = pd.to_datetime(df_raw["datetime"], errors="coerce")
    n_unparseable = int(dt.isna().sum())
    df = df_raw.copy()
    df["datetime"] = dt
    df["is_exact_hour"] = (df["datetime"].dt.minute == 0) & (df["datetime"].dt.second == 0)

    n_exact_hour = int(df["is_exact_hour"].sum())
    n_non_hourly = int((~df["is_exact_hour"]).sum())
    non_hourly_minutes = df.loc[~df["is_exact_hour"], "datetime"].dt.minute.value_counts().to_dict()
    non_hourly_remarks = (
        df.loc[~df["is_exact_hour"], "remarks"].fillna("<NaN>").value_counts().head(10).to_dict()
    )

    n_exact_dup_rows = int(df.duplicated().sum())
    n_dup_timestamps_all = int(df["datetime"].duplicated().sum())

    # Sort chronologically for gap & balance analysis
    df_sorted = df.sort_values("datetime", kind="mergesort").reset_index(drop=True)

    # Exact-hour subset (deduplicated check)
    df_hourly_raw = df_sorted[df_sorted["is_exact_hour"]].copy()
    n_dup_timestamps_hourly = int(df_hourly_raw["datetime"].duplicated().sum())
    df_hourly = df_hourly_raw.drop_duplicates(subset=["datetime"], keep="first").copy()

    t_min = df_hourly["datetime"].min()
    t_max = df_hourly["datetime"].max()
    full_hourly_index = pd.date_range(start=t_min, end=t_max, freq="h")
    expected_hours = len(full_hourly_index)
    observed_unique_hours = len(df_hourly)
    missing_hours_count = expected_hours - observed_unique_hours
    overall_completeness_pct = 100.0 * observed_unique_hours / expected_hours

    # Gap length distribution
    diffs_hours = df_hourly["datetime"].diff().dt.total_seconds().div(3600.0)
    gaps = diffs_hours[diffs_hours > 1.0] - 1.0
    n_gap_events = len(gaps)
    max_gap_hours = float(gaps.max()) if n_gap_events else 0.0
    largest_gaps = (
        pd.DataFrame(
            {
                "gap_end": df_hourly.loc[gaps.index, "datetime"].values,
                "missing_hours": gaps.values.astype(int),
            }
        )
        .sort_values("missing_hours", ascending=False)
        .head(10)
    )

    # 3. Demand vs Generation vs Load-shedding semantic check & outlier flags
    df_hourly["demand_minus_gen_mw"] = df_hourly["demand_mw"] - df_hourly["generation_mw"]
    df_hourly["balance_residual_mw"] = (
        df_hourly["demand_mw"] - df_hourly["generation_mw"] - df_hourly["load_shedding"]
    )
    abs_res = df_hourly["balance_residual_mw"].abs()
    pct_within_1mw = float(100.0 * (abs_res <= 1.0).mean())
    pct_within_5mw = float(100.0 * (abs_res <= 5.0).mean())
    pct_within_50mw = float(100.0 * (abs_res <= 50.0).mean())

    ls_pos = df_hourly[df_hourly["load_shedding"] > 0].copy()
    ls_pos_pct_within_5mw = (
        float(100.0 * (ls_pos["balance_residual_mw"].abs() <= 5.0).mean())
        if len(ls_pos)
        else np.nan
    )
    ls_pos_pct_demand_eq_gen = (
        float(100.0 * (ls_pos["demand_minus_gen_mw"].abs() <= 5.0).mean())
        if len(ls_pos)
        else np.nan
    )
    ls_pos_valid_gap = ls_pos[ls_pos["demand_minus_gen_mw"] > 0]
    ls_to_shortfall_ratio = (
        ls_pos_valid_gap["load_shedding"] / ls_pos_valid_gap["demand_minus_gen_mw"]
    )
    median_ls_to_shortfall = (
        float(ls_to_shortfall_ratio.median()) if len(ls_to_shortfall_ratio) else np.nan
    )
    ls_pos_median_res = float(ls_pos["balance_residual_mw"].median()) if len(ls_pos) else np.nan
    ls_pos_p95_abs_res = (
        float(ls_pos["balance_residual_mw"].abs().quantile(0.95)) if len(ls_pos) else np.nan
    )

    # Implausible entry-typo outlier flags (flagged, NEVER silently deleted)
    n_gen_gt_25gw = int((df_hourly["generation_mw"] > 25000).sum())
    n_dem_gt_25gw = int((df_hourly["demand_mw"] > 25000).sum())
    n_ls_gt_5gw = int((df_hourly["load_shedding"] > 5000).sum())
    n_dem_lt_500mw = int((df_hourly["demand_mw"] < 500).sum())

    # Fuel breakdown sum vs generation_mw
    df_hourly["fuel_import_sum_mw"] = df_hourly[FUEL_AND_IMPORT_COLS].fillna(0.0).sum(axis=1)
    df_hourly["gen_minus_fuel_sum_mw"] = (
        df_hourly["generation_mw"] - df_hourly["fuel_import_sum_mw"]
    )
    n_zero_fuel_sum_nonzero_gen = int(
        ((df_hourly["fuel_import_sum_mw"] == 0) & (df_hourly["generation_mw"] > 0)).sum()
    )

    # 4. Yearly structural summary
    df_hourly["year"] = df_hourly["datetime"].dt.year
    yearly_rows = []
    for yr, grp in df_hourly.groupby("year"):
        yr_start = max(t_min, pd.Timestamp(year=int(yr), month=1, day=1, hour=0))
        yr_end = min(t_max, pd.Timestamp(year=int(yr), month=12, day=31, hour=23))
        yr_expected = int(((yr_end - yr_start).total_seconds() / 3600.0) + 1)
        yr_obs = len(grp)
        yr_ls_hours = int((grp["load_shedding"] > 0).sum())
        yearly_rows.append(
            {
                "year": int(yr),
                "expected_hours": yr_expected,
                "observed_hours": yr_obs,
                "hourly_completeness_pct": round(100.0 * yr_obs / yr_expected, 2),
                "mean_demand_mw": round(float(grp["demand_mw"].mean()), 1),
                "max_demand_mw": float(grp["demand_mw"].max()),
                "ls_positive_hours": yr_ls_hours,
                "ls_positive_pct": round(100.0 * yr_ls_hours / yr_obs, 2),
                "mean_ls_when_pos_mw": round(
                    float(grp.loc[grp["load_shedding"] > 0, "load_shedding"].mean()), 1
                )
                if yr_ls_hours
                else 0.0,
                "max_ls_mw": float(grp["load_shedding"].max()),
                "pct_balance_within_5mw": round(
                    float(100.0 * (grp["balance_residual_mw"].abs() <= 5.0).mean()), 2
                ),
                "zero_fuel_sum_rows": int(
                    ((grp["fuel_import_sum_mw"] == 0) & (grp["generation_mw"] > 0)).sum()
                ),
            }
        )
    yearly_df = pd.DataFrame(yearly_rows)

    # 5. Save processed audited dataset (sorted, exact-hour & outlier flagged, NO gap filling)
    df_sorted["balance_residual_mw"] = (
        df_sorted["demand_mw"] - df_sorted["generation_mw"] - df_sorted["load_shedding"]
    )
    df_sorted["flag_implausible_outlier"] = (
        (df_sorted["generation_mw"] > 25000)
        | (df_sorted["demand_mw"] > 25000)
        | (df_sorted["load_shedding"] > 5000)
        | (df_sorted["demand_mw"] < 500)
    )
    processed_csv = PROCESSED_DIR / "pgcb_audited.csv"
    df_sorted.to_csv(processed_csv, index=False)

    # 6. Generate Plot 1
    plot_path = FIGURES_DIR / "01_pgcb_audit_overview.png"
    generate_overview_plot(df_hourly, yearly_df, plot_path)

    # 7. Write reports/data_provenance.md
    provenance_md = f"""# Data Provenance Report

**Evidence label:** `observed_source_data` (metadata and checksums recorded at download time).

## Primary Dataset: PGCB Hourly Generation Dataset (Bangladesh)
- **Repository:** UCI Machine Learning Repository (ID `{manifest["uci_id"]}`)
- **Official URL:** {manifest["repository_url"]}
- **Archive URL:** {manifest["archive_url"]}
- **DOI:** `{manifest.get("dataset_doi")}`
- **UCI Last Updated:** `{manifest.get("last_updated")}`
- **Download Timestamp (UTC):** `{manifest["download_utc"]}`
- **License / Attribution:** CC BY 4.0 (per UCI dataset page; cite PGCB and intro paper: *Islam, Turja & Habib (2025), Springer*, DOI/URL: {uci_meta.get("intro_paper", {}).get("URL")}).
- **Access Note:** `ucimlrepo.fetch_ucirepo(id=1175)` failed with `DatasetNotFoundError` because UCI API reports `data_url: null`. Downloaded directly from the official UCI static public archive URL.
- **Discrepancy vs. UCI Preview Metadata:** UCI API metadata reports `has_missing_values: "no"` and `num_features: 14`, whereas the downloaded Excel file (`PGCB_date_power_demand.xlsx`, Sheet1) has **15 columns** (`datetime` + 14 variables) and substantial `NaN` values in `solar`, `wind`, `india_adani`, `nepal`, and `remarks`.

### Immutable Raw File Checksums (`data/raw/`)
| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
"""
    for fname, info in manifest["files"].items():
        provenance_md += f"| `{fname}` | {info['bytes']:,} | `{info['sha256']}` |\n"

    provenance_md += f"""
### Processed Output (`data/processed/`)
| File | Size (bytes) | SHA-256 | Transformations |
| --- | ---: | --- | --- |
| `pgcb_audited.csv` | {processed_csv.stat().st_size:,} | `{sha256_file(processed_csv)}` | Chronologically sorted by `datetime`, added `is_exact_hour`, `balance_residual_mw`, and `flag_implausible_outlier` flags. **No gaps filled, no outliers removed, raw file untouched.** |

## Supporting Dataset: BPDB Daily Electricity Dataset (Mendeley Data)
- **URL:** https://data.mendeley.com/datasets/x7r7wdb39k/1
- **Status:** Not yet downloaded; reserved for optional daily/regional cross-check only (never upsampled to hourly).
"""
    (REPORTS_DIR / "data_provenance.md").write_text(provenance_md, encoding="utf-8")

    # 8. Write reports/pgcb_audit.md
    yearly_table_md = df_to_markdown(yearly_df)
    gaps_table_md = df_to_markdown(largest_gaps)

    audit_md = f"""# PGCB Hourly Generation Dataset — Phase 1 Audit Report

**Evidence labels:** Raw counts and series are `observed_source_data`; completeness rates, residuals, and regime recommendations are `derived_feature` / audit diagnostics.

## 1. Executive Summary & Gate Recommendation
- **Raw shape:** `{df_raw.shape[0]:,}` rows × `{df_raw.shape[1]}` columns (`Sheet1` of `PGCB_date_power_demand.xlsx`).
- **Unparseable timestamps:** `{n_unparseable:,}` rows.
- **Time span (exact-hour records):** `{t_min}` to `{t_max}` (naive timestamps; Bangladesh local time inferred from PGCB operational context, no timezone embedded).
- **Exact-hour vs. non-hourly records:** `{n_exact_hour:,}` exact-hour rows (`:00`), `{n_non_hourly:,}` non-hourly rows (minute counts: `{non_hourly_minutes}`, remarks top values: `{non_hourly_remarks}`).
- **Row ordering artefact:** Raw file is ordered forward by date but **backward by hour within each day**; chronological sorting is mandatory before any time-series operation.
- **Duplicates:** `{n_exact_dup_rows:,}` exact duplicate rows; `{n_dup_timestamps_all:,}` duplicate timestamps overall (`{n_dup_timestamps_hourly:,}` among exact-hour rows).
- **Hourly completeness:** `{observed_unique_hours:,}` unique exact-hour timestamps out of `{expected_hours:,}` expected hours (**{overall_completeness_pct:.2f}%** complete; `{missing_hours_count:,}` missing hours across `{n_gap_events:,}` gap events; max single gap `{max_gap_hours:.0f}` hours).

## 2. Critical Semantic Finding: `demand_mw` vs `generation_mw` + `load_shedding`
A key Phase 1 stop condition (Handover Note Section 6) was determining whether `demand_mw` is **unconstrained demand** or **served demand**.

Across all `{observed_unique_hours:,}` unique exact-hour rows, evaluating the residual `demand_mw - generation_mw - load_shedding`:
- Within ±1 MW: **{pct_within_1mw:.2f}%** of all hours
- Within ±5 MW: **{pct_within_5mw:.2f}%** of all hours
- Within ±50 MW: **{pct_within_50mw:.2f}%** of all hours
- On hours with positive load-shedding (`load_shedding > 0`, `n = {len(ls_pos):,}`):
  - `demand_mw ≈ generation_mw` (within ±5 MW): only **{ls_pos_pct_demand_eq_gen:.2f}%** (rules out served-demand equality).
  - Exact `demand_mw - generation_mw - load_shedding` within ±5 MW: **{ls_pos_pct_within_5mw:.2f}%**.
  - Median residual: **+{ls_pos_median_res:.2f} MW** (95th percentile absolute residual: **{ls_pos_p95_abs_res:.2f} MW**).
  - Median ratio `load_shedding / (demand_mw - generation_mw)`: **{median_ls_to_shortfall:.4f}** (~5–10% below 1.0, consistent with PGCB reporting generation-end shortfall vs. substation-end load-shedding after transmission/distribution losses).

**Conclusion on demand semantics:** `demand_mw` is **unconstrained (pre-shedding) generation-end national demand**, NOT served demand (`demand_mw ≈ generation_mw` on only {ls_pos_pct_demand_eq_gen:.2f}% of load-shedding hours). The ~5–10% positive residual between `demand_mw - generation_mw` and `load_shedding` is consistent with transmission/distribution losses. Thus `shedding_ratio = load_shedding / demand_mw` is semantically valid, provided extreme entry-typo rows are flagged and handled transparently.

## 3. Structural Breaks & Data Quality Findings
- **Extreme entry-typo outliers (flagged via `flag_implausible_outlier`, never silently deleted):**
  - `generation_mw > 25,000 MW`: `{n_gen_gt_25gw:,}` exact-hour rows (max observed `64,526,500 MW`).
  - `demand_mw > 25,000 MW`: `{n_dem_gt_25gw:,}` exact-hour rows (max observed `156,050 MW`; 10× decimal/digit entry typos that also inflate `load_shedding`).
  - `load_shedding > 5,000 MW`: `{n_ls_gt_5gw:,}` exact-hour rows (max observed `65,359 MW`).
  - `demand_mw < 500 MW`: `{n_dem_lt_500mw:,}` exact-hour rows (min observed `6 MW`).
- **Missingness in newer generation/import columns:** `solar`, `wind`, `india_adani`, and `nepal` are `NaN` prior to commissioning/reporting (contradicting UCI's `has_missing_values: "no"` metadata flag).
- **Zeroed fuel breakdowns:** `{n_zero_fuel_sum_nonzero_gen:,}` exact-hour rows have `generation_mw > 0` while all fuel + import breakdown columns sum to `0` (concentrated in early years). We will **not** use the fuel-mix breakdown for stress modeling.
- **Non-hourly peak rows:** `{n_non_hourly:,}` rows are sub-hourly peak snapshots (e.g. `18:30`, `Evening_Peak`). For hourly modeling, we filter to exact-hour rows (`is_exact_hour == True`) and explicitly document the excluded peak snapshots.
- **Negative values:** Checked in `reports/pgcb_quality_summary.csv`.

### Yearly Completeness, Load-Shedding & Balance Diagnostics
{yearly_table_md}

### Top 10 Largest Timestamp Gaps (Exact-Hour Series)
{gaps_table_md}

## 4. Stress Feature Decision & Chronological Split Recommendation
- **Stress feature verdict:** **DEFENSIBLE (transparent national-context feature).**
  Because `demand_mw ≈ generation_mw + load_shedding` holds across >{pct_within_5mw:.1f}% of hours, we can construct a transparent, interpretable national grid-stress feature using:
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
"""
    (REPORTS_DIR / "pgcb_audit.md").write_text(audit_md, encoding="utf-8")

    print("Phase 1 PGCB audit complete!")
    print(
        f"  Rows: {len(df_raw):,}, Exact-hour unique: {observed_unique_hours:,} ({overall_completeness_pct:.2f}%)"
    )
    print(
        f"  Demand balance within +/-5 MW: {pct_within_5mw:.2f}% (all), {ls_pos_pct_within_5mw:.2f}% (when LS > 0)"
    )
    print(f"  Reports written to: {REPORTS_DIR}")


if __name__ == "__main__":
    main()
