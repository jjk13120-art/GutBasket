"""Evaluation service comparing Baseline vs Optimized (and Rule-Based Fallback) on 15 questions."""

import json
import time
from pathlib import Path
from typing import Any

from config import Config
from services.ai_service import generate_chat_reply
from services.cache_service import ResponseCache


def load_evaluation_questions(data_dir: Path | None = None) -> list[dict[str, Any]]:
    base = data_dir or Config.DATA_DIR
    path = base / "evaluation_questions.json"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _is_answer_correct(reply: str, expected_keywords: list[str]) -> bool:
    lower_reply = (reply or "").lower()
    if not expected_keywords:
        return bool(lower_reply)
    matches = sum(1 for kw in expected_keywords if kw.lower() in lower_reply)
    return matches >= max(1, len(expected_keywords) // 2)


def run_evaluation(
    strategy: str = "optimized",
    data_dir: Path | None = None,
    db_path: Path | str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Run all 15 evaluation questions and record actual observed metrics."""
    questions = load_evaluation_questions(data_dir)
    eval_cache = ResponseCache(max_memory_entries=64, db_path=":memory:")
    results = []
    total_in_tokens = 0
    total_out_tokens = 0
    token_usage_available = True
    total_latency_ms = 0.0
    correct_count = 0
    ai_calls = 0
    fallback_calls = 0

    for item in questions:
        started = time.perf_counter()
        res = generate_chat_reply(
            item["question"],
            strategy=strategy,
            cache=eval_cache,
            data_dir=data_dir,
            db_path=db_path,
            api_key=api_key,
        )
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        total_latency_ms += elapsed_ms

        in_tok = res.get("input_tokens")
        out_tok = res.get("output_tokens")
        if in_tok is None or out_tok is None:
            token_usage_available = False
        else:
            total_in_tokens += int(in_tok)
            total_out_tokens += int(out_tok)

        if res.get("mode") == "ai":
            ai_calls += 1
        else:
            fallback_calls += 1

        correct = _is_answer_correct(res.get("reply", ""), item.get("expected_keywords", []))
        if correct:
            correct_count += 1

        results.append(
            {
                "id": item["id"],
                "question": item["question"],
                "mode": res.get("mode"),
                "intent": res.get("intent"),
                "fallback_reason": res.get("fallback_reason"),
                "latency_ms": elapsed_ms,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "correct": correct,
            }
        )

    n = len(questions) or 1
    return {
        "strategy": strategy,
        "total_questions": len(questions),
        "correct_answers": correct_count,
        "accuracy_percent": round((correct_count / n) * 100, 1),
        "avg_latency_ms": round(total_latency_ms / n, 2),
        "total_input_tokens": total_in_tokens if (token_usage_available and ai_calls > 0) else "unavailable (no LLM API key configured)",
        "total_output_tokens": total_out_tokens if (token_usage_available and ai_calls > 0) else "unavailable (no LLM API key configured)",
        "estimated_cost_per_1000": "unavailable (no active LLM API billing)" if ai_calls == 0 else "depends_on_provider_pricing",
        "ai_calls": ai_calls,
        "fallback_calls": fallback_calls,
        "results": results,
    }
