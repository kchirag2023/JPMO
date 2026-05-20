#!/bin/bash
# Run lookup table population with smallest local model (TinyLlama 1.1B)
# Requires: GPU with ~2GB VRAM, internet for first run

set -e
cd "$(dirname "$0")"

echo "=== Activating environment ==="
source .venv/bin/activate 2>/dev/null || true

echo "=== Installing dependencies (if needed) ==="
pip install -q datasets transformers accelerate codecarbon torch 2>/dev/null || true

echo "=== Running benchmark: TinyLlama 1.1B, 5 samples per config ==="
echo "This will: load datasets, load TinyLlama, run inference with CodeCarbon, compute accuracy"
echo ""

python3 run_real_benchmark.py \
  --mode local \
  --models tinyllama \
  --n-samples 5 \
  --output lookup_table.csv \
  --resume

echo ""
echo "=== Done. Check lookup_table.csv for tinyllama rows ==="
