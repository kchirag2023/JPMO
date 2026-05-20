"""
Configuration for JPMO Energy-Quality Lookup Table
Based on BTP Report: Energy Aware Prompt Engineering
"""

# Task types (from Section 6.1)
TASK_TYPES = [
    "factual_qa",
    "code_generation",
    "summarization",
    "reasoning",
    "classification",
    "extraction",
    "creative_writing",
]

# Models (from Section 7.3)
MODELS = {
    "llama3_8b": {"size": "8B", "access": "local", "type": "local"},
    "llama3_70b": {"size": "70B", "access": "local", "type": "local"},
    "mistral_7b": {"size": "7B", "access": "local", "type": "local"},
    "gpt35_turbo": {"size": "~20B", "access": "api", "type": "api"},
    "gpt4": {"size": "~1.8T", "access": "api", "type": "api"},
}

# Prompt levels (from Section 6.2)
PROMPT_LEVELS = {
    0: "raw",       # Original prompt
    1: "mild",      # Remove filler, add length constraint
    2: "moderate",  # Imperative form, format specs
    3: "aggressive", # Minimal semantic core, max constraints
}

# Energy per output token ε (J/token) for E = output_tokens × ε
# From MELODI (arXiv:2407.16893) Table 2: kWh/response × 3.6e6 ÷ tokens
# See ENERGY_COEFFICIENTS_LITERATURE.md for full table
ENERGY_PER_TOKEN_JOULE = {
    # MELODI published values
    "llama3_8b": 1.89,       # MELODI: 1.34e-04 kWh, 255 tok
    "llama3_70b": 32.4,      # MELODI: 2.26e-03 kWh, 251 tok
    "codellama_7b": 1.64,    # MELODI: 2.05e-04 kWh, 451 tok
    "codellama_70b": 48.0,   # MELODI: 4.40e-03 kWh, 330 tok
    "gemma_2b": 1.07,        # MELODI: 8.30e-05 kWh, 279 tok
    "gemma_7b": 2.11,        # MELODI: 1.46e-04 kWh, 249 tok
    # Estimated (no MELODI data)
    "tinyllama": 0.8,        # ~1.1B, interpolate from gemma-2b
    "mistral_7b": 2.0,       # Similar to gemma-7b
    "gpt35_turbo": 1.5,      # API estimate
    "gpt4": 5.0,             # API estimate
}

# Benchmark datasets (from Section 7.4)
BENCHMARK_DATASETS = {
    "factual_qa": ["trivia_qa", "natural_questions"],
    "code_generation": ["human_eval", "mbpp"],
    "summarization": ["cnn_dailymail"],
    "reasoning": ["big_bench_hard"],
    "classification": ["sst2"],
    "extraction": ["conll2003"],
    "creative_writing": ["custom"],
}

# Number of samples per (task, model, level) for lookup table
N_SAMPLES_PER_CONFIG = 50

# CO2 conversion: 400 g/kWh (global average grid)
CO2_EMISSION_FACTOR_G_PER_KWH = 400
JOULES_TO_KWH = 1 / 3_600_000
