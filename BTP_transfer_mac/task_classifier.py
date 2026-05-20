"""
Task Classifier (Section 6.1)
Lightweight classification of prompts into 7 task types.
"""

import re
from typing import Optional

from BTP_transfer_mac.config import TASK_TYPES

# Keyword-based patterns for each task type
TASK_PATTERNS = {
    "factual_qa": [
        r"\b(what is|what are|who is|who was|when did|where is|how many|how much)\b",
        r"\b(define|definition of|meaning of)\b",
        r"\b(boiling point|capital of|population of)\b",
    ],
    "code_generation": [
        r"\b(write|create|implement|function|code|program|script)\b",
        r"\b(python|java|javascript|sort|algorithm)\b",
        r"\b(debug|fix|complete)\s+(this|the)\s+code\b",
    ],
    "summarization": [
        r"\b(summarize|summary|summarise|tl;dr|briefly)\b",
        r"\b(in short|in brief|key points)\b",
    ],
    "reasoning": [
        r"\b(if .+ then|therefore|because|therefore|therefore)\b",
        r"\b(logic|reasoning|deduce|infer)\b",
        r"\b(what follows|conclude|implies)\b",
    ],
    "classification": [
        r"\b(positive or negative|sentiment|classify|category)\b",
        r"\b(is this|does this|review)\b",
    ],
    "extraction": [
        r"\b(extract|pull|find|list|identify)\s+(all|the)\b",
        r"\b(dates|names|entities|numbers)\s+from\b",
    ],
    "creative_writing": [
        r"\b(write a|compose|story|poem|essay)\b",
        r"\b(creative|imagine|describe)\b",
    ],
}


def classify_task(prompt: str) -> str:
    """
    Classify prompt into one of 7 task types using keyword matching.
    Returns task_type string.
    """
    text = prompt.lower().strip()
    scores = {t: 0 for t in TASK_TYPES}

    for task, patterns in TASK_PATTERNS.items():
        for pat in patterns:
            if re.search(pat, text, re.IGNORECASE):
                scores[task] += 1

    best = max(scores, key=scores.get)
    if scores[best] > 0:
        return best
    # Default: factual_qa for questions, creative_writing for open-ended
    if "?" in prompt:
        return "factual_qa"
    return "creative_writing"


if __name__ == "__main__":
    tests = [
        "What is the boiling point of water?",
        "Write a Python function to sort a list.",
        "Summarize the following paragraph...",
        "If A > B and B > C, what follows?",
        "Is this review positive or negative?",
    ]
    for t in tests:
        print(f"{t}: {classify_task(t)}")
