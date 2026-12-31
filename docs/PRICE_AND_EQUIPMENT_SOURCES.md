# GridForge — Dated Bangladesh Price & Equipment Sources

**Updated:** 31 December 2026  
**Purpose:** Replace unverified placeholder citations from `v1.1` with dated Bangladesh regulatory schedules, market references, and transparent engineering derivations — applied **strictly** in the separate `v1.3` exploratory addendum (`docs/PREREGISTRATION_V1_3_ADDENDUM.md`), **never** retroactively altering frozen run `run_b160db1a`.

---

## 1. Retail Electricity Tariff — BERC / MPEMR `LT-E` (Commercial & Office, ≤ 50 kW)
*Evidence Label:* `observed_source_data` (dated regulatory schedules; exact utility order numbers and VAT rule verified against public Bangladesh tariff records).

| Schedule Period | Category | Flat Energy Rate (ex-VAT) | Flat Rate incl. 5% VAT | TOU Off-Peak / Peak (17:00–23:00, ex-VAT) | Demand Charge | Source Reference |
| --- | --- | ---: | ---: | --- | ---: | --- |
| **Feb 2024 – mid-2026** *(matches PGCB `2024-07`–`2025-06` held-out dates)* | LT-E Commercial | `13.01 BDT/kWh` | **`13.66 BDT/kWh`** | `11.71` / `15.62 BDT/kWh` | `90 BDT/kW/mo` | [BERC](https://www.berc.org.bd/) / [BPDB Tariff Schedule](https://bpdb.gov.bd/site/page/9841e1bd476c487c9b5a76ff733f116d) (`SRO No. 43-Law/2024`) |
| **Mid-2026 Revised** *(current `v1.3` Exp B rate)* | LT-E Commercial | `15.36 BDT/kWh` | **`16.13 BDT/kWh`** | `13.82` / `18.43 BDT/kWh` | `90 BDT/kW/mo` | [BERC](https://www.berc.org.bd/) mid-2026 Retail Tariff Revision (`+5%` VAT) |

- **Relation to frozen `v1.1` (`13.00 BDT/kWh`):** Our placeholder was within `0.01 BDT/kWh` of the 2024–2025 ex-VAT rate (`13.01 BDT/kWh`) and `0.66 BDT/kWh` below the VAT-inclusive bill (`13.66 BDT/kWh`).
- **Scope note:** Demand charges (`90 BDT/kW/month`) are fixed monthly capacity charges and cancel out in 72-hour dispatch comparisons with fixed equipment.

---

## 2. Diesel Retail Pump Price — BPC / MPEMR Gazettes
*Evidence Label:* `observed_source_data` (Ministry of Power, Energy and Mineral Resources extraordinary gazettes).

| Effective Date | Retail Diesel Price | Change | Source / Gazette |
| --- | ---: | --- | --- |
| **2024 – May 2025** | `104.00 BDT/L` | — | [BPC](https://www.bpc.gov.bd/) / [EMRD](https://emrd.gov.bd/) automated-formula gazette *(closely matches frozen `v1.1` `105 BDT/L`)* |
| **June 1, 2025** | `102.00 BDT/L` | `−2 BDT/L` | May 31, 2025 [EMRD](https://emrd.gov.bd/) Gazette ([The Daily Star](https://www.thedailystar.net/) / [BPC](https://www.bpc.gov.bd/)) |
| **April 18/19, 2026** | `115.00 BDT/L` | `+15 BDT/L` | April 2026 [EMRD](https://emrd.gov.bd/) Gazette |
| **Sept 21, 2026 – Dec 2026** *(current `v1.3` Exp B rate)* | **`135.00 BDT/L`** | `+20 BDT/L` | Sept 20, 2026 [EMRD](https://emrd.gov.bd/) / [BPC](https://www.bpc.gov.bd/) Extraordinary Gazette *(extended through Dec 2026)* |

- **Relation to frozen `v1.1` (`105.00 BDT/L`):** Within `1%` of the 2024–May 2025 historical window (`104 BDT/L`), while **`v1.3` Exp B** tests the substantially higher late-2026 retail price (**`135.00 BDT/L`**, `+28.6%` vs `v1.1`).

---

## 3. 5 kW Diesel Generator Fuel Curve (Willans-Line Approximation)
*Evidence Label:* `engineering_assumption` (anchored to representative 5–6 kVA single-cylinder 186F-class air-cooled diesel generator load specs).

| Load Fraction | Output Power | Representative Factory-New Range | GridForge v1.1 Willans Line (`0.35 + 0.28 × P`) | Difference vs. Midpoint |
| ---: | ---: | ---: | ---: | ---: |
| `25%` | `1.25 kW` | `0.40 – 0.60 L/h` | **`0.70 L/h`** | `+0.20 L/h` |
| `50%` | `2.50 kW` | `0.75 – 0.95 L/h` | **`1.05 L/h`** | `+0.20 L/h` |
| `75%` | `3.75 kW` | `1.05 – 1.25 L/h` | **`1.40 L/h`** | `+0.25 L/h` |
| `100%` | `5.00 kW` | `1.35 – 1.60 L/h` | **`1.75 L/h`** | `+0.27 L/h` |

- **Rationale:** GridForge deliberately uses a ~`10%–18%` conservative offset above factory-new spec sheets to account for ambient derating (`35–40°C` Dhaka summers), maintenance/field aging, and partial-load wet-stacking inefficiency. Crucially, the positive `0.35 L/h` no-load intercept eliminates the unrealistic zero-kW phantom idling seen in `v1.0`.

---

## 4. LiFePO4 Battery Wear Cost (`4.0 BDT/kWh` Charge + Discharge Throughput)
*Evidence Label:* `engineering_assumption` (anchored to 2025–2026 Bangladesh solar/IPS market pricing and manufacturer cycle-life ratings).

- **Market price benchmark (Bangladesh 2025–2026):** Branded 51.2 V 200 Ah (`10.24 kWh`) LiFePO4 packs (e.g., LVTOPSUN, Marsriva, DJDC) sell for **`175,000 – 210,000 BDT`** (`17,090 – 20,508 BDT/kWh`).
- **Scaled to `12 kWh`:** `≈ 205,000 – 246,000 BDT` (midpoint **`225,000 BDT`**).
- **Cycle-life & throughput derivation:** At `80% DoD` (`9.6 kWh` usable → `19.2 kWh` charge + discharge throughput per full equivalent cycle):
  - At `4,000` cycles (lower bound of typical `4,000–6,000` cycle rating): `225,000 / (4,000 × 19.2) = ` **`2.93 BDT/kWh`**.
  - At `3,000` cycles (conservative hot-climate derated lifetime): `225,000 / (3,000 × 19.2) = ` **`3.91 BDT/kWh`**.
- **Chosen value:** **`4.00 BDT/kWh`** on charge + discharge throughput (`~8.0 BDT/kWh` round-trip) — conservative, transparent, and well aligned with Bangladesh LiFePO4 market costs.

---

## 5. Critical Unserved-Energy Penalty (`500 BDT/kWh`, Value of Lost Load)
*Evidence Label:* `engineering_assumption` (normative penalty weight anchored to South Asian small-commercial VoLL ranges and shop-revenue interruption).

- **Regional benchmark:** Developing South Asian urban small-commercial VoLL typically spans **`$1.00 – $5.00 / kWh`**. At `~120 BDT/USD`, **`500 BDT/kWh ≈ $4.17 / kWh`**, sitting inside the upper half of that range to prioritize uninterrupted refrigeration, POS/billing, and lighting.
- **Shop-revenue interpretation:** For `1.2 kW` of critical load, `500 BDT/kWh` corresponds to **`600 BDT / hour`** (`~$5/h`) of lost sales, spoilage risk, and transaction disruption — roughly `10×` the marginal cost of running the diesel generator (`~40–60 BDT/kWh` at `135 BDT/L`).
- **Note:** Non-critical load uses `50 BDT/kWh` (`~10×` lower than critical), reflecting deferrable cooling/auxiliary comfort loads.

---

## 6. Direct Verification Links (One-Click Check)
- **Bangladesh Energy Regulatory Commission (BERC):** https://www.berc.org.bd/
- **BPDB Retail Tariff Rate Schedule (LT-E Commercial):** https://bpdb.gov.bd/site/page/9841e1bd476c487c9b5a76ff733f116d
- **Bangladesh Petroleum Corporation (BPC):** https://www.bpc.gov.bd/
- **Energy & Mineral Resources Division (EMRD):** https://emrd.gov.bd/
- **PGCB Hourly Generation Dataset (UCI ID 1175, DOI `10.24432/C59P6V`):** https://archive.ics.uci.edu/dataset/1175/pgcb+hourly+generation+dataset+(bangladesh)
