# GridForge — Hackathon Pitch & 60-Second / 3-Minute Demo Guide (v1.5)

*All headline numbers trace strictly to frozen v1.1 held-out run `run_b160db1a` (git commit `f8ab08d`, 135 synthetic 72-hour scenarios, 200 distinct sampled days out of 338 eligible PGCB held-out 24h blocks, seed `202699`, HiGHS MILP) and additive `block_bootstrap_check.csv`, with follow-up checks in `v1_3_exploratory` and `v1_5_research`.*

**Live URL:** https://gridforge-flax.vercel.app (main overview + `/research.html` full details) · Offline backup: `site/gridforge_offline.html`.

---

## 1. Memorable Opening Line (Say This First)
> **"A simple tuned rule beat our stochastic planner on average, and here is the case where the planner failed worst."**

### 60-Second Core Demo (Then Stop for Questions)
1. **0:00–0:10 — State the honest verdict:** Open `https://gridforge-flax.vercel.app/` and read the opening line above. Point to the shop-owner box (*"Start diesel at 30% battery (`P1b`) and recharge to 90% when grid power returns — simulated setup, synthetic outages"*).
2. **0:10–0:55 — Click `Inspect Failure Case (P1b vs P3)` and walk the Explorer:** Show the side-by-side timeline (`+775.0 BDT`, `0.000 kWh` critical ENS, **`+4` extra generator starts & `+11 h` diesel** for `P3` because repeated outages arrived beyond its 12-hour lookahead). Hover 1–2 outage bands to show pre-outage SOC.
3. **0:55–1:00 — Close & stop:** *"Our follow-up hybrid (`P3_hybrid`, designed after seeing `P3` lose) narrows that gap to `+4.58 BDT` — close to `P1b`, not better. Happy to take questions."*

---

## 2. Optional 3-Minute Extended Walkthrough (If Judges Want More)
1. **0:00–0:35 — Headline & Shop Guidance (`#overview` → `#guide`):**
   - Show the 10-second chips above the fold (`+33 BDT vs P1b`, `P3_hybrid +5 BDT`, `−189 BDT vs P2`, `135 scenarios / 0 failures`), then note honestly that `P3` trailed **all three rules** (`P1b +32.74`, `P1c +23.95`, `P1 +19.24 BDT`) on mean objective while cutting untuned `P1`'s unmet critical load.
2. **0:35–1:25 — Failure Case in Explorer (`#explorer`):**
   - Compare `P1b` vs `P3` side-by-side (`+775.0 BDT`, `+4 starts`, `+11 h` diesel), highlighting colorblind-safe hatched outage bands, dashed amber diesel line, and teal SOC dots.
3. **1:25–2:05 — Cost Breakdown (`#failure`) & Trade-Off (`#tradeoff`):**
   - Show the `+775.01 BDT` breakdown (`+966` diesel, `+200` start fees, `+109` non-critical penalty, `−352` grid, `−194` wear) and explain `P3` vs `P2` (`−189.21 BDT`, identical causal `ForecastModel`).
4. **2:05–2:35 — Post-Hoc Hybrid & `N = 54` Sweeps (`#v15` → `/research.html`):**
   - Note explicitly that `P3_hybrid` was **designed after seeing `P3` lose** (tested on fresh seeds, `N = 54`, `+4.58 BDT`, CI straddles zero — close to `P1b`, not better). Show `6 kWh` (`99.6%` critical ENS cut, objective CI crosses zero) and `24 kWh` reversal (`+32.91 BDT` for `P1b` at `N = 54`).
5. **2:35–3:00 — Honest Limits (`#assumptions`):**
   - Point out that site outages are synthetic, there is no measured shop meter log yet, and the 10-year CAPEX/payback table on `/research.html` is an **analytical formula estimate (not simulator output)** with hand-set battery-coverage shares.

---

## 3. Judge Q&A Prep (Concise Answers)
- **Originality — Did you invent stochastic MPC?**  
  No. Hybrid battery–diesel SMPC is established literature (Parisio et al. 2014; Sachs & Sawodny 2016). Our contribution is **benchmarking rigor**: auditing 92,650 hours of PGCB data, fixing our own v1.0 phantom-idling bug, enforcing zero future leakage, pre-registering practical thresholds (`25 BDT`), running block-aware cluster bootstrap CIs, and publishing negative and failure-case findings openly.
- **Fairness — Did every strategy face identical conditions?**  
  Yes. All 7 strategies step through the exact same `simulator.step()`, exact same 135 frozen scenarios, exact same fuel/wear/penalty parameters, and `P2` & `P3` share the exact same causal `ForecastModel`. Only `P4_oracle` sees the future — explicitly labeled as a theoretical lower bound only.
- **Why is the 7-day (`168h`) loss `+162 BDT` vs. `+33 BDT` in the 3-day test?**  
  Outage intensity is nearly identical (`3.74 h/day` vs. `3.58 h/day` in Study 7 `72h`), yet `P3 − P1b` nearly doubles per day (`+23.15 BDT/day` vs. `+10.91–13.76 BDT/day`), `P3`'s win rate drops from `55.6%` to `29.6%`, and median diff flips to `+96.64 BDT`. Once the initial `70%` starting SOC buffer wears off across multi-day cycling, `P3` incurs `+0.93` extra starts (`+46.30 BDT`), `+2.52 h` extra diesel runtime, and `+12.54 BDT` extra unserved penalty.
- **Was `P3_hybrid` truly pre-registered?**  
  It was pre-registered *before* running its fresh `val`/`test` seeds (`202801` / `202805`), **but** it is honestly labeled a **post-hoc follow-up design** created after seeing `P3_base` lose to `P1b` in `run_b160db1a`.
- **Is the payback table simulated?**  
  No — it is clearly labeled an **analytical formula estimate (not simulator output)** using hand-set battery-coverage shares (`95%` down to `50%`, where `High`/`Severe` assume partial grid recharging beyond one `3.23 h/day` charge), accompanied by a `−20 pp` conservative sensitivity range (`3.7–7.8 yr` payback).
- **Real-world savings — Are these savings verified for a real shop?**  
  No — and we never claim they are. Site outages are synthetic and resolution is hourly. Even 1–2 weeks of anonymized meter and outage logs from a volunteer shop would be the next sanity check.
- **Reliability — Did the optimizer fail or fall back?**  
  No. Across all 945 frozen policy-scenario runs, HiGHS MILP recorded **0 solver failures** and **0 rule fallbacks** (mean solve time: `24.35 ms` for `P3`, max `45.18 ms`, well under the `2,000 ms` limit).

## 4. Backup Checklist
- Keep `site/gridforge_offline.html` open locally in case venue Wi-Fi drops.
- Keep `pytest -v` (full test suite passing) and `reports/experiment_results/run_b160db1a/metadata.json` (`git_commit: "f8ab08d"`, config SHA-256) ready if asked for reproducibility proof.
