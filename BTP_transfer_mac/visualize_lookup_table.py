"""
Visualize Energy-Quality Lookup Table
Generates plots for the BTP report.
"""

import os
from pathlib import Path

import pandas as pd
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    HAS_VIZ = True
except ImportError:
    HAS_VIZ = False

from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.populate_lookup_table import create_demo_lookup_table


def ensure_table() -> pd.DataFrame:
    if not Path("lookup_table.csv").exists():
        create_demo_lookup_table()
    lt = EnergyQualityLookupTable("lookup_table.csv")
    return lt.get_dataframe().dropna(subset=["energy_j_per_token", "accuracy_pct"])


def plot_energy_vs_accuracy(df: pd.DataFrame, task: str = "factual_qa"):
    """Scatter: energy vs accuracy for a task."""
    d = df[df["task_type"] == task]
    if d.empty:
        return

    fig, ax = plt.subplots(figsize=(10, 6))
    for model in d["model"].unique():
        m = d[d["model"] == model]
        ax.scatter(
            m["accuracy_pct"],
            m["energy_j_per_token"],
            label=model,
            s=80,
            alpha=0.8,
        )
    ax.set_xlabel("Accuracy (%)")
    ax.set_ylabel("Energy (J/token)")
    ax.set_title(f"Energy vs Accuracy - {task.replace('_', ' ').title()}")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(f"plot_energy_vs_accuracy_{task}.png", dpi=150)
    plt.close()
    print(f"Saved plot_energy_vs_accuracy_{task}.png")


def plot_heatmap(df: pd.DataFrame, task: str = "factual_qa"):
    """Heatmap: model x prompt_level -> energy."""
    d = df[df["task_type"] == task].copy()
    if d.empty:
        return

    pivot = d.pivot_table(
        index="model",
        columns="prompt_level",
        values="energy_j_per_token",
        aggfunc="mean",
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.heatmap(pivot, annot=True, fmt=".4f", cmap="YlOrRd", ax=ax)
    ax.set_title(f"Energy (J/token) by Model and Prompt Level - {task.replace('_', ' ').title()}")
    plt.tight_layout()
    plt.savefig(f"plot_heatmap_{task}.png", dpi=150)
    plt.close()
    print(f"Saved plot_heatmap_{task}.png")


def plot_pareto_frontier(df: pd.DataFrame, task: str = "factual_qa"):
    """Pareto frontier: accuracy vs energy."""
    d = df[df["task_type"] == task].copy()
    if d.empty:
        return

    d = d.sort_values("accuracy_pct", ascending=False)
    # Simple Pareto: for each accuracy level, min energy
    pareto = []
    min_e = float("inf")
    for _, row in d.iterrows():
        if row["energy_j_per_token"] < min_e:
            min_e = row["energy_j_per_token"]
            pareto.append(row)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(df["accuracy_pct"], df["energy_j_per_token"], alpha=0.5, label="All configs")
    if pareto:
        p = pd.DataFrame(pareto)
        ax.plot(p["accuracy_pct"], p["energy_j_per_token"], "r-o", label="Pareto frontier")
    ax.set_xlabel("Accuracy (%)")
    ax.set_ylabel("Energy (J/token)")
    ax.set_title(f"Pareto Frontier - {task.replace('_', ' ').title()}")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(f"plot_pareto_{task}.png", dpi=150)
    plt.close()
    print(f"Saved plot_pareto_{task}.png")


def main():
    if not HAS_VIZ:
        print("matplotlib/seaborn not installed. Run: pip install matplotlib seaborn")
        return
    df = ensure_table()
    tasks = df["task_type"].unique()
    for t in tasks[:3]:  # First 3 tasks
        plot_energy_vs_accuracy(df, t)
        plot_heatmap(df, t)
        plot_pareto_frontier(df, t)
    print("Visualization complete.")


if __name__ == "__main__":
    main()
