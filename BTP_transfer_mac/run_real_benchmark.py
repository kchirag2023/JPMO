#!/usr/bin/env python3
"""
Run REAL benchmark to populate Energy-Quality Lookup Table.
Follows Section 6.3 and Section 7 of BTP report exactly.

Usage:
  # API models (OpenAI) - no GPU needed
  export OPENAI_API_KEY=sk-...
  python run_real_benchmark.py --mode api --n-samples 10

  # Local models (requires GPU)
  python run_real_benchmark.py --mode local --models llama3_8b mistral_7b --n-samples 10

  # Full run (all models, 50 samples - takes hours/days)
  python run_real_benchmark.py --mode all --n-samples 50
"""

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Optional, List, Tuple

# Add project root
sys.path.insert(0, str(Path(__file__).parent))

from BTP_transfer_mac.config import TASK_TYPES, PROMPT_LEVELS, N_SAMPLES_PER_CONFIG
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.prompt_rewriter import rewrite_prompt
from BTP_transfer_mac.datasets_loader import get_prompts_for_task
from BTP_transfer_mac.accuracy_metrics import compute_accuracy
from BTP_transfer_mac.energy_estimator import estimate_energy_from_tokens, get_energy_with_codecarbon


# Model configs
API_MODELS = {"gpt35_turbo": "gpt-3.5-turbo", "gpt4": "gpt-4"}
LOCAL_MODELS = {
    "tinyllama": "TinyLlama/TinyLlama-1.1B-Chat-v1.0",  # Smallest: 1.1B, ~2GB VRAM, no login
    "mistral_7b": "mistralai/Mistral-7B-v0.1",          # 7B, ~14GB VRAM
    "llama3_8b": "meta-llama/Meta-Llama-3-8B-Instruct",
    "llama3_70b": "meta-llama/Llama-3-70B",      # Needs 4-bit, 24GB+ GPU
}


def run_api_inference(prompt: str, model_key: str) -> Tuple[str, int]:
    """Run OpenAI API inference. Returns (response, n_output_tokens)."""
    from openai import OpenAI
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    model = API_MODELS[model_key]
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=256,
    )
    content = resp.choices[0].message.content or ""
    n_tok = resp.usage.completion_tokens if resp.usage else len(content.split()) * 2
    return content, n_tok


def run_local_inference(prompt: str, model_key: str, tokenizer, model) -> Tuple[str, int]:
    """Run local model inference. Returns (response, n_output_tokens)."""
    import torch
    # Use chat template for instruction-tuned models so they answer correctly
    if model_key in ("tinyllama", "llama3_8b") and hasattr(tokenizer, "apply_chat_template"):
        messages = [{"role": "user", "content": prompt}]
        try:
            prompt = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        except Exception:
            pass  # fallback to raw prompt
    inp = tokenizer(prompt, return_tensors="pt").to(model.device)
    out = model.generate(**inp, max_new_tokens=128, do_sample=False)
    n_tok = out.shape[1] - inp.input_ids.shape[1]
    resp = tokenizer.decode(out[0][inp.input_ids.shape[1]:], skip_special_tokens=True)
    return resp, n_tok


def load_local_model(model_key: str):
    """Load tokenizer and model for local inference."""
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import torch
    hf_id = LOCAL_MODELS.get(model_key)
    if not hf_id:
        return None, None
    tokenizer = AutoTokenizer.from_pretrained(hf_id, trust_remote_code=True)
    kwargs = {"torch_dtype": torch.float16, "device_map": "auto", "trust_remote_code": True}
    if "70b" in model_key.lower():
        try:
            from transformers import BitsAndBytesConfig
            kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True)
        except Exception:
            pass
    model = AutoModelForCausalLM.from_pretrained(hf_id, **kwargs)
    return tokenizer, model


def benchmark_api(
    task_type: str,
    model_key: str,
    prompt_level: int,
    n_samples: int,
    lt: EnergyQualityLookupTable,
) -> bool:
    """Run API benchmark for one (task, model, level)."""
    prompts_gold = get_prompts_for_task(task_type, n_samples)
    energies = []
    accs = []

    for i, (raw_prompt, gold) in enumerate(prompts_gold):
        prompt = rewrite_prompt(raw_prompt, prompt_level, task_type)
        try:
            resp, n_tok = run_api_inference(prompt, model_key)
            e_total = estimate_energy_from_tokens(model_key, n_tok, prompt_level)
            e_per_tok = e_total / max(1, n_tok)
            energies.append(e_per_tok)
            acc = compute_accuracy(task_type, resp, gold)
            accs.append(acc)
        except Exception as ex:
            print(f"    Sample {i} error: {ex}")
            continue

    if not energies:
        return False
    avg_energy = sum(energies) / len(energies)
    avg_acc = sum(accs) / len(accs) * 100
    lt.set(task_type, model_key, prompt_level, avg_energy, avg_acc, len(energies))
    return True


def benchmark_local(
    task_type: str,
    model_key: str,
    prompt_level: int,
    n_samples: int,
    lt: EnergyQualityLookupTable,
    tokenizer,
    model,
) -> bool:
    """Run local benchmark with CodeCarbon for energy."""
    prompts_gold = get_prompts_for_task(task_type, n_samples)
    energies = []
    accs = []

    for i, (raw_prompt, gold) in enumerate(prompts_gold):
        prompt = rewrite_prompt(raw_prompt, prompt_level, task_type)

        def _infer():
            return run_local_inference(prompt, model_key, tokenizer, model)

        try:
            joules, (resp, n_tok) = get_energy_with_codecarbon(_infer)
            n_tok = max(1, n_tok)
            if joules and joules > 0:
                e_per_tok = joules / n_tok
            else:
                # Mac/CPU: CodeCarbon returns 0. Fall back to token-based estimate (Section 6.5).
                e_total = estimate_energy_from_tokens(model_key, n_tok, prompt_level)
                e_per_tok = e_total / n_tok
            energies.append(e_per_tok)
            acc = compute_accuracy(task_type, resp, gold)
            accs.append(acc)
        except Exception as ex:
            print(f"    Sample {i} error: {ex}")
            continue

    if not energies:
        return False
    avg_energy = sum(energies) / len(energies)
    avg_acc = sum(accs) / len(accs) * 100
    lt.set(task_type, model_key, prompt_level, avg_energy, avg_acc, len(energies))
    return True


def main():
    parser = argparse.ArgumentParser(description="Run REAL benchmark per BTP report Section 6.3")
    parser.add_argument("--mode", choices=["api", "local", "all"], default="api",
                        help="api=OpenAI only, local=HuggingFace only, all=both")
    parser.add_argument("--models", nargs="+", default=None,
                        help="Override: e.g. gpt35_turbo gpt4 or llama3_8b mistral_7b")
    parser.add_argument("--tasks", nargs="+", default=None,
                        help="Override: subset of task types")
    parser.add_argument("--levels", nargs="+", type=int, default=[0, 1, 2, 3],
                        help="Prompt levels (default: 0 1 2 3)")
    parser.add_argument("--n-samples", type=int, default=10,
                        help="Samples per (task,model,level). Report says N=50.")
    parser.add_argument("--output", default="lookup_table.csv", help="Output path")
    parser.add_argument("--resume", action="store_true", help="Resume, skip existing entries")
    args = parser.parse_args()

    tasks = args.tasks or TASK_TYPES
    lt = EnergyQualityLookupTable(args.output)

    if args.mode in ("api", "all"):
        if not os.environ.get("OPENAI_API_KEY"):
            print("ERROR: Set OPENAI_API_KEY for API mode")
            sys.exit(1)
        models = args.models or list(API_MODELS.keys())
        for task in tasks:
            for model in models:
                if model not in API_MODELS:
                    continue
                for level in args.levels:
                    key = (task, model, level)
                    if args.resume and lt.get(*key):
                        print(f"Skip (exists): {task} | {model} | L{level}")
                        continue
                    print(f"API: {task} | {model} | Level {level} ({args.n_samples} samples)...")
                    ok = benchmark_api(task, model, level, args.n_samples, lt)
                    print(f"  -> {'OK' if ok else 'FAIL'}")
                    lt.save(args.output)

    if args.mode in ("local", "all"):
        models = args.models or ["llama3_8b", "mistral_7b"]
        for model_key in models:
            if model_key not in LOCAL_MODELS:
                continue
            print(f"Loading {model_key}...")
            tokenizer, model = load_local_model(model_key)
            if tokenizer is None:
                print(f"  Skip {model_key}: not found")
                continue
            for task in tasks:
                for level in args.levels:
                    key = (task, model_key, level)
                    if args.resume and lt.get(*key):
                        print(f"Skip (exists): {task} | {model_key} | L{level}")
                        continue
                    print(f"Local: {task} | {model_key} | Level {level} ({args.n_samples} samples)...")
                    ok = benchmark_local(task, model_key, level, args.n_samples, lt, tokenizer, model)
                    print(f"  -> {'OK' if ok else 'FAIL'}")
                    lt.save(args.output)
            # Free memory before next model
            del tokenizer, model
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    print(f"\nDone. Lookup table saved to {args.output}")
    df = lt.get_dataframe()
    filled = df.dropna(subset=["energy_j_per_token"])
    print(f"Populated entries: {len(filled)}")


if __name__ == "__main__":
    main()
