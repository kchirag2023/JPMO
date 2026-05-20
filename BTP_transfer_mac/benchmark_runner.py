"""
Benchmark Runner for Lookup Table Population
Runs N samples per (task, model, prompt_level) and records energy + accuracy.
"""

import os
from typing import Optional, List, Tuple, Callable
import pandas as pd

from BTP_transfer_mac.config import TASK_TYPES, N_SAMPLES_PER_CONFIG
from BTP_transfer_mac.lookup_table import EnergyQualityLookupTable
from BTP_transfer_mac.prompt_rewriter import rewrite_prompt
from BTP_transfer_mac.energy_estimator import estimate_energy_from_tokens, get_energy_with_codecarbon


# Sample prompts per task (minimal for quick demo)
SAMPLE_PROMPTS = {
    "factual_qa": [
        "What is the boiling point of water?",
        "Who wrote Romeo and Juliet?",
        "What is the capital of France?",
    ],
    "code_generation": [
        "Write a Python function to sort a list.",
        "Implement a function to check if a number is prime.",
    ],
    "summarization": [
        "Summarize: The quick brown fox jumps over the lazy dog. This is a test.",
    ],
    "reasoning": [
        "If A > B and B > C, what can we conclude about A and C?",
    ],
    "classification": [
        "Is this positive or negative: The product was amazing!",
    ],
    "extraction": [
        "Extract dates from: Meeting on Jan 15, 2024 and Feb 20, 2024.",
    ],
    "creative_writing": [
        "Write a short haiku about coding.",
    ],
}


def run_openai_inference(
    prompt: str,
    model: str = "gpt-3.5-turbo",
    api_key: Optional[str] = None,
) -> Tuple[str, int]:
    """Run inference via OpenAI API. Returns (response_text, n_output_tokens)."""
    api_key = api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not set")

    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=150,
    )
    content = resp.choices[0].message.content or ""
    tokens = resp.usage.completion_tokens if resp.usage else len(content.split()) * 2
    return content, tokens


def compute_accuracy_simple(
    task_type: str,
    prompt: str,
    response: str,
    expected: Optional[str] = None,
) -> float:
    """
    Simplified accuracy: 0.7-0.95 based on response length and task.
    For full implementation: use ROUGE-L, pass@1, exact match, etc.
    """
    # Placeholder: reasonable values for demo
    if not response or len(response.strip()) < 5:
        return 0.5
    base = 0.85
    if task_type == "code_generation" and "def " in response:
        base = 0.88
    if task_type == "factual_qa" and len(response) > 20:
        base = 0.90
    return min(0.98, base + 0.02 * (len(response) > 50))


def run_benchmark_openai(
    task_type: str,
    model_key: str,
    prompt_level: int,
    n_samples: int = 5,
    api_key: Optional[str] = None,
) -> Tuple[float, float]:
    """
    Run n_samples inferences via OpenAI, return (avg_energy_j_per_token, avg_accuracy).
    """
    model_map = {"gpt35_turbo": "gpt-3.5-turbo", "gpt4": "gpt-4"}
    if model_key not in model_map:
        raise ValueError(f"OpenAI benchmark supports gpt35_turbo, gpt4; got {model_key}")

    prompts = SAMPLE_PROMPTS.get(task_type, SAMPLE_PROMPTS["factual_qa"])
    energies = []
    accs = []

    for i in range(n_samples):
        raw = prompts[i % len(prompts)]
        prompt = rewrite_prompt(raw, prompt_level, task_type)
        try:
            resp, n_tok = run_openai_inference(prompt, model_map[model_key], api_key)
            e = estimate_energy_from_tokens(model_key, n_tok, prompt_level)
            energies.append(e / max(1, n_tok))
            accs.append(compute_accuracy_simple(task_type, prompt, resp))
        except Exception as ex:
            print(f"  Error: {ex}")
            continue

    if not energies:
        return 0.0, 0.0
    return sum(energies) / len(energies), sum(accs) / len(accs) * 100


def run_benchmark_local(
    task_type: str,
    model_key: str,
    prompt_level: int,
    n_samples: int = 3,
) -> Tuple[float, float]:
    """
    Run local model inference with CodeCarbon.
    Requires transformers + model loaded. Simplified for demo.
    """
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch
    except ImportError:
        return 0.0, 0.0

    model_map = {
        "llama3_8b": "meta-llama/Llama-3-8B",
        "mistral_7b": "mistralai/Mistral-7B-v0.1",
    }
    if model_key not in model_map:
        return 0.0, 0.0

    prompts = SAMPLE_PROMPTS.get(task_type, SAMPLE_PROMPTS["factual_qa"])
    energies = []
    accs = []

    def _infer():
        tokenizer = AutoTokenizer.from_pretrained(model_map[model_key])
        model = AutoModelForCausalLM.from_pretrained(
            model_map[model_key],
            torch_dtype=torch.float16,
            device_map="auto",
        )
        raw = prompts[0]
        prompt = rewrite_prompt(raw, prompt_level, task_type)
        inp = tokenizer(prompt, return_tensors="pt").to(model.device)
        out = model.generate(**inp, max_new_tokens=50)
        n_tok = out.shape[1] - inp.input_ids.shape[1]
        resp = tokenizer.decode(out[0][inp.input_ids.shape[1]:])
        return resp, n_tok

    for _ in range(n_samples):
        try:
            joules, (resp, n_tok) = get_energy_with_codecarbon(_infer)
            energies.append(joules / max(1, n_tok))
            accs.append(compute_accuracy_simple(task_type, "", resp))
        except Exception as ex:
            print(f"  Local inference error: {ex}")
            break

    if not energies:
        return 0.0, 0.0
    return sum(energies) / len(energies), sum(accs) / len(accs) * 100
