#!/usr/bin/env python3
"""
Export the dataset used for TinyLlama benchmark to a single file.
Uses same n_samples=5 and seed as run_real_benchmark.
"""

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from BTP_transfer_mac.config import TASK_TYPES
from BTP_transfer_mac.datasets_loader import get_prompts_for_task
from BTP_transfer_mac.prompt_rewriter import rewrite_prompt

N_SAMPLES = 5  # Same as TinyLlama benchmark


def export_dataset(output_path: str = "tinyllama_benchmark_dataset.csv"):
    rows = []
    for task in TASK_TYPES:
        prompts_gold = get_prompts_for_task(task, N_SAMPLES)
        for i, (raw_prompt, gold) in enumerate(prompts_gold):
            row = {
                "task_type": task,
                "sample_idx": i + 1,
                "raw_prompt": raw_prompt[:2000] if raw_prompt else "",  # truncate long articles
                "gold_answer": str(gold) if gold is not None else "",
            }
            for level in [0, 1, 2, 3]:
                rewritten = rewrite_prompt(raw_prompt, level, task)
                row[f"prompt_level_{level}"] = rewritten[:2000] if rewritten else ""
            rows.append(row)

    # Save CSV
    if rows:
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"Saved {len(rows)} rows to {output_path}")

    # Also save JSON
    json_path = output_path.replace(".csv", ".json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    print(f"Saved JSON to {json_path}")

    return rows


if __name__ == "__main__":
    export_dataset()
