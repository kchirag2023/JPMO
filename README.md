# JPMO — Joint Prompt-Model Optimizer

## Overview
JPMO (Joint Prompt-Model Optimizer) is an energy-aware inference optimization framework for Large Language Models (LLMs). The system jointly optimizes:

- Prompt rewriting
- Model selection
- Energy consumption
- Output quality

The primary objective of JPMO is to minimize inference energy while maintaining acceptable accuracy across different NLP tasks.

---

## Core Idea

Traditional systems optimize either:

- prompts only, or
- model selection only

JPMO performs **joint prompt–model co-optimization**.

Instead of asking:

> “Which prompt is best for this model?”

JPMO asks:

> “Which combination of prompt and model gives the lowest energy cost while preserving output quality?”

---

# Key Features

## 1. Task-Aware Optimization

Incoming prompts are automatically classified into NLP task categories such as:

- Factual Question Answering
- Summarization
- Reasoning
- Code Generation

Different tasks require different optimization strategies.

---

## 2. Multi-Level Prompt Rewriting

JPMO rewrites prompts into multiple optimization levels.

### Level 1 — Mild Optimization
- Removes filler words
- Adds concise response constraints

### Level 2 — Moderate Optimization
- Converts prompts into direct imperative format
- Adds explicit formatting instructions

### Level 3 — Aggressive Optimization
- Compresses prompts to semantic core
- Adds strict output limits
- Minimizes reasoning verbosity

---

## 3. Joint Prompt–Model Selection

The framework evaluates combinations of:

- Task Type
- Prompt Optimization Level
- Language Model

and selects the configuration with:

- minimum energy consumption
- acceptable accuracy
- lowest energy-per-token

---

## 4. Energy Measurement Pipeline

JPMO measures real GPU inference energy using:

- `pynvml`
- `nvidia-smi`
- NVIDIA GPU telemetry

Metrics collected include:

- GPU power usage
- inference latency
- token count
- energy per token
- total inference energy

---

## 5. Energy–Quality Lookup Table

A precomputed lookup table stores benchmarking results for:

```text
(task × model × optimization level)
```

The table contains:

- accuracy
- token statistics
- latency
- energy consumption
- energy per token

This enables fast runtime optimization without repeated benchmarking.

---

# Mathematical Objective

### Total Inference Energy

```math
E_{total}=E_{inference}-E_{idle}
```

### Energy Per Token

```math
E_{token}=\frac{E_{measured}}{N_{tokens}}
```

### Optimization Goal

```math
\min E \quad \text{subject to} \quad A \geq A_{baseline}
```

Where:

- `E` = energy consumption
- `A` = output accuracy

---

# JPMO Pipeline

## Stage 1 — Task Classification

A lightweight classifier identifies the task category.

## Stage 2 — Prompt Rewriting

The prompt is rewritten at multiple optimization levels.

## Stage 3 — Lookup Evaluation

The system queries benchmarked energy–accuracy data.

## Stage 4 — Optimal Selection

JPMO selects the best `(prompt, model)` pair dynamically.

---

# Evaluated Models

The framework was benchmarked using:

- TinyLlama
- Llama2-7B
- Llama2-13B

---

# Experimental Results

JPMO achieved:

- **48.4% – 93.3% energy reduction**
- Significant reduction in GPU power consumption
- Lower energy-per-token
- Competitive output accuracy

## Major Findings

- Summarization and reasoning tasks benefited most from optimization.
- Smaller models handled simpler tasks efficiently.
- Code generation still required larger models.
- Prompt optimization significantly reduced token generation cost.

---

# Environmental Impact

JPMO converts energy savings into CO₂-equivalent metrics to quantify sustainability impact.

The framework demonstrates that:

- reducing output tokens,
- selecting smaller models intelligently,
- and optimizing prompts jointly

can substantially reduce the environmental footprint of LLM inference systems.

---

# Technologies Used

- Python
- Ollama
- pynvml
- NVIDIA-SMI
- Pandas
- HuggingFace Datasets

---

# Future Scope

Potential extensions include:

- GPT / Claude / Gemini integration
- Real-time adaptive optimization
- Reinforcement learning-based selection
- Carbon-aware scheduling
- Multimodal AI optimization
- Cloud-scale deployment

---

# Conclusion

JPMO demonstrates that sustainable AI inference is achievable through intelligent co-optimization of prompts and models. Rather than relying solely on larger models, the framework dynamically selects the most energy-efficient configuration while maintaining practical output quality.

The project establishes a strong foundation for scalable, sustainable, and energy-aware AI systems.
