"""
Energy-Quality Lookup Table for JPMO
Section 6.3 of BTP Report: Energy Aware Prompt Engineering

Structure: (task_type, model, prompt_level) -> (energy_j_per_token, accuracy_pct)
"""

import json
import os
from pathlib import Path
from typing import Optional, Tuple
import pandas as pd

from BTP_transfer_mac.config import TASK_TYPES, MODELS, PROMPT_LEVELS


class EnergyQualityLookupTable:
    """
    Lookup table mapping (task_type, model, prompt_level) to (energy, accuracy).
    """

    def __init__(self, path: Optional[str] = None):
        self.path = path or "lookup_table.csv"
        p = self.path
        self.path_json = p.replace(".csv", ".json") if p.endswith(".csv") else p + ".json"
        self._df: Optional[pd.DataFrame] = None
        self._load_or_create()

    def _load_or_create(self):
        """Load existing table or create empty structure."""
        if os.path.exists(self.path):
            self._df = pd.read_csv(self.path)
        else:
            self._df = self._create_empty_table()

    def _create_empty_table(self) -> pd.DataFrame:
        """Create empty lookup table with all combinations."""
        rows = []
        for task in TASK_TYPES:
            for model in MODELS.keys():
                for level, level_name in PROMPT_LEVELS.items():
                    rows.append({
                        "task_type": task,
                        "model": model,
                        "prompt_level": level,
                        "prompt_level_name": level_name,
                        "energy_j_per_token": None,
                        "accuracy_pct": None,
                        "n_samples": 0,
                    })
        return pd.DataFrame(rows)

    def get(self, task_type: str, model: str, prompt_level: int) -> Optional[Tuple[float, float]]:
        """Get (energy_j_per_token, accuracy_pct) for a configuration."""
        mask = (
            (self._df["task_type"] == task_type)
            & (self._df["model"] == model)
            & (self._df["prompt_level"] == prompt_level)
        )
        row = self._df.loc[mask]
        if row.empty or pd.isna(row["energy_j_per_token"].iloc[0]):
            return None
        return (
            float(row["energy_j_per_token"].iloc[0]),
            float(row["accuracy_pct"].iloc[0]),
        )

    def set(self, task_type: str, model: str, prompt_level: int, 
            energy_j_per_token: float, accuracy_pct: float, n_samples: int = 1):
        """Set or update a configuration's energy and accuracy."""
        mask = (
            (self._df["task_type"] == task_type)
            & (self._df["model"] == model)
            & (self._df["prompt_level"] == prompt_level)
        )
        if mask.any():
            self._df.loc[mask, "energy_j_per_token"] = energy_j_per_token
            self._df.loc[mask, "accuracy_pct"] = accuracy_pct
            self._df.loc[mask, "n_samples"] = n_samples
        else:
            level_name = PROMPT_LEVELS.get(prompt_level, "unknown")
            self._df = pd.concat([
                self._df,
                pd.DataFrame([{
                    "task_type": task_type,
                    "model": model,
                    "prompt_level": prompt_level,
                    "prompt_level_name": level_name,
                    "energy_j_per_token": energy_j_per_token,
                    "accuracy_pct": accuracy_pct,
                    "n_samples": n_samples,
                }]),
            ], ignore_index=True)

    def update(self, task_type: str, model: str, prompt_level: int,
               energy_j: float, accuracy_pct: float, n_samples: int):
        """Update with new measurement (can extend for running averages)."""
        self.set(task_type, model, prompt_level, energy_j, accuracy_pct, n_samples)

    def save(self, path: Optional[str] = None):
        """Save lookup table to CSV and JSON."""
        p = path or self.path
        self._df.to_csv(p, index=False, float_format="%.6f")
        p_json = p.replace(".csv", ".json") if p.endswith(".csv") else p + ".json"
        self._df.to_json(p_json, orient="records", indent=2)

    def get_dataframe(self) -> pd.DataFrame:
        """Return the underlying DataFrame."""
        return self._df.copy()

    def get_configs_for_task(self, task_type: str) -> pd.DataFrame:
        """Get all configurations for a task type."""
        return self._df[self._df["task_type"] == task_type].copy()

    def is_populated(self) -> bool:
        """Check if table has any valid entries."""
        return self._df["energy_j_per_token"].notna().any()


if __name__ == "__main__":
    lt = EnergyQualityLookupTable()
    print(lt.get_dataframe().head(20))
    lt.save()
