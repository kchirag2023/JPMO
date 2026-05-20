"""
Populate Energy-Quality Lookup Table
Section 6.3: For every (task_type, model, prompt_level), run N=50 inferences
and record (energy, accuracy).

This script:
1. Creates a DEMO lookup table with values from the BTP report & literature
2. Optionally runs real benchmarks (OpenAI API or local models)
"""

import os
import argparse
from pathlib import Path

from BTP_transfer_mac.config import TASK_TYPES, MODELS, PROMPT_LEVELS, N_SAMPLES_PER_CONFIG
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.benchmark_runner import run_benchmark_openai, run_benchmark_local


def create_demo_lookup_table() -> EnergyQualityLookupTable:
    """
    Create pre-populated lookup table from BTP report (Section 6.3) and literature.
    Values based on:
    - Report Table: Factual QA, Code Gen examples
    - MELODI: llama3-8b, llama3-70b energy per token
    - Rubel et al.: prompt engineering reduces energy 20-45%
    """
    lt = EnergyQualityLookupTable("lookup_table.csv")

    # Baseline values from report (J/token) and literature
    # Format: (task, model, level) -> (energy_j_per_token, accuracy_pct)
    DEMO_DATA = [
        # Factual QA (from report)
        ("factual_qa", "llama3_70b", 0, 0.00273, 94),
        ("factual_qa", "llama3_70b", 2, 0.00137, 93),
        ("factual_qa", "llama3_8b", 2, 0.00030, 88),
        ("factual_qa", "llama3_8b", 3, 0.00023, 86),
        # Code Gen (from report)
        ("code_generation", "llama3_70b", 0, 0.00095, 91),
        ("code_generation", "llama3_8b", 3, 0.00019, 81),
        # Extended for all tasks (literature-scaled)
        ("factual_qa", "llama3_8b", 0, 0.00045, 82),
        ("factual_qa", "llama3_8b", 1, 0.00035, 84),
        ("factual_qa", "mistral_7b", 0, 0.00040, 83),
        ("factual_qa", "mistral_7b", 2, 0.00028, 85),
        ("factual_qa", "gpt35_turbo", 0, 0.00080, 90),
        ("factual_qa", "gpt35_turbo", 2, 0.00055, 89),
        ("factual_qa", "gpt4", 0, 0.00350, 96),
        ("factual_qa", "gpt4", 2, 0.00220, 95),
        # Code generation
        ("code_generation", "llama3_8b", 0, 0.00035, 75),
        ("code_generation", "llama3_8b", 1, 0.00028, 77),
        ("code_generation", "llama3_8b", 2, 0.00022, 79),
        ("code_generation", "llama3_70b", 1, 0.00075, 90),
        ("code_generation", "llama3_70b", 2, 0.00060, 89),
        ("code_generation", "llama3_70b", 3, 0.00050, 87),
        ("code_generation", "gpt35_turbo", 0, 0.00070, 88),
        ("code_generation", "gpt4", 0, 0.00320, 92),
        # Summarization
        ("summarization", "llama3_8b", 0, 0.00038, 78),
        ("summarization", "llama3_8b", 2, 0.00025, 80),
        ("summarization", "llama3_8b", 3, 0.00020, 77),
        ("summarization", "llama3_70b", 0, 0.00280, 91),
        ("summarization", "llama3_70b", 2, 0.00190, 90),
        ("summarization", "gpt35_turbo", 0, 0.00075, 87),
        ("summarization", "gpt4", 0, 0.00340, 94),
        # Reasoning
        ("reasoning", "llama3_8b", 0, 0.00042, 72),
        ("reasoning", "llama3_8b", 3, 0.00024, 70),
        ("reasoning", "llama3_70b", 0, 0.00290, 89),
        ("reasoning", "llama3_70b", 2, 0.00180, 88),
        ("reasoning", "gpt4", 0, 0.00360, 93),
        # Classification
        ("classification", "llama3_8b", 0, 0.00030, 85),
        ("classification", "llama3_8b", 3, 0.00018, 83),
        ("classification", "llama3_70b", 0, 0.00250, 92),
        ("classification", "gpt35_turbo", 0, 0.00065, 90),
        # Extraction
        ("extraction", "llama3_8b", 0, 0.00032, 80),
        ("extraction", "llama3_8b", 2, 0.00022, 82),
        ("extraction", "llama3_70b", 0, 0.00260, 90),
        ("extraction", "gpt35_turbo", 0, 0.00068, 88),
        # Creative writing
        ("creative_writing", "llama3_8b", 0, 0.00048, 82),
        ("creative_writing", "llama3_70b", 0, 0.00300, 91),
        ("creative_writing", "gpt4", 0, 0.00380, 95),
    ]

    for task, model, level, energy, acc in DEMO_DATA:
        lt.set(task, model, level, energy, acc, N_SAMPLES_PER_CONFIG)

    lt.save()
    return lt


def run_full_benchmark(
    use_openai: bool = True,
    use_local: bool = False,
    n_samples: int = 5,
    output_path: str = "lookup_table.csv",
):
    """Run benchmarks and populate lookup table."""
    lt = EnergyQualityLookupTable(output_path)

    api_models = ["gpt35_turbo", "gpt4"]
    local_models = ["llama3_8b", "mistral_7b"]

    for task in TASK_TYPES:
        for model in api_models if use_openai else []:
            for level in PROMPT_LEVELS.keys():
                print(f"Benchmarking {task} | {model} | level {level}...")
                try:
                    e, acc = run_benchmark_openai(task, model, level, n_samples)
                    if e > 0:
                        lt.set(task, model, level, e, acc, n_samples)
                except Exception as ex:
                    print(f"  Skip: {ex}")

        for model in local_models if use_local else []:
            for level in [0, 2]:  # Fewer levels for local (slow)
                print(f"Benchmarking {task} | {model} | level {level}...")
                try:
                    e, acc = run_benchmark_local(task, model, level, min(2, n_samples))
                    if e > 0:
                        lt.set(task, model, level, e, acc, n_samples)
                except Exception as ex:
                    print(f"  Skip: {ex}")

    lt.save()
    print(f"Saved to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Populate Energy-Quality Lookup Table")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Create demo lookup table from report values (no API/local runs)",
    )
    parser.add_argument(
        "--benchmark-openai",
        action="store_true",
        help="Run OpenAI API benchmarks (requires OPENAI_API_KEY)",
    )
    parser.add_argument(
        "--benchmark-local",
        action="store_true",
        help="Run local model benchmarks (requires GPU + transformers)",
    )
    parser.add_argument(
        "--n-samples",
        type=int,
        default=5,
        help="Samples per config for benchmark (default: 5)",
    )
    parser.add_argument(
        "--output",
        default="lookup_table.csv",
        help="Output path for lookup table",
    )

    args = parser.parse_args()

    if args.demo or (not args.benchmark_openai and not args.benchmark_local):
        print("Creating demo lookup table from BTP report & literature...")
        lt = create_demo_lookup_table()
        lt.save(args.output)
        print(f"Demo lookup table saved to {args.output}")
        print(f"Entries: {lt.get_dataframe().dropna(subset=['energy_j_per_token']).shape[0]}")
    else:
        run_full_benchmark(
            use_openai=args.benchmark_openai,
            use_local=args.benchmark_local,
            n_samples=args.n_samples,
            output_path=args.output,
        )


if __name__ == "__main__":
    main()
