# GridForge — Hackathon Pitch & 3-Minute Live Demo Guide (v1.3)

*All numbers trace strictly to frozen v1.1 held-out run `run_b160db1a` (git commit `f8ab08d`, 135 synthetic 72-hour scenarios, 200 distinct sampled days out of 338 eligible PGCB held-out 24h blocks, seed `202699`, HiGHS MILP) and additive `block_bootstrap_check.csv`.*

**Live URL:** https://gridforge-flax.vercel.app (Vercel primary) · Offline backup: `reports/gridforge_offline.html`.

---

## 1. 60-Second Pitch (Lead With the Self-Refutation Hook)
> "We tried **four ways** to make the AI planner win — risk aversion (`CVaR`), double lookahead (`24 h`), real **December 2026 Bangladesh prices** (`16.13 BDT/kWh`, `135 BDT/L`), and double battery capacity (`24 kWh`, `N = 54`) — and a **30%-threshold rule (`P1b`) still wins on mean**. So we built the benchmark that tells a small shop **exactly which strategy to pick**, and proved it with pre-registered tests.
>
> GridForge audited **92,650 hours** of real Bangladesh national grid data (PGCB, UCI ID 1175), caught and fixed a phantom-idling diesel bug in our own v1.0 simulator, and found honestly across **135 unseen synthetic 3-day scenarios**: the uncertainty-aware planner (`P3`) **crushes single-forecast planning (`P2`) by `−189.21 BDT`** (block-aware CI `[−237.15, −130.96]`), wins **`55.6%`** of individual runs vs. `P1b`, yet trails `P1b` by **`+32.74 BDT`** on mean — and our `v1.3` addendum (`c52e236`) **refuted** our own `N = 18` `24 kWh` hint at `N = 54` (`+32.91 BDT`, CI `[+8.63, +61.42]`). Zero solver failures, MIT open-source, 100% reproducible."

---

## 2. Three-Minute Live Dashboard Demo (`https://gridforge-flax.vercel.app`)
1. **0:00–0:35 — Open on the 10-Second TL;DR & Decision Guide (`#tldr` → `#guide`):**
   - Show the 3 headline chips above the fold (`−189 BDT vs P2 ✅`, `+33 BDT vs P1b ❌ on mean`, `135 scenarios / 0 failures`), then scroll to **"Which Strategy Should a Shop Actually Pick?"** so judges leave with actionable shop guidance first.
   - State the scope clearly: *"PGCB national stress is real observed data; site-level outages are synthetic scenarios."*
2. **0:35–1:25 — Jump Straight Into the Failure Case (`Inspect Failure Case (P1b vs P3) →`):**
   - Click the preset button in the hero — it jumps directly to `#explorer` on `p3_failure_case` in side-by-side compare mode with the Winner Banner (**`+775.0 BDT`**, `0.000 kWh` crit ENS, **`+4 starts, +11 h` diesel**).
   - Point out the pre-outage SOC chips, colorblind-safe hatched outage bands, dashed amber diesel line, and teal SOC dots.
3. **1:25–2:05 — Show `P3` Beating `P2` (`−189.21 BDT`) & `P1b` Beating `P3` (`+32.74 BDT`):**
   - Highlight the fair comparison: `P3` and `P2` share the **exact same causal `ForecastModel`**, differing only in planning for 6 possible outage futures vs. 1 best guess (`Full CI ≥ 25 BDT`).
   - Show the honest `H1` null: `P1b` leads `P3` by **`32.74 BDT`** on mean objective (`25.20 BDT` adj. op cost) and **`98.5%` vs `91.1%`** of runs serving all critical load.
4. **2:05–2:35 — Walk Through the `+775.01 BDT` Failure-Case Cost Breakdown:**
   - Scroll to `#failure` (`+966 BDT` diesel, `+200 BDT` start fees, `+109 BDT` non-critical penalty, `−352 BDT` grid, `−194 BDT` wear; both kept critical ENS at `0.000 kWh`).
5. **2:35–3:00 — Close on the `v1.3` Self-Refutation (`#addendum`):**
   - Show **Figure 11**: pre-registered `H=24 / CVaR` (`−2.06 BDT`, n.s.), cited Dec 2026 Bangladesh prices (`16.13 BDT/kWh`, `135 BDT/L` → `P1b` lead widened to **`+45.22 BDT`**), and `N = 54` `24 kWh` sweep **refuting** the `N = 18` hint (**`+32.91 BDT`**, CI `[+8.63, +61.42]`). Close with next real-world step: a volunteer shop's anonymized 15-minute meter & outage log.

---

## 3. Judge Q&A Prep (Concise Answers)
- **Originality — Did you invent stochastic MPC?**  
  No. Hybrid battery–diesel SMPC is established literature (Parisio et al. 2014; Sachs & Sawodny 2016). Our contribution is **benchmarking rigor**: auditing 92,650 hours of PGCB data, fixing our own v1.0 phantom-idling bug, enforcing zero future leakage, pre-registering practical thresholds (`25 BDT`), running block-aware cluster bootstrap CIs, and publishing negative and failure-case findings openly.
- **Fairness — Did every strategy face identical conditions?**  
  Yes. All 7 strategies step through the exact same `simulator.step()`, exact same 135 frozen scenarios, exact same fuel/wear/penalty parameters, and `P2` & `P3` share the exact same causal `ForecastModel`. Only `P4_oracle` sees the future — explicitly labeled as a theoretical lower bound only.
- **Real-world savings — Are these savings verified for a real shop?**  
  No — and we never claim they are. Site outages are synthetic, electricity/diesel prices (`13 BDT/kWh`, `105 BDT/L`) are illustrative placeholders, and resolution is hourly. Real-world validation requires dated BERC/BPC tariff verification plus anonymized real shop meter and outage records.
- **Reliability — Did the optimizer fail or fall back?**  
  No. Across all 945 policy-scenario runs, HiGHS MILP recorded **0 solver failures** and **0 rule fallbacks** (mean solve time: `24.35 ms` for `P3`, max `45.18 ms`, well under the `2,000 ms` limit).

## 4. Backup Checklist
- Keep `reports/gridforge_offline.html` open locally in case venue Wi-Fi drops.
- Keep `pytest -v` (full test suite passing) and `reports/experiment_results/run_b160db1a/metadata.json` (`git_commit: "f8ab08d"`, config SHA-256) ready if asked for reproducibility proof.

## Why use stochastic optimization if the simple rule wins?
- **`P3` decisively beats deterministic forecasting (`P2`):** `-189.21 BDT` average total objective (block-aware 95% CI `[-237.15, -130.96]`, **Full CI ≥ 25 BDT**), proving that modeling outage uncertainty pays off whenever you use a lookahead planner.
- **`P3` wins `55.6%` of individual scenarios vs. `P1b`**, even though rare severe tails pull its mean `+32.74 BDT` behind `P1b`.
- **Strategic honesty + v1.3 follow-through:** We didn't stop at the null — we pre-registered a `v1.3` addendum (`c52e236`) testing `H = 24h` + `CVaR (β = 0.25)`, **dated Dec 2026 Bangladesh tariffs** (`16.13 BDT/kWh`, `135 BDT/L`), and a **3× larger `24 kWh` sweep (`N = 54`)**. All three confirmed the honest conclusion: `P3_h24_cvar25` didn't close the gap (`−2.06 BDT`, n.s.), higher Dec 2026 fuel widened `P1b`'s lead (`+45.22 BDT`), and the `N = 54` `24 kWh` sweep refuted the `N = 18` apparent flip (`+32.91 BDT`, CI `[+8.63, +61.42]`). That scientific-method story is what separates GridForge from hype-driven demos.
