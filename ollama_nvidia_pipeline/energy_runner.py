import argparse
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

try:
    import pynvml
except ImportError:
    pynvml = None  # type: ignore


class GpuPowerSampler:
    def __init__(self, interval: float = 0.2):
        self.interval = interval
        self.samples: List[Tuple[float, float]] = []
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.use_pynvml = False
        self.handle = None

        if pynvml is not None:
            try:
                pynvml.nvmlInit()
                self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                self.use_pynvml = True
            except Exception:
                self.use_pynvml = False

    def _sample_once(self) -> float:
        if self.use_pynvml and self.handle is not None:
            try:
                power_mw = pynvml.nvmlDeviceGetPowerUsage(self.handle)
                return float(power_mw) / 1000.0
            except Exception:
                pass

        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=power.draw",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return 0.0
        try:
            return float(result.stdout.strip())
        except ValueError:
            return 0.0

    def _run(self) -> None:
        while not self._stop.is_set():
            timestamp = time.time()
            power = self._sample_once()
            self.samples.append((timestamp, power))
            time.sleep(self.interval)

    def start(self) -> None:
        self.samples.clear()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None

    def energy_joules(self) -> float:
        if len(self.samples) < 2:
            return 0.0
        energy = 0.0
        for a, b in zip(self.samples, self.samples[1:]):
            dt = b[0] - a[0]
            energy += a[1] * dt
        return energy

    def average_power(self) -> float:
        if not self.samples:
            return 0.0
        return sum(p for _, p in self.samples) / len(self.samples)


def get_btp_transfer_mac_loader_path() -> str:
    root = Path(__file__).resolve().parents[1]
    primary = root / "BTP_transfer_mac"
    if primary.exists():
        return str(primary)
    alternate = root / "BTP_all" / "BTP_transfer_mac"
    if alternate.exists():
        return str(alternate)
    raise FileNotFoundError(
        f"Could not find BTP_transfer_mac under {root} or {root / 'BTP_all'}"
    )


def load_prompts(task: str, count: int):
    sys.path.insert(0, get_btp_transfer_mac_loader_path())
    from datasets_loader import get_prompts_for_task

    return get_prompts_for_task(task, count)


def run_ollama(model: str, prompt: str, max_tokens: int = 128) -> Tuple[str, int]:
    command = [
        "ollama",
        "run",
        model,
        prompt,
    ]
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out, err = process.communicate()
    if process.returncode != 0:
        raise RuntimeError(f"Ollama failed: {err.strip()}")
    text = out.strip()
    return text, max(1, len(text.split()))


def measure_idle_power(duration: float = 3.0, interval: float = 0.2) -> float:
    sampler = GpuPowerSampler(interval=interval)
    sampler.start()
    time.sleep(duration)
    sampler.stop()
    return sampler.average_power()


def measure_ollama_inference(
    model: str,
    prompt: str,
    max_tokens: int = 128,
    sample_interval: float = 0.2,
    idle_duration: float = 3.0,
    idle_power: Optional[float] = None,
) -> Dict[str, object]:
    if idle_power is None:
        idle_power = measure_idle_power(duration=idle_duration, interval=sample_interval)
    sampler = GpuPowerSampler(interval=sample_interval)
    sampler.start()
    start = time.time()
    text, token_count = run_ollama(model, prompt, max_tokens=max_tokens)
    end = time.time()
    sampler.stop()

    wall_time = end - start
    raw_energy = sampler.energy_joules()
    baseline_energy = idle_power * wall_time
    measured_energy = max(0.0, raw_energy - baseline_energy)

    return {
        "model": model,
        "prompt": prompt,
        "output": text,
        "tokens": token_count,
        "wall_time_s": wall_time,
        "idle_power_w": idle_power,
        "average_power_w": sampler.average_power(),
        "raw_energy_j": raw_energy,
        "baseline_energy_j": baseline_energy,
        "measured_energy_j": measured_energy,
        "energy_per_token_j": measured_energy / token_count if token_count > 0 else 0.0,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Measure Ollama GPU energy with NVIDIA telemetry.")
    parser.add_argument("--model", required=True, help="Ollama model name, e.g. tinyllama")
    parser.add_argument("--prompt", required=True, help="Prompt text")
    parser.add_argument("--max-tokens", type=int, default=128, help="Maximum output tokens")
    parser.add_argument("--interval", type=float, default=0.2, help="GPU sample interval in seconds")
    parser.add_argument("--idle-duration", type=float, default=3.0, help="Idle baseline sampling duration in seconds")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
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
