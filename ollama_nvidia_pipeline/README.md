# Ollama + NVIDIA Energy Measurement Pipeline

This folder provides a simple Python pipeline that:
- uses Ollama local models
- measures real GPU power with NVIDIA telemetry
- loads prompts from the BTP_transfer_mac benchmark dataset loader
- records total joules and estimated energy per output token

## Setup

Open PowerShell in `c:\Users\Rahul\Downloads\BTP_all\ollama_nvidia_pipeline` and run:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Also ensure Ollama is installed and available from PowerShell:

```powershell
ollama --version
```

Install or pull a model for your RTX 3050:

```powershell
ollama pull tinyllama
ollama pull llama2:7b
```

## Commands

### Run a single prompt measurement

```powershell
python measure_ollama_power.py --model tinyllama --prompt "Write a short poem about energy efficiency." --max-tokens 128
```

### Benchmark a dataset task

```powershell
python benchmark_dataset.py --task factual_qa --model tinyllama --count 5 --max-tokens 128
```

Saved results will be written to CSV files like `results_factual_qa_tinyllama.csv`.

### Build a lookup table from measurements

```powershell
python build_lookup_table.py --task factual_qa --model tinyllama --count 5 --max-tokens 128
```

This writes:
- `lookup_table.csv`
- `lookup_table.json`
- `lookup_table_details_factual_qa_tinyllama.csv`

## Notes

- This pipeline uses `nvidia-smi` or `pynvml` to sample GPU power every 0.2 seconds.
- It subtracts a short idle baseline before inference, which improves measurement quality.
- For RTX 3050, prefer smaller models like `tinyllama`; 7B may be possible only if memory allows.
