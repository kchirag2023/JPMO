from energy_runner import measure_ollama_inference


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Measure Ollama GPU energy using NVIDIA telemetry.")
    parser.add_argument("--model", required=True, help="Ollama model name, e.g. tinyllama")
    parser.add_argument("--prompt", required=True, help="Prompt text")
    parser.add_argument("--max-tokens", type=int, default=128, help="Maximum output tokens")
    parser.add_argument("--interval", type=float, default=0.2, help="GPU sample interval in seconds")
    parser.add_argument("--idle-duration", type=float, default=3.0, help="Idle baseline duration in seconds")
    args = parser.parse_args()

    result = measure_ollama_inference(
        model=args.model,
        prompt=args.prompt,
        max_tokens=args.max_tokens,
        sample_interval=args.interval,
        idle_duration=args.idle_duration,
    )

    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
