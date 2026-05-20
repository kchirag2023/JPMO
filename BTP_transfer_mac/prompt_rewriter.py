"""
Prompt Rewriter (Section 6.2)
Transforms prompts at three aggressiveness levels for energy-efficient inference.
"""

import re
from typing import Optional

# Level 1: Remove filler words and politeness markers
FILLER_PATTERNS = [
    r"\b(please|kindly|could you|could you please|would you|would you mind|i would like|i want to|i need to|i was wondering|i'm wondering)\b",
    r"\b(thanks|thank you|thanks in advance|appreciate it)\b",
    r"\b(if possible|if you could|when you have time)\b",
    r"\b(just|simply|basically|actually|really)\b",
]

# Level 2: Format specifications by task type
FORMAT_SPECS = {
    "factual_qa": "Respond with one short sentence only.",
    "code_generation": "Output code only. No explanations.",
    "summarization": "Summarize in 3 bullet points or less.",
    "reasoning": "Respond in 2-3 sentences.",
    "classification": "Answer with one word: positive or negative.",
    "extraction": "List extracted items, one per line.",
    "creative_writing": "Keep response under 100 words.",
}


def rewrite_prompt(raw_prompt: str, level: int, task_type: Optional[str] = None) -> str:
    """
    Rewrite prompt at specified level.
    Level 0: raw (no change)
    Level 1: mild - remove filler, add length constraint
    Level 2: moderate - imperative form, format specs
    Level 3: aggressive - minimal semantic core, max constraints
    """
    if level == 0:
        return raw_prompt.strip()

    text = raw_prompt.strip()

    if level >= 1:
        # Remove filler words
        for pat in FILLER_PATTERNS:
            text = re.sub(pat, "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s+", " ", text).strip()
        # Add length constraint
        if not text.endswith(".") and not text.endswith("?"):
            text += "."
        text += " (Keep response concise.)"

    if level >= 2:
        # Convert to imperative where possible
        text = re.sub(r"^(can you|could you|would you)\s+", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^(what is|what are|who is|who are)\s+", "State: ", text, flags=re.IGNORECASE)
        text = re.sub(r"^(how do|how does|how can)\s+", "Explain briefly: ", text, flags=re.IGNORECASE)
        text = re.sub(r"\s+", " ", text).strip()
        # Add format spec if task type known
        if task_type and task_type in FORMAT_SPECS:
            text += f" {FORMAT_SPECS[task_type]}"

    if level >= 3:
        # Extract minimal semantic core
        text = re.sub(r"\(Keep response concise\.\)", "", text)
        text = re.sub(r"\(.*?\)", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        # Add max constraints
        text += " Max 50 words. Output only."

    return text.strip()


def get_level_name(level: int) -> str:
    """Return human-readable level name."""
    names = {0: "raw", 1: "mild", 2: "moderate", 3: "aggressive"}
    return names.get(level, "unknown")


if __name__ == "__main__":
    examples = [
        "Could you please tell me what is the boiling point of water?",
        "Write a Python function to sort a list.",
        "Summarize the following paragraph in a few sentences...",
    ]
    for ex in examples:
        print(f"Raw: {ex}")
        for lvl in [1, 2, 3]:
            print(f"  Level {lvl}: {rewrite_prompt(ex, lvl)}")
        print()
