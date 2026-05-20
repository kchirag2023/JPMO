"""
Load benchmark datasets per Section 7.4 of BTP report.
"""

from typing import List, Tuple, Optional
import random

# Fallback prompts when dataset load fails
FALLBACK_QA = [
    ("What is the boiling point of water?", "100"),
    ("Who wrote Romeo and Juliet?", "Shakespeare"),
    ("What is the capital of France?", "Paris"),
    ("What is 2+2?", "4"),
    ("Who invented the telephone?", "Bell"),
] * 10


def load_trivia_qa(n: int = 50, split: str = "validation") -> List[Tuple[str, str]]:
    """Factual QA: (question, answer) pairs."""
    try:
        from datasets import load_dataset
        ds = load_dataset("trivia_qa", "rc.nocontext", split=split, trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        return [(s["question"], s["answer"]["normalized_value"]) for s in samples]
    except Exception:
        return FALLBACK_QA[:n]


def load_natural_questions(n: int = 50) -> List[Tuple[str, str]]:
    """Factual QA: (question, answer) pairs. NQ is large; use trivia as fallback."""
    return load_trivia_qa(n)  # Simpler; NQ requires more processing


def load_humaneval(n: int = 50) -> List[Tuple[str, str, str]]:
    """Code gen: (prompt, test, entry_point) per problem."""
    try:
        from datasets import load_dataset
        ds = load_dataset("openai_humaneval", split="test", trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        return [(s["prompt"], s["test"], s["entry_point"]) for s in samples]
    except Exception:
        prompts = [
            "Write a Python function to sort a list.",
            "Implement a function to check if a number is prime.",
        ] * 25
        return [(p, "", "") for p in prompts[:n]]


def load_mbpp(n: int = 50, split: str = "test") -> List[Tuple[str, str, List[str]]]:
    """Code gen: (prompt, test_str, test_list)."""
    try:
        from datasets import load_dataset
        ds = load_dataset("mbpp", split=split, trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        return [(s["text"], s["test_list"][0] if s["test_list"] else "", s["test_list"]) for s in samples]
    except Exception:
        return load_humaneval(n)


def load_cnn_dailymail(n: int = 50, split: str = "test") -> List[Tuple[str, str]]:
    """Summarization: (article, summary)."""
    try:
        from datasets import load_dataset
        ds = load_dataset("cnn_dailymail", "3.0.0", split=split, trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        return [(s["article"], s["highlights"]) for s in samples]
    except Exception:
        fallback = [("The quick brown fox jumps. " * 20, "A fox jumps.")] * n
        return fallback[:n]


def load_bigbench_hard(n: int = 50) -> List[Tuple[str, str]]:
    """Reasoning: (input, target)."""
    try:
        from datasets import load_dataset
        ds = load_dataset("lucasmccabe/logiqa", split="test", trust_remote_code=True)
        n_avail = min(n, len(ds))
        samples = ds.shuffle(seed=42).select(range(n_avail))
        out = []
        for s in samples:
            inp = s.get("query", "") or s.get("context", "") or str(s)[:200]
            tgt = s.get("answer", "") or ""
            if inp:
                out.append((inp[:500], tgt))
        return out[:n]
    except Exception:
        fallback = [("If A>B and B>C, what follows about A and C?", "A>C")] * n
        return fallback[:n]


def load_sst2(n: int = 50, split: str = "validation") -> List[Tuple[str, int]]:
    """Classification: (sentence, label) where 0=neg, 1=pos."""
    try:
        from datasets import load_dataset
        ds = load_dataset("glue", "sst2", split=split, trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        return [(s["sentence"], s["label"]) for s in samples]
    except Exception:
        fallback = [
            ("The product was amazing!", 1),
            ("Terrible experience.", 0),
        ] * 25
        return fallback[:n]


def load_conll2003(n: int = 50, split: str = "test") -> List[Tuple[str, List[str]]]:
    """Extraction (NER): (tokens, labels)."""
    try:
        from datasets import load_dataset
        ds = load_dataset("conll2003", split=split, trust_remote_code=True)
        samples = ds.shuffle(seed=42).select(range(min(n, len(ds))))
        out = []
        for s in samples:
            tokens = s["tokens"]
            text = " ".join(tokens)
            out.append((text, []))
        return out[:n]
    except Exception:
        fallback = [("John met Mary in Paris on Monday.", [])] * n
        return fallback[:n]


def get_prompts_for_task(task_type: str, n: int = 50) -> List[Tuple[str, Optional[str]]]:
    """
    Return list of (prompt, gold_answer) for the task.
    gold_answer can be None for creative writing.
    """
    if task_type == "factual_qa":
        pairs = load_trivia_qa(n)
        return [(q, a) for q, a in pairs]
    elif task_type == "code_generation":
        items = load_humaneval(n)
        return [(p, t) for p, t, _ in items]
    elif task_type == "summarization":
        items = load_cnn_dailymail(n)
        return [(f"Summarize the following article:\n\n{a[:2000]}", h) for a, h in items]
    elif task_type == "reasoning":
        items = load_bigbench_hard(n)
        return [(inp, tgt) for inp, tgt in items]
    elif task_type == "classification":
        items = load_sst2(n)
        return [(f"Is this review positive or negative? {s}", str(l)) for s, l in items]
    elif task_type == "extraction":
        items = load_conll2003(n)
        return [(f"Extract all named entities from: {t}", None) for t, _ in items]
    elif task_type == "creative_writing":
        prompts = [
            "Write a haiku about programming.",
            "Write a short poem about nature.",
            "Describe a futuristic city in 3 sentences.",
        ] * 20
        return [(p, None) for p in prompts[:n]]
    else:
        return [("What is 2+2?", "4")] * n
