# GridForge — Hackathon Pitch & 3-Minute Live Demo Guide (v1.2)

*All numbers trace strictly to frozen v1.1 held-out run `run_b160db1a` (git commit `f8ab08d`, 135 synthetic 72-hour scenarios, 200 distinct sampled days out of 338 eligible PGCB held-out 24h blocks, seed `202699`, HiGHS MILP) and additive `block_bootstrap_check.csv`.*

**Live URLs:** https://gridforge-flax.vercel.app (Vercel primary) · https://ashikur14r.github.io/GridForge/ (GitHub Pages mirror) · Offline backup: `reports/index.html`.

---

## 1. 60-Second Pitch
> "When the grid drops at a small shop in Bangladesh, the owner has to choose every hour: drain the battery, burn noisy diesel fuel, or shed load. Most hackathon demos tune simulations until their smartest AI wins. **GridForge** did the opposite: we audited **92,650 hours** of real Bangladesh national grid data (PGCB, 2015–2025), caught and fixed a phantom-idling diesel bug in our own v1.0 simulator, and built a leakage-tested benchmark of 7 strategies across **135 unseen synthetic 3-day outage scenarios**.
>
> Our honest finding? Under realistic Willans-line fuel burn (`0.35 L/h` idle + `0.28 L/kWh`) and 2-hour minimum generator runtime, an **uncertainty-aware stochastic planner (`P3`) beats a single-forecast planner (`P2`) by 189.21 BDT** on average total objective (block-aware 95% CI `[-237.15, -130.96]`). Against a well-tuned threshold rule (`P1b`), `P3` wins **55.6%** of individual scenarios — yet still trails on average by **32.74 BDT** because of rare severe back-to-back outage bursts, which we expose with a full cost-component breakdown. Everything is MIT open-source, reproducible, and honest about what is synthetic."

---

## 2. Three-Minute Live Dashboard Demo (Start Straight on an Outage Timeline!)
1. **0:00–0:45 — Open with One Outage Timeline (Click *"Explore an Outage →"*):**
   - Open **Inspect Failure Case (P1b vs P3)** to select the failure scenario and side-by-side view.
   - Click **`⇄ Compare: Tuned Rule (P1b) vs. Smart Planner (P3)`** so judges see both synchronized timelines side-by-side!
   - Point out the **Pre-Outage Battery SOC chips** (`D1 13:00 → XX%`), generator starts & runtime, red outage shading, blue grid line, amber diesel line, and green battery curve (20%–90%).
   - State the scope clearly: *"PGCB national stress is real observed data; site-level outages are synthetic scenarios."*
2. **0:45–1:25 — Show `P3` Beating `P2` by `189.21 BDT`:**
   - Scroll to **Top 3 Findings** / **Full Results Table**: highlight that `P3` and `P2` share the **exact same causal `ForecastModel`**, differing only in planning for 6 possible outage futures vs. 1 best guess.
   - `P3` saves **`-189.21 BDT`** average total objective (block-aware 95% CI `[-237.15, -130.96]`, **Confirmed** both statistically and ≥ 25 BDT practically), cuts runs with unmet critical load from `29/135` to `12/135`, and uses `23.2` vs. `8.2 kWh` battery throughput.
3. **1:25–2:00 — Show `P1b` Beating `P3` by `32.74 BDT` on Average:**
   - Show the **honest negative H1 result**: `P1b_tuned_30` finishes **`32.74 BDT` lower** than `P3` on average total objective (`25.20 BDT` lower on adjusted operating cost), with only **`2/135`** runs with unmet critical load (`0.0006 kWh` mean) vs. **`12/135`** (`0.0080 kWh`) for `P3`.
   - Emphasize nuance: `P3` still wins **55.6%** of individual scenarios — so the mean deficit comes from heavy-tailed worst cases, not everyday failure.
4. **2:00–2:35 — Walk Through the `+775.01 BDT` Failure-Case Cost Breakdown:**
   - Scroll to **Where the Smart Planner Lost** (`test_medium_combined_high_stress_high_demand_0008_s1437816832`):
     - `P3` drew less grid power (`-352 BDT`) and cycled the battery less (`59.6` vs. `107.9 kWh`), entering unexpected follow-on outages low on charge.
     - That triggered **`6` generator starts (`20 h` runtime)** vs. **`2` starts (`9 h`)** for `P1b`: **`+966 BDT` diesel**, **`+200 BDT` start fees**, and **`+109 BDT` non-critical penalty** — totaling **`+775.01 BDT`**, while both kept critical unmet energy at **`0.000 kWh`**.
5. **2:35–3:00 — `24 kWh` Sensitivity Caveat & Real-World Next Step:**
   - Show the **What-If Sensitivity** section: at `24 kWh` battery, `P3` averaged **`+17.02 BDT`** lower total objective than `P1b` — **but** explicitly tell judges: *"That's across only `N = 18` runs, below our pre-registered `25 BDT` practical bar, with no saved CI — so it's a directional clue for a larger experiment, not a confirmed flip point."*
   - Close with the next step: *"Plug in an anonymized 15-minute meter and outage log from a volunteer Bangladesh shop."*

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
- Keep `reports/index.html` open locally in case venue Wi-Fi drops.
- Keep `pytest -v` (`21/21` passing) and `reports/experiment_results/run_b160db1a/metadata.json` (`git_commit: "f8ab08d"`, config SHA-256) ready if asked for reproducibility proof.

## Why use stochastic optimization if the simple rule wins?
- **`P3` decisively beats deterministic forecasting (`P2`):** `-189.21 BDT` average total objective (block-aware 95% CI `[-237.15, -130.96]`, **Full CI ≥ 25 BDT**), proving that modeling outage uncertainty pays off whenever you use a lookahead planner.
- **`P3` wins `55.6%` of individual scenarios vs. `P1b`**, even though rare severe tails pull its mean `+32.74 BDT` behind `P1b`.
- **Strategic honesty + v1.3 follow-through:** We didn't stop at the null — we pre-registered a `v1.3` addendum (`c52e236`) testing `H = 24h` + `CVaR (β = 0.25)`, **dated Dec 2026 Bangladesh tariffs** (`16.13 BDT/kWh`, `135 BDT/L`), and a **3× larger `24 kWh` sweep (`N = 54`)**. All three confirmed the honest conclusion: `P3_h24_cvar25` didn't close the gap (`−2.06 BDT`, n.s.), higher Dec 2026 fuel widened `P1b`'s lead (`+45.22 BDT`), and the `N = 54` `24 kWh` sweep refuted the `N = 18` apparent flip (`+32.91 BDT`, CI `[+8.63, +61.42]`). That scientific-method story is what separates GridForge from hype-driven demos.
