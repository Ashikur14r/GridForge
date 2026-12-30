# GridForge — Hackathon Pitch & 2-Minute Live Demo Guide (v1.1)

*All numbers below trace directly to frozen v1.1 held-out run `run_b160db1a` (git commit `f8ab08d`, 135 synthetic 72-hour scenarios, 200 distinct PGCB held-out 24h blocks, seed `202699`, SciPy HiGHS MILP) and comply with Section 30.2 honest-claim rules.*

**Live Production URLs:** https://gridforge-ashikur3.vercel.app (Vercel) · https://ashikur14r.github.io/GridForge/ (GitHub Pages mirror)

---

## 1. One-Sentence Pitch
Most hackathon projects tune benchmarks until their smartest algorithm wins; **GridForge** audited 92,650 hours of real PGCB national grid data, caught and fixed a phantom-idling diesel physics bug in our own v1.0 model, and showed honestly that under realistic Willans-line fuel burn (`0.35 L/h` idle + `0.28 L/kWh`), **uncertainty-aware stochastic MPC (`P3`) crushes deterministic MPC (`P2`) by 189.2 BDT** (95% CI `[149.7, 230.3]`) and wins **55.6%** of scenarios against a strong tuned rule (`P1b_tuned_30`) — while `P1b` still wins on **mean** cost by `32.7 BDT` due to rare heavy-tail outage bursts.

---

## 2. Two-Minute Live Demo Script (Using https://gridforge-ashikur3.vercel.app)
1. **0:00–0:25 — Problem, Real Data Audit & Honesty (Hero Banner):**
   - Point to the Evidence Notice: *"Small shops in Bangladesh juggle unreliable grid supply, diesel fuel burn, and battery wear. We audited 92,650 hours of real PGCB data (2015–2025) — catching 10× entry typos and a ~5–10% T&D loss factor — and built a strictly leakage-tested, open-source synthetic outage benchmark."*
2. **0:25–1:00 — Interactive Dual-Panel Dispatch Explorer (Section 1):**
   - Switch between scenarios (all 9 families + high-stress + failure case) and hover/scrub any hour on desktop or phone to inspect Grid Import, Diesel Gen, and Battery SOC %.
   - Click between `P1b_tuned_30`, `P2_det_mpc`, `P3_stoch_mpc`, and `P4_oracle (LB)` to show **zero phantom idling** (`1.65–3.27 h` realistic generator runs).
3. **1:00–1:30 — The v1.1 Scientific Twist (Sections 2–4):**
   - **H2 CONFIRMED:** `P3` crushes `P2` deterministic MPC by **-189.2 BDT** (95% CI `[-230.3, -149.7]`, `0.0080` vs `0.0312 kWh` critical ENS, `23.2` vs `8.2 kWh` battery usage).
   - **H1 HONEST NEGATIVE ON MEAN:** `P3` wins **55.6%** of individual scenarios vs. `P1b_tuned_30` (and **63.0%** vs. `P1c_time_aware`), **but** trails on mean by **+32.7 BDT** (95% CI `[+15.9, +53.3]`) and has `12/135` small critical ENS events (`0.0080 kWh` mean) vs. `2/135` (`0.0006 kWh`) for `P1b` — proving why auditing fuel curves and strong baselines matters!
   - **H3 Misspecification:** `P3_misspec_low` degrades `+30.2 BDT` vs. `P3` (`0` solver failures across all 135 scenarios!).
4. **1:30–2:00 — Sensitivity Flip, Failure Case & Real-World Path (Sections 5–7):**
   - Click the **Sensitivity Tornado**: at `24 kWh` battery, `P3` flips **positive (`+17.0 BDT`)** over `P1b` with `0.0000 kWh` critical ENS; at `6 kWh`, `P3` cuts `P1b`'s critical ENS by **97%** (`0.0980` → `0.0032 kWh`).
   - Show the **Mandatory Failure Case** (`+775.0 BDT` worst outlier where `P3` started the generator 6× vs. 2×) and end with our next step: *"Plug in an anonymized 15-minute meter & outage log from a volunteer Dhaka shop as an out-of-sample validation case."*

---

## 3. Quick Judges' Backup Checklist
1. **Live URLs:** https://gridforge-ashikur3.vercel.app (Vercel) and https://ashikur14r.github.io/GridForge/ (GitHub Pages mirror — public, static, zero cold-start, mobile touch support).
2. **Offline Wi-Fi Backup:** Keep `reports/index.html` open in a local browser tab — 100% self-contained.
3. **Reproducibility Proof:** Show `pytest -v` (`20/20` passing), `.github/workflows/ci.yml`, `LICENSE` (MIT), `docs/PREREGISTRATION.md`, and `reports/experiment_results/run_b160db1a/metadata.json` (`git_commit: "f8ab08d"`, exact SHA-256 config hash).
