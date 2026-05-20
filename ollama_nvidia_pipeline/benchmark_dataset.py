import argparse
import csv
import sys
from pathlib import Path
from typing import List, Tuple

from energy_runner import measure_ollama_inference, get_btp_transfer_mac_loader_path


def load_prompts(task: str, count: int) -> List[Tuple[str, str]]:
    sys.path.insert(0, get_btp_transfer_mac_loader_path())
    from datasets_loader import get_prompts_for_task

    return get_prompts_for_task(task, count)


def write_csv(rows: List[dict], path: Path) -> None:
    fieldnames = [
        "task",
        "model",
        "prompt_index",
        "prompt",
        "output",
        "tokens",
        "wall_time_s",
        "idle_power_w",
        "average_power_w",
        "raw_energy_j",
        "baseline_energy_j",
        "measured_energy_j",
        "energy_per_token_j",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark an Ollama model on BTP_transfer_mac dataset prompts.")
    parser.add_argument("--task", required=True, help="Task name from BTP_transfer_mac, e.g. factual_qa")
    parser.add_argument("--model", required=True, help="Ollama model name, e.g. tinyllama")
    parser.add_argument("--count", type=int, default=5, help="Number of prompts to measure")
    parser.add_argument("--max-tokens", type=int, default=128, help="Maximum output tokens")
    parser.add_argument("--interval", type=float, default=0.2, help="GPU sample interval in seconds")
    parser.add_argument("--idle-duration", type=float, default=3.0, help="Idle baseline duration in seconds")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    prompts = load_prompts(args.task, args.count)

    rows = []
    for index, (prompt, gold) in enumerate(prompts, start=1):
        print(f"Running sample {index}/{len(prompts)} for task {args.task}...")
        result = measure_ollama_inference(
            model=args.model,
            prompt=prompt,
            max_tokens=args.max_tokens,
            sample_interval=args.interval,
            idle_duration=args.idle_duration,
        )
        row = {
            "task": args.task,
            "model": args.model,
            "prompt_index": index,
            "prompt": prompt[:400],
            "output": result["output"][:400],
            "tokens": result["tokens"],
            "wall_time_s": result["wall_time_s"],
            "idle_power_w": result["idle_power_w"],
            "average_power_w": result["average_power_w"],
            "raw_energy_j": result["raw_energy_j"],
            "baseline_energy_j": result["baseline_energy_j"],
            "measured_energy_j": result["measured_energy_j"],
            "energy_per_token_j": result["energy_per_token_j"],
        }
        rows.append(row)

    output_path = Path(f"results_{args.task}_{args.model}.csv")
    write_csv(rows, output_path)
    print(f"Saved results to {output_path}")


if __name__ == "__main__":
    main()
