import argparse
import csv
import importlib
import re
import sys
from pathlib import Path
from statistics import mean
from typing import List, Optional, Tuple

from energy_runner import measure_ollama_inference, get_btp_transfer_mac_loader_path, measure_idle_power


def load_prompts(task: str, count: int) -> List[Tuple[str, Optional[str]]]:
    sys.path.insert(0, get_btp_transfer_mac_loader_path())
    datasets_loader = importlib.import_module("datasets_loader")
    return datasets_loader.get_prompts_for_task(task, count)


def load_prompt_rewriter():
    sys.path.insert(0, get_btp_transfer_mac_loader_path())
    return importlib.import_module("prompt_rewriter")


def sanitize_text(text: str) -> str:
    # Remove terminal escape codes and control characters that can appear in subprocess output.
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    text = text.replace("\r", "")
    # Keep newlines, but collapse repeated whitespace to preserve readability.
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def compute_accuracy(task: str, prediction: str, reference: Optional[str]) -> Optional[float]:
    if reference is None:
        return None
    sys.path.insert(0, get_btp_transfer_mac_loader_path())
    import importlib

    accuracy_metrics = importlib.import_module("accuracy_metrics")
    score = accuracy_metrics.compute_accuracy(task, prediction, reference)
    return score * 100.0 if score is not None else None


def write_lookup_table(
    task: str,
    model: str,
    prompt_level: int,
    prompt_level_name: str,
    energy_per_token: float,
    accuracy_pct: Optional[float],
    n_samples: int,
    output_dir: Path,
) -> None:
    rows = [
        {
            "task_type": task,
            "model": model,
            "prompt_level": prompt_level,
            "prompt_level_name": prompt_level_name,
            "energy_j_per_token": energy_per_token,
            "accuracy_pct": accuracy_pct if accuracy_pct is not None else "",
            "n_samples": n_samples,
        }
    ]
    csv_path = output_dir / f"lookup_table_level{prompt_level}.csv"
    json_path = output_dir / f"lookup_table_level{prompt_level}.json"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "task_type",
                "model",
                "prompt_level",
                "prompt_level_name",
                "energy_j_per_token",
                "accuracy_pct",
                "n_samples",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    import json

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)


def write_detail_csv(rows: List[dict], output_dir: Path, task: str, model: str, prompt_level: int) -> None:
    detail_path = output_dir / f"lookup_table_details_{task}_{model}_level{prompt_level}.csv"
    fieldnames = [
        "prompt_index",
        "raw_prompt",
        "rewritten_prompt",
        "gold_answer",
        "output",
        "tokens",
        "wall_time_s",
        "idle_power_w",
        "average_power_w",
        "raw_energy_j",
        "baseline_energy_j",
        "measured_energy_j",
        "energy_per_token_j",
        "accuracy_pct",
    ]
    with detail_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build lookup table from Ollama energy measurements.")
    parser.add_argument("--task", required=True, help="Task name from BTP_transfer_mac, e.g. factual_qa")
    parser.add_argument("--model", required=True, help="Ollama model name, e.g. tinyllama")
    parser.add_argument("--count", type=int, default=5, help="Number of prompts to measure")
    parser.add_argument("--max-tokens", type=int, default=128, help="Maximum output tokens")
    parser.add_argument("--interval", type=float, default=0.2, help="GPU sample interval in seconds")
    parser.add_argument("--idle-duration", type=float, default=3.0, help="Idle baseline duration in seconds")
    parser.add_argument("--prompt-level", type=int, choices=[0, 1, 2, 3], default=0, help="Prompt rewrite level")
    parser.add_argument("--all-levels", action="store_true", help="Run lookup table generation for all prompt levels")
    return parser.parse_args()


def build_lookup_table_for_level(
    task: str,
    model: str,
    prompt_level: int,
    count: int,
    max_tokens: int,
    sample_interval: float,
    idle_duration: float,
    output_dir: Path,
) -> None:
    prompt_rewriter = load_prompt_rewriter()
    prompt_level_name = prompt_rewriter.get_level_name(prompt_level)
    prompts = load_prompts(task, count)

    # Measure idle power once at the start, before any model loading
    idle_power = measure_idle_power(duration=idle_duration, interval=sample_interval)

    detail_rows = []
    energy_tokens = []
    accuracies = []
    for index, (prompt, reference) in enumerate(prompts, start=1):
        print(f"Measuring sample {index}/{len(prompts)} for task {task} level {prompt_level} ({prompt_level_name})...")
        prompt_to_use = prompt_rewriter.rewrite_prompt(prompt, prompt_level, task)
        result = measure_ollama_inference(
            model=model,
            prompt=prompt_to_use,
            max_tokens=max_tokens,
            sample_interval=sample_interval,
            idle_power=idle_power,
        )
        output_text = sanitize_text(result["output"])
        accuracy = compute_accuracy(task, output_text, reference)
        if accuracy is not None:
            accuracies.append(accuracy)

        energy_tokens.append(result["energy_per_token_j"])
        detail_rows.append(
            {
                "prompt_index": index,
                "raw_prompt": prompt,
                "rewritten_prompt": prompt_to_use,
                "gold_answer": reference if reference is not None else "",
                "output": output_text,
                "tokens": result["tokens"],
                "wall_time_s": result["wall_time_s"],
                "idle_power_w": result["idle_power_w"],
                "average_power_w": result["average_power_w"],
                "raw_energy_j": result["raw_energy_j"],
                "baseline_energy_j": result["baseline_energy_j"],
                "measured_energy_j": result["measured_energy_j"],
                "energy_per_token_j": result["energy_per_token_j"],
                "accuracy_pct": accuracy if accuracy is not None else "",
            }
        )

    avg_energy = mean(energy_tokens) if energy_tokens else 0.0
    avg_accuracy = mean(accuracies) if accuracies else None
    write_lookup_table(
        task=task,
        model=model,
        prompt_level=prompt_level,
        prompt_level_name=prompt_level_name,
        energy_per_token=avg_energy,
        accuracy_pct=avg_accuracy,
        n_samples=len(energy_tokens),
        output_dir=output_dir,
    )
    write_detail_csv(detail_rows, output_dir, task, model, prompt_level)
    print(f"Wrote lookup_table_level{prompt_level}.csv and lookup_table_level{prompt_level}.json in {output_dir}")
    if avg_accuracy is not None:
        print(f"Average accuracy: {avg_accuracy:.2f}%")
    print(f"Average energy per token: {avg_energy:.6f} J")


def main() -> None:
    args = parse_args()
    output_dir = Path(__file__).resolve().parent

    if args.all_levels:
        for prompt_level in [0, 1, 2, 3]:
            build_lookup_table_for_level(
                task=args.task,
                model=args.model,
                prompt_level=prompt_level,
                count=args.count,
                max_tokens=args.max_tokens,
                sample_interval=args.interval,
                idle_duration=args.idle_duration,
                output_dir=output_dir,
            )
    else:
        build_lookup_table_for_level(
            task=args.task,
            model=args.model,
            prompt_level=args.prompt_level,
            count=args.count,
            max_tokens=args.max_tokens,
            sample_interval=args.interval,
            idle_duration=args.idle_duration,
            output_dir=output_dir,
        )


if __name__ == "__main__":
    main()
