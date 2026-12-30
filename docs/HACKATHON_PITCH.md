# GridForge — Hackathon Pitch & 2-Minute Live Demo Guide

*All numbers below trace directly to frozen held-out run `run_ca654341` (180 synthetic 72-hour scenarios, 243 distinct PGCB held-out 24h blocks, seed `202699`, SciPy HiGHS MILP) and comply with Section 30.2 honest-claim rules.*

---

## 1. One-Sentence Pitch
In a reproducible simulation of a Bangladesh small business with grid, battery, and diesel backup, an uncertainty-aware stochastic MPC dispatch policy (`P3`) reduced total operating objective by **75.1 BDT per 72-hour episode** (95% CI `[66.7, 83.9]`, winning on **98.9%** of 180 held-out synthetic scenarios) relative to a validation-tuned threshold controller (`P1b`) while keeping critical blackout energy at **0.00 kWh**—and we openly show where it helps, where it flips (`140 BDT/L` diesel), and its worst individual failure case.

---

## 2. Two-Minute Live Demo Script (Using the Deployed Dashboard)
1. **0:00–0:25 — Problem & Honesty Banner (Top Hero):**
   - Point to the hero & yellow Evidence Notice: *"Small shops in Bangladesh juggle unreliable grid supply, expensive diesel, and battery wear. We audited 92,650 hours of real PGCB national grid data (2015–2025) for grid-stress context—catching real 10× entry typos and a 5–10% T&D loss factor—and built a transparent synthetic outage benchmark without claiming real shop data we don't have."*
2. **0:25–1:00 — Interactive Dispatch Explorer (Section 1):**
   - Hover across the **Example High-Stress Scenario** timeline to show exact hourly Grid Import, Diesel Gen, and Battery SOC %.
   - Click between `P1b_tuned_35`, `P3_stoch_mpc`, and `P4_oracle (Lower Bound)` cards to show how `P3` avoids unnecessary diesel starts while keeping `0.000 kWh` critical unserved energy.
3. **1:00–1:30 — Statistical Rigor & 9 Families (Sections 2–4):**
   - Show the **9 Scenario Families** grid and **Paired Bootstrap 95% CIs**:
     - `P3` vs `P1` (untuned 25%): **-103.1 BDT**, eliminates `0.05 kWh` critical ENS.
     - `P3` vs `P1b` (validation-tuned 35%): **-75.1 BDT** (95% CI `[-83.9, -66.7]`).
     - `P3` vs `P2` (deterministic forecast MPC): **-5.3 BDT** (statistically significant, but below our pre-registered 25 BDT bar—showing most of the gain comes from rolling-horizon optimization itself!).
     - `P3_misspec_low` (wrong outage model): degrades by only **+2.6 BDT** and still beats `P1b` by **-72.5 BDT**.
4. **1:30–2:00 — Sensitivity Flip, Failure Case & Next Step (Sections 5–7):**
   - Click the **Sensitivity Tornado** to zoom in: `P3` wins across `LOW`/`MEDIUM`/`HIGH` outage mappings and `6`/`12`/`24 kWh` batteries, **but flips at `140 BDT/L` diesel (-19.9 BDT)** because a 12-hour lookahead skips pre-charging before long outages.
   - Show the **Mandatory Failure Case** (`+29.4 BDT` vs `P1b`) and end on the real-world validation path: *"Next step: plug in an anonymized 15-minute meter & outage log from a volunteer Dhaka shop as an out-of-sample validation case."*

---

## 3. Quick Deployment Checklist Before Judging
1. **Vercel Live URL (Primary):** Import `https://github.com/Ashikur14r/GridForge` on [vercel.com](https://vercel.com) → click **Deploy** (`vercel.json` automatically serves `reports/dashboard.html` at `/`).
2. **Offline Wi-Fi Backup:** Keep `reports/dashboard.html` open in a local browser tab—it is 100% self-contained and needs zero internet!
3. **Reproducibility Flex:** If a judge asks *"Can I verify this?"*, show `pytest` (`19/19` passing), `docs/PREREGISTRATION.md`, and `reports/experiment_results/run_ca654341/metadata.json` with SHA-256 config hashes.
