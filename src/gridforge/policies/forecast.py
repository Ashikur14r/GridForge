"""Shared causal ForecastModel for P2 (deterministic MPC) and P3 (stochastic MPC).

Fairness contract (Handover Note Section 9 & 30 #6):
  - P2 and P3 receive the EXACT same `ForecastModel` and current observation at step `t`.
  - They differ ONLY in how they use it: P2 uses the single point forecast, while
    P3 samples an ensemble of plausible future trajectories from the same model.
  - Neither P2 nor P3 ever sees future realized demand or grid availability.
  - Supports misspecification testing (Section 30 #5) by allowing P3 to plan with
    a different Markov parameter set than the true scenario generator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ForecastModel:
    """Causal diurnal load + 2-state Markov grid-availability forecast model."""

    diurnal_total_kw: np.ndarray  # shape (24,)
    diurnal_crit_kw: np.ndarray  # shape (24,)
    markov_params: dict[int, dict[str, float]]  # regime -> {p_fail, p_persist}
    load_ar1_phi: float = 0.65
    load_noise_std: float = 0.08
    peak_load_cap_kw: float = 6.0

    @classmethod
    def from_configs(
        cls,
        base_cfg: dict[str, Any],
        stress_cfg: dict[str, Any],
        mapping_level: str = "medium",
    ) -> ForecastModel:
        """Construct the causal forecast model from site demand assumptions and Markov mapping."""
        site = base_cfg["site_demand"]
        op_start = int(site["operating_start_hour"]["value"])
        op_end = int(site["operating_end_hour"]["value"])
        avg_load = float(site["average_active_load_kw"]["value"])
        peak_load = float(site["peak_load_kw"]["value"])
        crit_nom = float(site["critical_load_kw"]["value"])

        diurnal_total = np.empty(24, dtype=np.float64)
        diurnal_crit = np.empty(24, dtype=np.float64)
        for h in range(24):
            if op_start <= h < op_end:
                if 13 <= h <= 16 or 18 <= h <= 20:
                    mult = 1.35
                elif h in (op_start, op_end - 1):
                    mult = 0.75
                else:
                    mult = 0.95
                diurnal_total[h] = avg_load * mult
                diurnal_crit[h] = crit_nom
            else:
                diurnal_total[h] = 0.55
                diurnal_crit[h] = 0.35

        raw_map = stress_cfg["scenario_generation"]["outage_markov_mappings"]["value"][
            mapping_level
        ]
        markov = {
            int(k): {"p_fail": float(v["p_fail"]), "p_persist": float(v["p_persist"])}
            for k, v in raw_map.items()
        }

        return cls(
            diurnal_total_kw=diurnal_total,
            diurnal_crit_kw=diurnal_crit,
            markov_params=markov,
            peak_load_cap_kw=peak_load,
        )

    def point_forecast(
        self,
        current_hour_of_day: int,
        current_crit_kw: float,
        current_nc_kw: float,
        current_grid_up: bool,
        current_stress_regime: int,
        horizon: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return single point forecast `(crit_kw, nc_kw, grid_up)` of length `horizon`.

        Index 0 is ALWAYS the exact observed current step. Indices 1..H-1 are causal forecasts.
        """
        crit = np.empty(horizon, dtype=np.float64)
        nc = np.empty(horizon, dtype=np.float64)
        grid = np.empty(horizon, dtype=bool)

        crit[0] = current_crit_kw
        nc[0] = current_nc_kw
        grid[0] = current_grid_up

        if horizon <= 1:
            return crit, nc, grid

        # Current relative load deviation for AR(1) decay
        cur_tot = current_crit_kw + current_nc_kw
        base_cur = max(0.20, float(self.diurnal_total_kw[current_hour_of_day % 24]))
        rel_dev = float(np.clip(cur_tot / base_cur - 1.0, -0.25, 0.35))

        mp = self.markov_params.get(int(current_stress_regime), self.markov_params[1])
        p_fail = float(mp["p_fail"])
        p_persist = float(mp["p_persist"])
        p_up = 1.0 if current_grid_up else 0.0

        for k in range(1, horizon):
            hod = (current_hour_of_day + k) % 24
            rel_dev *= self.load_ar1_phi
            tot_k = float(
                np.clip(
                    self.diurnal_total_kw[hod] * (1.0 + rel_dev), 0.20, self.peak_load_cap_kw * 1.25
                )
            )
            crit_k = float(np.clip(self.diurnal_crit_kw[hod], 0.10, tot_k))
            crit[k] = crit_k
            nc[k] = max(0.0, tot_k - crit_k)

            # Exact 2-state Markov propagation of P(grid_up at t+k)
            p_up = p_up * (1.0 - p_fail) + (1.0 - p_up) * (1.0 - p_persist)
            grid[k] = bool(p_up >= 0.5)

        return crit, nc, grid

    def sample_scenarios(
        self,
        current_hour_of_day: int,
        current_crit_kw: float,
        current_nc_kw: float,
        current_grid_up: bool,
        current_stress_regime: int,
        horizon: int,
        n_scenarios: int,
        rng: np.random.Generator,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Sample `n_scenarios` causal future trajectories `(crit, nc, grid)` of shape `(S, H)`.

        Index 0 in every scenario equals the exact observed current step.
        """
        crit = np.empty((n_scenarios, horizon), dtype=np.float64)
        nc = np.empty((n_scenarios, horizon), dtype=np.float64)
        grid = np.empty((n_scenarios, horizon), dtype=bool)

        crit[:, 0] = current_crit_kw
        nc[:, 0] = current_nc_kw
        grid[:, 0] = current_grid_up

        if horizon <= 1:
            return crit, nc, grid

        cur_tot = current_crit_kw + current_nc_kw
        base_cur = max(0.20, float(self.diurnal_total_kw[current_hour_of_day % 24]))
        init_dev = float(np.clip(cur_tot / base_cur - 1.0, -0.25, 0.35))

        mp = self.markov_params.get(int(current_stress_regime), self.markov_params[1])
        p_fail = float(mp["p_fail"])
        p_persist = float(mp["p_persist"])

        for s in range(n_scenarios):
            dev = init_dev
            is_up = bool(current_grid_up)
            for k in range(1, horizon):
                hod = (current_hour_of_day + k) % 24
                dev = self.load_ar1_phi * dev + float(rng.normal(0.0, self.load_noise_std))
                dev_clipped = float(np.clip(dev, -0.25, 0.35))
                tot_k = float(
                    np.clip(
                        self.diurnal_total_kw[hod] * (1.0 + dev_clipped),
                        0.20,
                        self.peak_load_cap_kw * 1.25,
                    )
                )
                crit_k = float(
                    np.clip(self.diurnal_crit_kw[hod] * float(rng.normal(1.0, 0.04)), 0.10, tot_k)
                )
                crit[s, k] = crit_k
                nc[s, k] = max(0.0, tot_k - crit_k)

                u = float(rng.random())
                if is_up:
                    if u < p_fail:
                        is_up = False
                else:
                    if u >= p_persist:
                        is_up = True
                grid[s, k] = is_up

        return crit, nc, grid
