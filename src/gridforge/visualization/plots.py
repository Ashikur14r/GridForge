"""Publication-grade plots (Plots 5-10 from Appendix H) with mandatory evidence labels."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_dispatch_timeline(
    timeline_data: dict[str, Any],
    out_path: Path,
    title: str,
) -> None:
    """Plot 5 / Plot 10: Hourly dispatch timeline comparing policies on the exact same scenario."""
    policies = list(timeline_data["policies"].keys())
    hours = len(timeline_data["grid_available"])
    t = np.arange(hours)
    grid_up = np.array(timeline_data["grid_available"], dtype=bool)

    fig, axes = plt.subplots(len(policies), 1, figsize=(13, 3.2 * len(policies)), sharex=True)
    if len(policies) == 1:
        axes = [axes]

    for ax, pname in zip(axes, policies, strict=True):
        pdata = timeline_data["policies"][pname]
        soc_pct = np.array(pdata["soc_end_pct"])
        gen_kw = np.array(pdata["gen_power_kw"])
        grid_kw = np.array(pdata["grid_import_kw"])
        unserved = np.array(pdata["unserved_crit_kwh"]) + np.array(pdata["unserved_nc_kwh"])

        # Shade synthetic grid outages
        ax.fill_between(
            t,
            0,
            10,
            where=~grid_up,
            step="post",
            color="crimson",
            alpha=0.14,
            label="Synthetic outage",
        )
        ax.step(t, grid_kw, where="post", color="steelblue", lw=1.2, label="Grid import (kW)")
        ax.step(t, gen_kw, where="post", color="darkorange", lw=1.4, label="Diesel gen (kW)")
        if np.any(unserved > 1e-6):
            ax.bar(t + 0.5, unserved, width=0.8, color="red", alpha=0.6, label="Unmet load (kWh)")
        ax.set_ylabel("Power (kW)")
        ax.set_ylim(0, max(7.0, float(np.max(grid_kw)) * 1.15))
        ax.grid(True, alpha=0.25)

        ax2 = ax.twinx()
        ax2.plot(t, soc_pct, color="forestgreen", lw=1.6, ls="--", label="Battery SOC (%)")
        ax2.set_ylabel("SOC (%)", color="forestgreen")
        ax2.set_ylim(0, 105)

        ax.set_title(
            f"{pname} | Obj={pdata['total_objective_bdt']:.1f} BDT | "
            f"AdjOp={pdata['adjusted_operating_cost_bdt']:.1f} BDT | "
            f"CritENS={pdata['critical_ens_kwh']:.3f} kWh | GenStarts={pdata['gen_starts']}"
        )
        if ax is axes[0]:
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8, ncol=3)

    axes[-1].set_xlabel("Episode Hour (t)")
    fig.suptitle(
        f"{title}\n[Evidence: Simulation Result on Synthetic Outages]",
        fontsize=10.5,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_cost_vs_ens_pareto(summary_df: pd.DataFrame, out_path: Path) -> None:
    """Plot 6: Adjusted Operating Cost vs Critical Energy Not Served (Pareto view)."""
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    colors = plt.cm.tab10(np.linspace(0, 1, len(summary_df)))

    for (_, row), color in zip(summary_df.iterrows(), colors, strict=True):
        is_oracle = row["policy_name"] == "P4_oracle"
        marker = "*" if is_oracle else "o"
        size = 240 if is_oracle else 110
        label = f"{row['policy_name']} (lower bound)" if is_oracle else row["policy_name"]
        ax.scatter(
            row["mean_crit_ens_kwh"],
            row["mean_adj_op_cost_bdt"],
            s=size,
            marker=marker,
            color=color,
            edgecolors="black",
            linewidths=0.8,
            label=label,
            zorder=4,
        )
        ax.annotate(
            row["policy_name"],
            (row["mean_crit_ens_kwh"], row["mean_adj_op_cost_bdt"]),
            textcoords="offset points",
            xytext=(7, 4),
            fontsize=8.5,
        )

    ax.set_xlabel("Mean Critical Energy Not Served (kWh / 72h episode) — Lower is Better")
    ax.set_ylabel("Mean Adjusted Operating Cost (BDT / 72h episode) — Lower is Better")
    ax.set_title(
        "Cost vs. Critical Reliability Trade-off (Held-Out Test Set) [Evidence: Simulation Result]"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=8.5)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_metric_distributions(df: pd.DataFrame, out_path: Path) -> None:
    """Plot 7: Policy Total Objective & Adjusted Operating Cost distributions across test scenarios."""
    order = list(dict.fromkeys(df["policy_name"].tolist()))
    n_sc = int(df["scenario_id"].nunique())
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))

    data_obj = [df[df["policy_name"] == p]["total_objective_bdt"].to_numpy() for p in order]
    data_op = [df[df["policy_name"] == p]["adjusted_operating_cost_bdt"].to_numpy() for p in order]

    axes[0].boxplot(data_obj, tick_labels=order, showmeans=True)
    axes[0].set_ylabel("Total Objective (BDT / 72h)")
    axes[0].set_title("Total Objective (OpCost + Penalty) [Simulation Result]")
    axes[0].tick_params(axis="x", rotation=25)
    axes[0].grid(True, axis="y", alpha=0.3)

    axes[1].boxplot(data_op, tick_labels=order, showmeans=True)
    axes[1].set_ylabel("Adjusted Operating Cost (BDT / 72h)")
    axes[1].set_title("Adjusted Operating Cost Only [Simulation Result]")
    axes[1].tick_params(axis="x", rotation=25)
    axes[1].grid(True, axis="y", alpha=0.3)

    fig.suptitle(
        f"Held-Out Test Metric Distributions Across {n_sc} Synthetic Scenarios [Evidence: Simulation Result]",
        fontsize=11,
    )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_regret_distributions(df: pd.DataFrame, out_path: Path) -> None:
    """Plot 8: Regret (C_policy - C_oracle) distributions across held-out test scenarios."""
    oracle = df[df["policy_name"] == "P4_oracle"][["scenario_id", "total_objective_bdt"]].rename(
        columns={"total_objective_bdt": "oracle_obj"}
    )
    joined = df[df["policy_name"] != "P4_oracle"].merge(oracle, on="scenario_id", how="inner")
    joined["regret_bdt"] = joined["total_objective_bdt"] - joined["oracle_obj"]

    order = list(dict.fromkeys(joined["policy_name"].tolist()))
    data_reg = [joined[joined["policy_name"] == p]["regret_bdt"].to_numpy() for p in order]

    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    ax.boxplot(data_reg, tick_labels=order, showmeans=True)
    ax.axhline(0.0, color="black", ls="--", lw=1.0, label="Oracle lower bound (0 regret)")
    ax.set_ylabel("Total Objective Regret vs. P4 Oracle (BDT / 72h)")
    ax.set_title("Policy Regret Distributions on Held-Out Test Set [Evidence: Simulation Result]")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(loc="upper right", fontsize=9)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_sensitivity_tornado(
    sens_df: pd.DataFrame,
    out_path: Path,
    baseline_name: str = "P1b (Validation-Tuned)",
) -> None:
    """Plot 9: Sensitivity comparison of P3_stoch_mpc savings vs P1b across sweeps."""
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    labels = sens_df["case_label"].tolist()
    savings = sens_df["p1b_minus_p3_obj_bdt"].to_numpy()
    colors = ["seagreen" if v > 0 else "crimson" for v in savings]

    y = np.arange(len(labels))
    ax.barh(y, savings, color=colors, alpha=0.85, edgecolor="black", linewidth=0.6)
    ax.axvline(0.0, color="black", lw=1.0)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel(
        f"Mean Objective Advantage of P3 over {baseline_name} (BDT / 72h; positive = P3 better)"
    )
    ax.set_title(
        f"Sensitivity Sweep: P3_stoch_mpc Advantage vs. {baseline_name} [Evidence: Simulation Result]"
    )
    ax.grid(True, axis="x", alpha=0.3)
    min_val = float(np.min(savings))
    max_val = float(np.max(savings))
    ax.set_xlim(min(-42.0, min_val - 24.0), max(30.0, max_val + 26.0))
    for idx, val in enumerate(savings):
        ax.text(
            val + (2.0 if val >= 0 else -2.0),
            idx,
            f"{val:+.1f} BDT",
            va="center",
            ha="left" if val >= 0 else "right",
            fontsize=8.5,
        )
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
