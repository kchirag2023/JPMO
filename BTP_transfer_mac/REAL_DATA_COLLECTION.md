# Steps to Collect Real Lookup Table Data (Per BTP Report)

Follow these steps exactly as specified in **Section 6.3** and **Section 7** of the BTP report.

---

## Prerequisites (Section 7)

### Hardware
- **GPU:** NVIDIA RTX 4080 (16 GB) or similar — for local models
- **RAM:** 16 GB minimum (24 GB recommended for Llama-3 70B in 4-bit)
- **Storage:** ~100 GB for model weights + datasets

### Software
- Python 3.9+
- CodeCarbon, pyNVML (for energy measurement)
- Hugging Face `datasets`, `transformers`, `evaluate`
- OpenAI Python SDK (for GPT-3.5/GPT-4)

---

## Step 1: Set Up Environment

```bash
cd /Users/ryadav2/Downloads/BTP
python3 -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

For **local models** (Llama-3, Mistral), you also need:
- CUDA-capable GPU
- `pip install bitsandbytes accelerate` (for 4-bit quantization of 70B)

For **API models** (GPT-3.5, GPT-4):
- `export OPENAI_API_KEY=your_key`

---

## Step 2: Load Benchmark Datasets (Section 7.4)

The report specifies these datasets from Hugging Face:

| Task Type      | Dataset        | Hugging Face ID                    |
|----------------|----------------|------------------------------------|
| Factual QA     | TriviaQA       | `trivia_qa`                        |
| Factual QA     | Natural Questions | `natural_questions`             |
| Code Generation| HumanEval      | `openai_humaneval`                 |
| Code Generation| MBPP           | `mbpp`                             |
| Summarization  | CNN/DailyMail  | `cnn_dailymail`                     |
| Reasoning      | BIG-Bench Hard | `google/bigbenchhard`              |
| Classification | SST-2          | `glue` (sst2 config)               |
| Extraction     | CoNLL-2003     | `conll2003`                        |
| Creative Writing | Custom prompts (no standard dataset) |

---

## Step 3: Run Experiments Per (Task, Model, Prompt Level)

For **each** combination of:
- **Task type** (7 types)
- **Model** (Llama-3 8B, Llama-3 70B, Mistral 7B, GPT-3.5, GPT-4)
- **Prompt level** (0=raw, 1=mild, 2=moderate, 3=aggressive)

Do the following:

### 3a. Sample N=50 prompts from the benchmark

Use the dataset for that task. For creative writing, use a fixed set of 50 prompts.

### 3b. For each prompt:
1. **Rewrite** the prompt at the target level (0–3) using the Prompt Rewriter
2. **Run inference** (local model or API)
3. **Measure energy:**
   - **Local:** CodeCarbon tracks GPU/CPU power via pyNVML → joules
   - **API:** E = (output_tokens) × ε_model (from MELODI literature)
4. **Compute accuracy** (Section 6.3):
   - **Summarization:** ROUGE-L
   - **Code generation:** pass@1 (code executes correctly)
   - **Factual QA:** exact match (or F1)
   - **Reasoning / Creative:** LLM-as-judge score

### 3c. Aggregate
- **Energy (J/token):** mean(energy_per_inference / output_tokens) over 50 samples
- **Accuracy (%):** mean(accuracy_scores) × 100

### 3d. Write to lookup table
Store `(task, model, prompt_level) → (energy_j_per_token, accuracy_pct)`.

---

## Step 4: Energy Measurement Details (Section 6.5)

### Local models (CodeCarbon + pyNVML)
- CodeCarbon integrates power over inference duration → joules
- Ensure **no other GPU processes** during measurement
- For 70B: use 4-bit quantization to fit 16 GB GPU

### API models (MELODI coefficients)
- E_estimated = T_output × ε_model
- ε_model: energy per output token (J/token) from MELODI paper
- Get output token count from API response (`usage.completion_tokens`)

### CO₂ conversion
- CO2 (g) = (E_joules / 3,600,000) × 400

---

## Step 5: Accuracy Metrics (Section 6.3)

| Task           | Metric        | How to compute                          |
|----------------|---------------|-----------------------------------------|
| Summarization  | ROUGE-L       | `evaluate` library, `rouge` metric      |
| Code generation| pass@1        | Run generated code, check correctness   |
| Factual QA     | Exact match   | Compare to gold answer                  |
| Classification | Accuracy      | Compare predicted label to gold         |
| Extraction     | F1 / exact    | Compare extracted spans to gold        |
| Reasoning      | LLM-as-judge  | Use GPT-4 to score correctness (0–1)     |
| Creative       | LLM-as-judge  | Same as reasoning                      |

---

## Step 6: Run the Real Benchmark Script

```bash
# 1. Quick validation (1 task, 1 model, 10 samples) - ~2 min
python run_real_benchmark.py --mode api --tasks factual_qa --models gpt35_turbo --n-samples 10

# 2. API models, all tasks (no GPU needed) - ~30-60 min
export OPENAI_API_KEY=sk-...
python run_real_benchmark.py --mode api --n-samples 10

# 3. Local models (requires GPU, 16GB+ VRAM)
python run_real_benchmark.py --mode local --models llama3_8b mistral_7b --n-samples 10

# 4. Full run per report (N=50)
python run_real_benchmark.py --mode api --n-samples 50
python run_real_benchmark.py --mode local --models llama3_8b mistral_7b --n-samples 50
```

**Note:** Full experiment = 7 tasks × 5 models × 4 levels × 50 samples = **7,000 inferences**.  
- API: ~1–5 sec/inference → few hours total  
- Local 8B: ~5–30 sec/inference → hours  
- Local 70B: ~10–30 min per inference → days of compute  
- Use `--resume` to skip already-populated entries

---

## Step 7: Validate and Export

After completion:
1. Check `lookup_table.csv` has real values (no NaN for run configs)
2. Run `python run_jpmo_demo.py "What is the boiling point of water?"` to verify Pareto selector
3. Export for report: `python export_report_table.py`

---

## Recommended Order (Minimal First)

1. **Quick validation:** 1 task × 1 model × 4 levels × 5 samples
2. **API-only run:** All 7 tasks × GPT-3.5 × 4 levels × 10 samples (~30 min)
3. **Local 8B:** All 7 tasks × Llama-3 8B × 4 levels × 50 samples (~few hours)
4. **Full run:** All combinations × 50 samples (days)
