"""
Energy-Quality Pareto Selector (Section 6.4)
Selects lowest-energy (model, prompt_level) that meets accuracy threshold.
"""

from typing import Optional, Tuple
import pandas as pd

from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable


def select_pareto_optimal(
    lookup_table: EnergyQualityLookupTable,
    task_type: str,
    alpha: float,
) -> Optional[Tuple[str, int, float, float]]:
    """
    Pareto-optimal selection:
    1. Filter: accuracy >= alpha
    2. Select: minimum energy among survivors

    Returns (model, prompt_level, energy_j_per_token, accuracy_pct) or None.
    """
    df = lookup_table.get_configs_for_task(task_type)
    df = df.dropna(subset=["energy_j_per_token", "accuracy_pct"])
    df = df[df["accuracy_pct"] >= alpha * 100]  # alpha in [0,1], accuracy in %

    if df.empty:
        return None

    best = df.loc[df["energy_j_per_token"].idxmin()]
    return (
        str(best["model"]),
        int(best["prompt_level"]),
        float(best["energy_j_per_token"]),
        float(best["accuracy_pct"]),
    )


def get_energy_reduction_vs_baseline(
    lookup_table: EnergyQualityLookupTable,
    task_type: str,
    baseline_model: str = "llama3_70b",
    baseline_level: int = 0,
) -> dict:
    """Compute energy reduction % for each config vs baseline."""
    df = lookup_table.get_configs_for_task(task_type).dropna(
        subset=["energy_j_per_token", "accuracy_pct"]
    )
    baseline = df[
        (df["model"] == baseline_model) & (df["prompt_level"] == baseline_level)
    ]
    if baseline.empty:
        return {}

    base_energy = float(baseline["energy_j_per_token"].iloc[0])
    result = {}
    for _, row in df.iterrows():
        key = (row["model"], row["prompt_level"])
        red = (1 - row["energy_j_per_token"] / base_energy) * 100
        result[key] = round(red, 1)
    return result


if __name__ == "__main__":
    from BTP_transfer_mac.populate_lookup_table import create_demo_lookup_table

    lt = create_demo_lookup_table()
    for alpha in [0.95, 0.85, 0.75]:
        sel = select_pareto_optimal(lt, "factual_qa", alpha)
        print(f"alpha={alpha}: {sel}")
