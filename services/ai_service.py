"""Hybrid AI service: modular external LLM API with automatic rule-based fallback."""

import time
from pathlib import Path
from typing import Any

import requests

from config import Config
from services.cache_service import ResponseCache, default_cache
from services.fallback_service import ORDER_ID_RE, AWB_RE, generate_fallback_reply
from services.retrieval_service import (
    load_knowledge_base,
    normalize_text,
    retrieve_relevant_knowledge,
)


class LLMServiceError(Exception):
    """Classified error from external LLM API."""

    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def _classify_http_error(status_code: int, body_text: str) -> str:
    lower = (body_text or "").lower()
    if status_code in (401, 403):
        return "invalid_api_key"
    if status_code == 402:
        return "quota_exceeded"
    if status_code == 429:
        if "quota" in lower or "insufficient_quota" in lower or "billing" in lower:
            return "quota_exceeded"
        return "rate_limited"
    if status_code >= 500:
        return "provider_unavailable"
    return "api_error"


def _build_system_prompt(kb_entries: list[dict[str, Any]]) -> str:
    context_lines = []
    for entry in kb_entries:
        context_lines.append(f"[{entry['category']}] Q: {entry['question']}\nA: {entry['answer']}")
    context_block = "\n\n".join(context_lines)
    return (
        "You are Brew Buddy, the helpful customer support assistant for Daily Brew, a specialty coffee brand. "
        "Answer concisely and accurately using ONLY the verified knowledge base context below. "
        "Do not invent prices, policies, delivery dates, or order statuses. "
        "If the answer is not in the context, politely say so and suggest contacting Daily Brew Support.\n\n"
        f"VERIFIED KNOWLEDGE BASE:\n{context_block}"
    )


def call_external_llm(
    message: str,
    kb_entries: list[dict[str, Any]],
    history: list[dict[str, str]] | None = None,
    api_key: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Call the configured external LLM provider via REST API."""
    key = (api_key if api_key is not None else Config.LLM_API_KEY).strip()
    if not key:
        raise LLMServiceError("missing_api_key", "LLM_API_KEY is not configured.")

    prov = (provider or Config.LLM_PROVIDER or "openai").strip().lower()
    mdl = (model or Config.LLM_MODEL or "gpt-4o-mini").strip()
    tout = float(timeout if timeout is not None else Config.LLM_TIMEOUT_SECONDS)
    system_prompt = _build_system_prompt(kb_entries)

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for turn in (history or [])[-6:]:
        role = turn.get("role")
        content = turn.get("content")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": str(content)})
    messages.append({"role": "user", "content": message})

    try:
        if prov == "gemini":
            endpoint = (
                base_url
                or Config.LLM_API_BASE_URL
                or f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent"
            )
            payload = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [
                    {
                        "role": "model" if m["role"] == "assistant" else "user",
                        "parts": [{"text": m["content"]}],
                    }
                    for m in messages
                    if m["role"] != "system"
                ],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 350},
            }
            resp = requests.post(
                endpoint,
                params={"key": key},
                json=payload,
                timeout=tout,
            )
            if resp.status_code >= 400:
                raise LLMServiceError(_classify_http_error(resp.status_code, resp.text), resp.text[:300])
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMServiceError("provider_unavailable", "No candidates returned by Gemini API.")
            parts = candidates[0].get("content", {}).get("parts") or []
            reply_text = "".join(p.get("text", "") for p in parts).strip()
            usage = data.get("usageMetadata") or {}
            return {
                "reply": reply_text,
                "input_tokens": usage.get("promptTokenCount"),
                "output_tokens": usage.get("candidatesTokenCount"),
                "provider": prov,
                "model": mdl,
            }

        if prov == "anthropic":
            endpoint = base_url or Config.LLM_API_BASE_URL or "https://api.anthropic.com/v1/messages"
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            payload = {
                "model": mdl,
                "max_tokens": 350,
                "temperature": 0.2,
                "system": system_prompt,
                "messages": [m for m in messages if m["role"] != "system"],
            }
            resp = requests.post(endpoint, headers=headers, json=payload, timeout=tout)
            if resp.status_code >= 400:
                raise LLMServiceError(_classify_http_error(resp.status_code, resp.text), resp.text[:300])
            data = resp.json()
            content_blocks = data.get("content") or []
            reply_text = "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text").strip()
            usage = data.get("usage") or {}
            return {
                "reply": reply_text,
                "input_tokens": usage.get("input_tokens"),
                "output_tokens": usage.get("output_tokens"),
                "provider": prov,
                "model": mdl,
            }

        # Default: OpenAI or OpenAI-compatible endpoint
        endpoint = base_url or Config.LLM_API_BASE_URL or "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": mdl,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 350,
        }
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=tout)
        if resp.status_code >= 400:
            raise LLMServiceError(_classify_http_error(resp.status_code, resp.text), resp.text[:300])
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMServiceError("provider_unavailable", "No choices returned by LLM API.")
        reply_text = (choices[0].get("message", {}).get("content") or "").strip()
        usage = data.get("usage") or {}
        return {
            "reply": reply_text,
            "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens"),
            "provider": prov,
            "model": mdl,
        }

    except LLMServiceError:
        raise
    except requests.Timeout as exc:
        raise LLMServiceError("timeout", f"LLM API request timed out after {tout}s.") from exc
    except requests.ConnectionError as exc:
        raise LLMServiceError("network_error", "Network connection to LLM API failed.") from exc
    except requests.RequestException as exc:
        raise LLMServiceError("network_error", f"LLM request error: {exc}") from exc
    except Exception as exc:
        raise LLMServiceError("provider_unavailable", f"Unexpected LLM error: {exc}") from exc


def generate_chat_reply(
    message: str,
    history: list[dict[str, str]] | None = None,
    strategy: str = "optimized",
    cache: ResponseCache | None = None,
    data_dir: Path | None = None,
    db_path: Path | str | None = None,
    api_key: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """
    Main hybrid chat entrypoint.
    - Never sends private customer order lookups to external LLM APIs.
    - Supports 'optimized' (retrieval + deterministic skip + cache + fallback) and 'baseline' (full KB).
    - Automatically switches to rule-based fallback on any API error or missing key.
    """
    started = time.perf_counter()
    raw = (message or "").strip()
    if not raw:
        return {
            "reply": "Please enter a message to chat with Brew Buddy.",
            "mode": "rule_based",
            "fallback_reason": None,
            "intent": "empty_input",
            "cached": False,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 0.0,
        }

    # Security rule: never send customer order lookups to external LLM APIs
    if ORDER_ID_RE.search(raw) or AWB_RE.search(raw):
        fb = generate_fallback_reply(raw, cache=cache, data_dir=data_dir, db_path=db_path, use_cache=False)
        fb["fallback_reason"] = None
        fb["input_tokens"] = 0
        fb["output_tokens"] = 0
        fb["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return fb

    norm = normalize_text(raw)
    active_cache = cache or default_cache

    if strategy == "optimized":
        # Check cache first
        cached = active_cache.get(norm, mode_scope="ai_optimized")
        if cached:
            return {
                "reply": cached["response"],
                "mode": cached["mode"],
                "fallback_reason": None,
                "intent": cached.get("intent") or "cached",
                "cached": True,
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }

        retrieval = retrieve_relevant_knowledge(raw, top_k=3, min_score=1.2, data_dir=data_dir)
        entries = retrieval["entries"]
        intent = retrieval["intent"]

        # Skip LLM call for high-confidence deterministic KB entries
        if entries and entries[0].get("deterministic") and retrieval["top_score"] >= 3.0:
            fb = generate_fallback_reply(raw, cache=active_cache, data_dir=data_dir, db_path=db_path, use_cache=True)
            fb["fallback_reason"] = None
            fb["skipped_llm"] = True
            fb["input_tokens"] = 0
            fb["output_tokens"] = 0
            fb["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
            return fb

        kb_context = entries if entries else load_knowledge_base(data_dir)[:4]
    else:
        # Baseline: send entire knowledge base to LLM
        kb_context = load_knowledge_base(data_dir)
        intent = "baseline_full_kb"

    # Attempt external LLM API (with single short retry ONLY on transient rate_limited)
    last_reason = None
    for attempt in range(2):
        try:
            llm_res = call_external_llm(
                raw,
                kb_entries=kb_context,
                history=history,
                api_key=api_key,
                provider=provider,
                model=model,
                base_url=base_url,
                timeout=timeout,
            )
            if strategy == "optimized" and llm_res.get("reply"):
                active_cache.set(norm, llm_res["reply"], mode="ai", intent=intent, mode_scope="ai_optimized")

            return {
                "reply": llm_res["reply"],
                "mode": "ai",
                "fallback_reason": None,
                "intent": intent,
                "cached": False,
                "input_tokens": llm_res.get("input_tokens"),
                "output_tokens": llm_res.get("output_tokens"),
                "provider": llm_res.get("provider"),
                "model": llm_res.get("model"),
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        except LLMServiceError as err:
            last_reason = err.reason
            if err.reason == "rate_limited" and attempt == 0:
                time.sleep(0.4)
                continue
            break

    # Automatic fallback to local rule-based chatbot
    fb = generate_fallback_reply(
        raw,
        cache=active_cache,
        data_dir=data_dir,
        db_path=db_path,
        use_cache=(strategy == "optimized"),
    )
    fb["fallback_reason"] = last_reason
    fb["input_tokens"] = 0
    fb["output_tokens"] = 0
    fb["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return fb
