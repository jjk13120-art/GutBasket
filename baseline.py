"""baseline.py: naive baseline built on the assignment starter code.

Sends the WHOLE knowledge base (/kb + data/knowledge_base.json) on every call.
Plugs into services.ai_service.call_external_llm when LLM_API_KEY is configured,
or falls back safely when no API key is present.
"""

import glob
import json
import time
from pathlib import Path

from config import Config
from services.ai_service import LLMServiceError, call_external_llm
from services.fallback_service import generate_fallback_reply


def load_kb() -> str:
    text = ""
    for path in sorted(glob.glob("kb/*")):
        with open(path, encoding="utf-8") as f:
            text += f.read() + "\n"
    kb_json = Path(Config.DATA_DIR) / "knowledge_base.json"
    if kb_json.exists():
        entries = json.loads(kb_json.read_text(encoding="utf-8"))
        for entry in entries:
            text += f"\n[{entry.get('category')}] {entry.get('question')}\n{entry.get('answer')}\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""


def call_llm(system: str, user: str) -> tuple[str, int | None, int | None]:
    """Call configured LLM provider via backend adapter; returns (answer, tok_in, tok_out)."""
    res = call_external_llm(
        message=user,
        kb_entries=[{"category": "Full KB", "question": "Context", "answer": system}],
    )
    return res["reply"], res.get("input_tokens"), res.get("output_tokens")


def answer(question: str) -> dict:
    kb = load_kb()
    start = time.time()
    try:
        text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
        mode = "ai"
        fallback_reason = None
    except LLMServiceError as err:
        fb = generate_fallback_reply(question, use_cache=False)
        text = fb["reply"]
        tok_in, tok_out = None, None
        mode = "rule_based"
        fallback_reason = err.reason

    return {
        "question": question,
        "answer": text,
        "mode": mode,
        "fallback_reason": fallback_reason,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 3),
    }


if __name__ == "__main__":
    with open("eval/questions.txt", encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]
    results = [answer(q) for q in questions]
    with open("results_baseline.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
