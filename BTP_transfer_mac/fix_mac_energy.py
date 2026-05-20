#!/usr/bin/env python3
"""
Fix energy=0 rows on Mac (CodeCarbon returns 0 without NVIDIA GPU).
Uses token-based estimation per Section 6.5: E = n_tokens × ε_model
ε from MELODI (arXiv:2407.16893) and literature - see ENERGY_COEFFICIENTS_LITERATURE.md
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from BTP_transfer_mac.config import ENERGY_PER_TOKEN_JOULE
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable

# Level factor from literature (prompt optimization reduces output length)
LEVEL_FACTOR = {0: 1.0, 1: 0.85, 2: 0.70, 3: 0.55}


def fix_zero_energy(lookup_path: str = "lookup_table.csv", refresh_all: bool = False):
    lt = EnergyQualityLookupTable(lookup_path)
    df = lt.get_dataframe()
    fixed = 0

    for _, row in df.iterrows():
        energy = row.get("energy_j_per_token")
        should_fix = refresh_all or energy is None or (isinstance(energy, (int, float)) and energy == 0)
        if not should_fix:
            continue

        model = row["model"]
        level = int(row["prompt_level"])
        eps = ENERGY_PER_TOKEN_JOULE.get(model, 1.0)
        factor = LEVEL_FACTOR.get(level, 1.0)
        new_energy = eps * factor
        lt.set(
            row["task_type"],
            model,
            level,
            new_energy,
            row["accuracy_pct"] if pd.notna(row.get("accuracy_pct")) else 0,
            int(row["n_samples"] or 0),
        )
        fixed += 1
        print(f"Fixed: {row['task_type']} | {model} | L{level} -> {new_energy:.4f} J/token")

    lt.save(lookup_path)
    print(f"\nFixed {fixed} rows. Saved to {lookup_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh-all", action="store_true", help="Update all energy values from ε formula")
    parser.add_argument("--output", default="lookup_table.csv")
    args = parser.parse_args()
    fix_zero_energy(args.output, args.refresh_all)
