#!/usr/bin/env python3
"""
JPMO Demo: End-to-end pipeline
1. Classify task
2. Rewrite prompt at selected level
3. Query lookup table for Pareto-optimal (model, prompt_level)
4. Optionally run inference and show LLM output

Usage:
  python run_jpmo_demo.py "What is the boiling point of water?"
  python run_jpmo_demo.py --alpha 0.75 "What is the capital of France?" --model tinyllama
"""

import argparse
import os
import sys
from pathlib import Path

from BTP_transfer_mac.task_classifier import classify_task
from BTP_transfer_mac.prompt_rewriter import rewrite_prompt, get_level_name
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.pareto_selector import select_pareto_optimal, get_energy_reduction_vs_baseline
from BTP_transfer_mac.energy_estimator import joules_to_co2_grams
from BTP_transfer_mac.populate_lookup_table import create_demo_lookup_table


def ensure_lookup_table() -> EnergyQualityLookupTable:
    """Ensure lookup table exists; create demo if not."""
    if not Path("lookup_table.csv").exists():
        return create_demo_lookup_table()
    return EnergyQualityLookupTable("lookup_table.csv")


def run_demo(prompt: str, alpha: float = 0.85, run_inference: bool = False, force_model: str = None):
    lt = ensure_lookup_table()
    task = classify_task(prompt)
    sel = select_pareto_optimal(lt, task, alpha)

    # If force_model specified, override selection (use that model's best config for task)
    if force_model:
        df = lt.get_configs_for_task(task).dropna(subset=["energy_j_per_token", "accuracy_pct"])
        df = df[df["model"] == force_model]
        if df.empty:
            print(f"No {force_model} config for task {task}")
            return
        best = df.loc[df["energy_j_per_token"].idxmin()]
        sel = (force_model, int(best["prompt_level"]), float(best["energy_j_per_token"]), float(best["accuracy_pct"]))

    print("=" * 60)
    print("JPMO - Joint Prompt-Model Optimizer Demo")
    print("=" * 60)
    print(f"Input prompt: {prompt[:80]}{'...' if len(prompt) > 80 else ''}")
    print(f"Classified task: {task}")
    print(f"Accuracy threshold (alpha): {alpha}")
    print()

    if sel is None:
        print("No configuration meets the accuracy threshold.")
        return

    model, level, energy, acc = sel
    rewritten = rewrite_prompt(prompt, level, task)

    print("Pareto-optimal selection:")
    print(f"  Model: {model}")
    print(f"  Prompt level: {get_level_name(level)} (Level {level})")
    print(f"  Energy: {energy:.6f} J/token")
    print(f"  Accuracy: {acc:.1f}%")
    print()
    print("Rewritten prompt:")
    print(f"  {rewritten}")
    print()

    # Energy reduction vs baseline (Llama-3 70B, raw)
    reductions = get_energy_reduction_vs_baseline(lt, task)
    key = (model, level)
    if key in reductions:
        print(f"Energy reduction vs baseline (Llama-3 70B raw): {reductions[key]}%")
    print()

    # CO2 for 1000 queries (assuming ~100 output tokens/query)
    tokens_per_query = 100
    joules_per_1k = energy * tokens_per_query * 1000
    co2_g = joules_to_co2_grams(joules_per_1k)
    if co2_g >= 1:
        print(f"Estimated CO2 for 1,000 queries (~100 tokens each): {co2_g:.1f} g CO2eq")
    else:
        print(f"Estimated CO2 for 1,000 queries (~100 tokens each): {co2_g:.4f} g CO2eq")

    # Run actual inference if requested and model is local (tinyllama)
    if run_inference and model == "tinyllama":
        print()
        print("Running TinyLlama inference...")
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            from BTP_transfer_mac.run_real_benchmark import load_local_model, run_local_inference
            tokenizer, model_obj = load_local_model("tinyllama")
            if tokenizer is not None:
                resp, n_tok = run_local_inference(rewritten, "tinyllama", tokenizer, model_obj)
                print("TinyLlama output:")
                print(f"  {resp.strip()[:500]}{'...' if len(resp) > 500 else ''}")
                print(f"  ({n_tok} output tokens)")
            else:
                print("  Could not load TinyLlama")
        except Exception as e:
            print(f"  Inference error: {e}")

    print("=" * 60)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt", nargs="?", default="What is the capital of France?")
    parser.add_argument("--alpha", type=float, default=0.75, help="Accuracy threshold (0-1)")
    parser.add_argument("--run-inference", action="store_true", help="Run actual LLM inference (TinyLlama)")
    parser.add_argument("--model", default=None, help="Force model (e.g. tinyllama) and run inference")
    args = parser.parse_args()
    run_inference = args.run_inference or (args.model == "tinyllama")
    run_demo(args.prompt, args.alpha, run_inference=run_inference, force_model=args.model)


if __name__ == "__main__":
    main()
