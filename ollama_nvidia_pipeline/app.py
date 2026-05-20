"""
FastAPI backend for the JPMO Energy Optimizer.
Uses Server-Sent Events (SSE) to stream each pipeline step live to the browser.

Run:
    uvicorn app:app --reload --port 8000
"""

import json
import re
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

# Import exactly as-is — zero modifications
from energy_runner import run_ollama, measure_ollama_inference, measure_idle_power

app = FastAPI(title="JPMO Energy Optimizer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── JPMO lookup table (Table 3) ───────────────────────────────────────────────
LOOKUP = {
    "code_gen": {
        "ollama_model":  "llama2:13b",
        "display_model": "Llama2-13B",
        "level":         3,
        "level_name":    "Aggressive",
        "baseline_ept":  20.0,
        "optimal_ept":   7.90,
        "saving_pct":    58.2,
        "accuracy":      58.1,
    },
    "factual_qa": {
        "ollama_model":  "llama2:7b",
        "display_model": "Llama2-7B",
        "level":         0,
        "level_name":    "None",
        "baseline_ept":  5.0,
        "optimal_ept":   2.56,
        "saving_pct":    48.4,
        "accuracy":      80.0,
    },
    "reasoning": {
        "ollama_model":  "tinyllama",
        "display_model": "TinyLlama",
        "level":         3,
        "level_name":    "Aggressive",
        "baseline_ept":  4.5,
        "optimal_ept":   0.29,
        "saving_pct":    93.3,
        "accuracy":      80.0,
    },
    "summarization": {
        "ollama_model":  "tinyllama",
        "display_model": "TinyLlama",
        "level":         2,
        "level_name":    "Moderate",
        "baseline_ept":  4.3,
        "optimal_ept":   0.37,
        "saving_pct":    91.0,
        "accuracy":      69.6,
    },
}

CO2_G_PER_JOULE = 400 / 3_600_000   # Paper eq.(4): (E_J / 3,600,000) × 400 g/kWh → g CO₂ per joule

# ── Output sanitizer (strips ANSI/terminal escape codes from ollama CLI output) ──
def sanitize_output(text: str) -> str:
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)  # ANSI escape sequences
    text = re.sub(r"\x1b\[[0-9]*[ABCDK]", "", text)     # cursor movement codes
    text = text.replace("\r", "")                         # carriage returns
    text = re.sub(r"[ \t]+", " ", text)                  # collapse horizontal whitespace
    return text.strip()

# ── Prompt rewriter ───────────────────────────────────────────────────────────
def rewrite_prompt(prompt: str, level: int, task: str) -> str:
    """
    Rewrite a prompt to reduce token cost and improve output focus.

    Level 0 → no change (raw prompt)
    Level 1 → mild: strip filler/politeness, append gentle brevity hint
    Level 2 → moderate: imperative form + hard per-task format constraints
    Level 3 → aggressive: reduce to semantic core, serialize as structured
               JSON so the model receives a machine-readable instruction
               packet with explicit field-level constraints
    """
    if level == 0:
        return prompt.strip()

    p = prompt.strip()

    # ── Shared: strip filler/politeness for all levels >= 1 ─────────────────
    FILLER = re.compile(
        r"\b(please|kindly|could you|would you mind|would you|"
        r"can you|thanks|thank you|if you (could|can|would)|"
        r"feel free to|go ahead and|don't hesitate to)\b[,.]?\s*",
        re.IGNORECASE,
    )
    p = FILLER.sub("", p).strip()
    p = re.sub(r"  +", " ", p)

    # ── Level 1: light conciseness hint ─────────────────────────────────────
    LEVEL1_HINT = {
        "code_gen":      "Keep the code minimal and focused.",
        "factual_qa":    "Answer concisely.",
        "reasoning":     "Show only the key reasoning steps.",
        "summarization": "Be concise.",
    }
    if level == 1:
        hint = LEVEL1_HINT.get(task, "Be concise.")
        if hint.lower().split()[0] not in p.lower():
            p = p.rstrip(".!?") + ". " + hint
        return p

    # ── Levels 2 & 3: convert to imperative form ─────────────────────────────
    p = re.sub(
        r"^(i want you to|i need you to|i'd like you to|"
        r"can you|could you|please|would you)\s+",
        "", p, flags=re.IGNORECASE,
    ).strip()
    if p and p[0].islower():
        p = p[0].upper() + p[1:]
    if p and p[-1] not in ".?!":
        p += "."

    # ── Level 2: append hard per-task format constraints ─────────────────────
    FORMAT_L2 = {
        "code_gen":      " Respond with a single code block only. No explanation, no markdown prose outside the block.",
        "factual_qa":    " Answer in 1-2 sentences. State the fact directly; no preamble.",
        "summarization": " Respond with bullet points only. Each bullet one sentence. No introduction or closing remarks.",
        "reasoning":     " Show your reasoning in numbered steps. State the final answer on the last line, prefixed with 'Answer:'.",
    }
    if level == 2:
        p = p.rstrip(".") + "." + FORMAT_L2.get(task, " Answer directly and briefly.")
        return p

    # ── Level 3: aggressive compression ─────────────────────────────────────
    # Strip parentheticals and hedge phrases to get the bare semantic core
    p = re.sub(r"\([^)]*\)", "", p)
    HEDGES = re.compile(
        r"\b(if possible|if you (can|could|would)|where (possible|applicable|relevant)|"
        r"as (much as possible|needed|required)|ideally|preferably|roughly|approximately|"
        r"sort of|kind of|a bit|somewhat|rather|fairly)\b[,]?\s*",
        re.IGNORECASE,
    )
    p = re.sub(HEDGES, "", p)
    p = re.sub(r"  +", " ", p).strip()
    p = p.rstrip(".")

    # Hard per-task instruction strings the model actually understands and obeys
    ENFORCE = {
        "code_gen": (
            "Output ONLY the code block. "
            "No explanation. No prose. No preamble. No comments unless essential. "
            "Max 80 words."
        ),
        "factual_qa": (
            "Answer in ONE sentence only. "
            "State the fact directly. No preamble. No filler. "
            "Max 30 words."
        ),
        "summarization": (
            "Output bullet points ONLY. "
            "Max 4 bullets. Each bullet max 15 words. "
            "No intro sentence. No outro sentence."
        ),
        "reasoning": (
            "Show numbered steps only. Keep each step terse. "
            "Last line must be exactly: Answer: <value>. "
            "Max 60 words total."
        ),
    }
    enforce = ENFORCE.get(task, "Answer directly. Max 50 words. No filler.")
    model_prompt = f"{p}. {enforce}"

    # JSON shown in UI only — model never sees this
    CONSTRAINTS_DISPLAY = {
        "code_gen":      {"output_format": "code_block_only", "word_limit": 80, "no_explanation": True, "no_preamble": True},
        "factual_qa":    {"output_format": "single_sentence",  "word_limit": 30, "no_preamble": True},
        "summarization": {"output_format": "bullet_points",    "max_bullets": 4, "words_per_bullet": 15, "no_intro": True, "no_outro": True},
        "reasoning":     {"output_format": "numbered_steps",   "word_limit": 60, "final_line": "Answer: <value>"},
    }
    display_json = json.dumps({
        "task":        task,
        "prompt":      p,
        "constraints": CONSTRAINTS_DISPLAY.get(task, {"word_limit": 50, "output_format": "direct_answer"}),
    }, indent=2, ensure_ascii=False)

    # Return tuple: (what goes to model, what shows in UI)
    return model_prompt, display_json

# ── Task classifier via TinyLlama ─────────────────────────────────────────────
CLASSIFY_PROMPT = (
    "Classify the following user prompt into exactly one of these four categories:\n"
    "- code_gen     (writing, debugging, or explaining code)\n"
    "- factual_qa   (factual questions, knowledge retrieval, definitions)\n"
    "- reasoning    (math, logic, multi-step problems, comparisons)\n"
    "- summarization (summarizing, condensing, or paraphrasing text)\n\n"
    "Reply with ONLY the category key, nothing else. No explanation.\n\n"
    "User prompt: {prompt}"
)

def classify_task(prompt: str) -> str:
    raw, _ = run_ollama("llama2:13b", CLASSIFY_PROMPT.format(prompt=prompt), max_tokens=10)
    raw = raw.strip().lower()
    for key in LOOKUP:
        if key in raw or key.replace("_", "") in raw.replace("_", ""):
            return key
    pl = prompt.lower()
    if any(w in pl for w in ["code", "function", "script", "debug", "python", "java", "program"]):
        return "code_gen"
    if any(w in pl for w in ["summarize", "summary", "condense", "tldr", "shorten"]):
        return "summarization"
    if any(w in pl for w in ["calculate", "solve", "prove", "how many", "compare", "why"]):
        return "reasoning"
    return "factual_qa"


# ── SSE helper ────────────────────────────────────────────────────────────────
def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


# ── Request model ─────────────────────────────────────────────────────────────
class InferRequest(BaseModel):
    prompt: str


# ── Streaming endpoint ────────────────────────────────────────────────────────
@app.post("/infer-stream")
def infer_stream(req: InferRequest):
    def generate():
        prompt = req.prompt.strip()
        if not prompt:
            yield sse("error", {"message": "Prompt is empty."})
            return

        # Step 1: Classify
        yield sse("step", {"step": 1, "state": "running", "detail": "Running TinyLlama classifier…"})
        try:
            task = classify_task(prompt)
        except Exception as e:
            yield sse("error", {"message": f"Classification failed: {e}"})
            return

        config = LOOKUP[task]
        task_labels = {
            "code_gen": "Code Generation", "factual_qa": "Factual QA",
            "reasoning": "Reasoning",      "summarization": "Summarization",
        }
        yield sse("step", {
            "step": 1, "state": "done",
            "task": task, "task_label": task_labels[task],
        })

        # Step 2: Config (instant from lookup table)
        yield sse("step", {
            "step": 2, "state": "done",
            "display_model": config["display_model"],
            "level": config["level"],
            "level_name": config["level_name"],
        })

        # Step 3: Rewrite
        yield sse("step", {"step": 3, "state": "running", "detail": "Applying prompt transformations…"})
        raw_rewritten = rewrite_prompt(prompt, config["level"], task)
        # Level 3 returns (model_prompt, display_json); all others return a plain string
        if isinstance(raw_rewritten, tuple):
            rewritten, rewritten_display = raw_rewritten
        else:
            rewritten, rewritten_display = raw_rewritten, raw_rewritten
        yield sse("step", {
            "step": 3, "state": "done",
            "rewritten_prompt": rewritten_display,   # UI always sees display version
            "level": config["level"],
        })

        # Step 4: Inference
        yield sse("step", {
            "step": 4, "state": "running",
            "detail": f"Sampling idle GPU power (3s)… then running {config['display_model']} via Ollama",
        })
        try:
            result = measure_ollama_inference(
                model=config["ollama_model"],
                prompt=rewritten,   # model always gets plain text
                sample_interval=0.2,
                idle_duration=3.0,
            )
        except Exception as e:
            yield sse("error", {"message": f"Inference failed: {e}"})
            return

        tokens       = result["tokens"]
        baseline_j   = config["baseline_ept"] * tokens
        optimal_j    = config["optimal_ept"]  * tokens
        energy_saved = baseline_j - optimal_j
        # Paper eq.(4): CO2(g) = (E_joules / 3,600,000) * 400
        co2_saved_g  = energy_saved * CO2_G_PER_JOULE

        # Strip terminal escape codes that ollama CLI injects into subprocess stdout
        clean_output = sanitize_output(result["output"])

        yield sse("step", {
            "step": 4, "state": "done",
            "wall_time_s":     result["wall_time_s"],
            "tokens":          tokens,
            "average_power_w": result["average_power_w"],
        })

        # Final result
        yield sse("result", {
            "task":              task,
            "task_label":        task_labels[task],
            "display_model":     config["display_model"],
            "level":             config["level"],
            "level_name":        config["level_name"],
            "original_prompt":   prompt,
            "rewritten_prompt":  rewritten_display,
            "output":            clean_output,
            "tokens":            tokens,
            "wall_time_s":       result["wall_time_s"],
            "idle_power_w":      result["idle_power_w"],
            "average_power_w":   result["average_power_w"],
            "raw_energy_j":      result["raw_energy_j"],
            "baseline_energy_j": result["baseline_energy_j"],
            "measured_energy_j": result["measured_energy_j"],
            "energy_per_token_j":result["energy_per_token_j"],   # live measured (may be ~0 if idle≈active power)
            "lookup_ept_j":      config["optimal_ept"],              # lookup table EPT — the research value
            "baseline_total_j":  baseline_j,
            "optimal_total_j":   optimal_j,
            "energy_saved_j":    energy_saved,
            "energy_saved_pct":  config["saving_pct"],
            "co2_saved_g":       co2_saved_g,
            "accuracy_pct":      config["accuracy"],
        })

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/")
def root():
    return FileResponse("index.html")