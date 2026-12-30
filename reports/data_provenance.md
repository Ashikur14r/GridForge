# Data Provenance Report

**Evidence label:** `observed_source_data` (metadata and checksums recorded at download time).

## Primary Dataset: PGCB Hourly Generation Dataset (Bangladesh)
- **Repository:** UCI Machine Learning Repository (ID `1175`)
- **Official URL:** https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)
- **Archive URL:** https://archive.ics.uci.edu/static/public/1175/pgcb+hourly+generation+dataset+(bangladesh).zip
- **DOI:** `10.24432/C59P6V`
- **UCI Last Updated:** `Wed Jun 18 2025`
- **Download Timestamp (UTC):** `2026-12-30T14:08:58.197629+00:00`
- **License / Attribution:** CC BY 4.0 (per UCI dataset page; cite PGCB and intro paper: *Islam, Turja & Habib (2025), Springer*, DOI/URL: https://link.springer.com/article/10.1007/s42488-025-00140-9).
- **Access Note:** `ucimlrepo.fetch_ucirepo(id=1175)` failed with `DatasetNotFoundError` because UCI API reports `data_url: null`. Downloaded directly from the official UCI static public archive URL.
- **Discrepancy vs. UCI Preview Metadata:** UCI API metadata reports `has_missing_values: "no"` and `num_features: 14`, whereas the downloaded Excel file (`PGCB_date_power_demand.xlsx`, Sheet1) has **15 columns** (`datetime` + 14 variables) and substantial `NaN` values in `solar`, `wind`, `india_adani`, `nepal`, and `remarks`.

### Immutable Raw File Checksums (`data/raw/`)
| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| `pgcb_uci_metadata.json` | 2,390 | `3cbbb1ccc0c64789b4f6e82f519ece9986cc098b942720bf0a26219507be34fe` |
| `pgcb_uci_1175.zip` | 7,047,306 | `056152d333735c27b88eec0192d4ce3dba80a61b6fc92ac62c00cf592609fb4b` |
| `pgcb_uci_1175/PGCB_date_power_demand.xlsx` | 7,121,844 | `cd10a95b98033594b70ff176d69e9feaa2ade5f43b8ae4e5640a0f9deabc9da1` |

### Processed Output (`data/processed/`)
| File | Size (bytes) | SHA-256 | Transformations |
| --- | ---: | --- | --- |
| `pgcb_audited.csv` | 8,035,461 | `9834300e47f3080b9dbdcd2327961545f4e15efa8b486135d8850c6da4be2ec3` | Chronologically sorted by `datetime`, added `is_exact_hour`, `balance_residual_mw`, and `flag_implausible_outlier` flags. **No gaps filled, no outliers removed, raw file untouched.** |

## Supporting Dataset: BPDB Daily Electricity Dataset (Mendeley Data)
- **URL:** https://data.mendeley.com/datasets/x7r7wdb39k/1
- **Status:** Not yet downloaded; reserved for optional daily/regional cross-check only (never upsampled to hourly).
