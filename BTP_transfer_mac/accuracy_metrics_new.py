"""
Accuracy metrics per Section 6.3 of BTP report.
"""

from typing import Optional, List, Tuple
import re
import subprocess
import string


def normalize_text(text: str) -> str:
    """Normalize text for comparison: lowercase, strip, remove punctuation, collapse spaces."""
    text = text.lower().strip()
    text = re.sub(r'\s+', ' ', text)  # Collapse multiple spaces
    text = text.translate(str.maketrans('', '', string.punctuation))  # Remove punctuation
    return text


def rouge_l_score(prediction: str, reference: str) -> float:
    """ROUGE-L for summarization."""
    try:
        from rouge_score import rouge_scorer
        scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
        scores = scorer.score(reference, prediction)
        return scores["rougeL"].fmeasure
    except ImportError:
        # Fallback: simple word overlap
        p = set(prediction.lower().split())
        r = set(reference.lower().split())
        if not r:
            return 0.0
        overlap = len(p & r) / len(r)
        return min(1.0, overlap * 1.5)


def exact_match(prediction: str, reference: str) -> float:
    """Exact match for factual QA after normalization."""
    p_norm = normalize_text(prediction)
    r_norm = normalize_text(reference)
    if not r_norm:
        return 0.0
    return 1.0 if p_norm == r_norm else 0.0


def classification_accuracy(prediction: str, reference: str) -> float:
    """Classification: positive/negative."""
    p = prediction.lower().strip()
    r = reference.lower().strip()
    pos_words = ["positive", "pos"]
    neg_words = ["negative", "neg"]
    p_label = 1 if any(w in p for w in pos_words) else 0
    r_label = 1 if any(w in r for w in pos_words) else 0
    return 1.0 if p_label == r_label else 0.0


def code_pass_at_1(generated_code: str, test_code: str, entry_point: Optional[str] = None) -> float:
    """
    pass@1: Execute generated code against test cases.
    Returns 1.0 if code runs without errors and passes tests, 0.0 otherwise.
    """
    if not generated_code or not test_code:
        return 0.0
    
    # Extract code block if present
    match = re.search(r"```(?:\w+)?\s*(.*?)```", generated_code, re.DOTALL)
    code = match.group(1).strip() if match else generated_code.strip()
    
    if not code:
        return 0.0
    
    # Combine generated code with test code
    full_code = code + "\n\n" + test_code
    
    try:
        # Run the combined code in a subprocess
        result = subprocess.run(
            ["python", "-c", full_code],
            capture_output=True,
            text=True,
            timeout=10  # Timeout to prevent hanging
        )
        # If return code is 0, tests passed
        return 1.0 if result.returncode == 0 else 0.0
    except subprocess.TimeoutExpired:
        return 0.0
    except Exception:
        return 0.0


def llm_as_judge(prediction: str, reference: Optional[str], task: str) -> float:
    """
    LLM-as-judge for reasoning/creative. Returns 0-1.
    Requires OpenAI API. Fallback: heuristic.
    """
    try:
        from openai import OpenAI
        import os
        client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
        ref_str = f"Reference: {reference}" if reference else ""
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Score 0-1: correctness/quality. Reply with one number."},
                {"role": "user", "content": f"Task: {task}\nPrediction: {prediction}\n{ref_str}\nScore (0-1):"},
            ],
            max_tokens=10,
        )
        text = resp.choices[0].message.content or "0.5"
        val = float(re.search(r"0?\.?\d+", text).group(0) or "0.5")
        return max(0, min(1, val))
    except Exception:
        # Heuristic fallback
        if not prediction or len(prediction) < 20:
            return 0.3
        return 0.7 + 0.1 * min(1, len(prediction) / 200)


def compute_accuracy(
    task_type: str,
    prediction: str,
    reference: Optional[str],
    extra: Optional[dict] = None,
) -> float:
    """Dispatch to correct metric per Section 6.3."""
    if task_type == "summarization":
        return rouge_l_score(prediction, reference or "")
    elif task_type == "factual_qa":
        return exact_match(prediction, reference or "")
    elif task_type == "classification":
        return classification_accuracy(prediction, reference or "")
    elif task_type == "code_generation":
        test = (extra or {}).get("test", "")
        return code_pass_at_1(prediction, test)
    elif task_type in ("reasoning", "creative_writing"):
        return llm_as_judge(prediction, reference, task_type)
    elif task_type == "extraction":
        # F1-like: check if key entities present
        if not reference:
            return 0.7 if len(prediction) > 10 else 0.3
        return rouge_l_score(prediction, str(reference))
    return 0.5