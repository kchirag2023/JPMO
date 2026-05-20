# Energy Coefficients (ε) from Literature for E = output_tokens × ε

Use these values in the formula: **E (Joules) = output_tokens × ε (J/token)**

---

## MELODI Paper (arXiv:2407.16893) – Table 2

*Source: "The Price of Prompting: Profiling Energy Use in Large Language Models Inference"*  
*Conversion: kWh/response × 3.6e6 ÷ avg_tokens = J/token*

| Model | Avg energy (kWh/response) | Avg tokens | **ε (J/token)** |
|-------|---------------------------|------------|-----------------|
| codellama-7b | 2.05e-04 | 451.52 | **1.635** |
| codellama-70b | 4.40e-03 | 330.04 | **48.0** |
| gemma-2b | 8.30e-05 | 279.32 | **1.07** |
| gemma-7b | 1.46e-04 | 249.41 | **2.11** |
| llama3-8b | 1.34e-04 | 255.20 | **1.89** |
| llama3-70b | 2.26e-03 | 251.46 | **32.4** |

**Hardware in MELODI:** Server (RTX A5000), Workstation (RTX A2000), Laptops (Quadro RTX 4000, CPU-only). Values vary by hardware.

---

## Models NOT in MELODI – Use Estimates

| Model | ε (J/token) | Source |
|-------|-------------|--------|
| **TinyLlama 1.1B** | ~0.5–1.0 | Interpolate from gemma-2b (smaller → lower) |
| **Mistral 7B** | ~2.0–2.5 | Similar to gemma-7b / llama3-8b |
| **GPT-3.5 Turbo** | ~0.8–2.0 | Industry estimates; no direct measurement |
| **GPT-4** | ~3–10 | Industry estimates; no direct measurement |

*API models: No published ε from OpenAI. Use conservative estimates.*

---

## TokenPowerBench (arXiv:2512.03024)

Measures joules per token for Llama, Falcon, Qwen, Mistral. Dataset may have Mistral 7B values.

---

## Summary: Models with Published ε

| Has published ε? | Models |
|------------------|--------|
| **Yes (MELODI)** | codellama-7b, codellama-70b, gemma-2b, gemma-7b, llama3-8b, llama3-70b |
| **No** | TinyLlama, Mistral 7B, GPT-3.5, GPT-4 |
