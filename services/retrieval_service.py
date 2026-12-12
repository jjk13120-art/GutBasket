"""Input normalization, intent detection, and knowledge base retrieval service."""

import json
import re
from pathlib import Path
from typing import Any

from config import Config

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "to", "of", "and",
    "or", "in", "on", "for", "with", "my", "me", "i", "you", "your", "we",
    "do", "does", "did", "can", "could", "would", "should", "what", "when",
    "where", "who", "how", "why", "which", "this", "that", "it", "there", "please",
    "tell", "about", "any", "have", "has", "if",
}


def normalize_text(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace."""
    cleaned = re.sub(r"[^a-z0-9\s\-:]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def tokenize(text: str) -> list[str]:
    norm = normalize_text(text)
    return [tok for tok in norm.split() if tok and tok not in STOPWORDS]


def load_knowledge_base(data_dir: Path | None = None) -> list[dict[str, Any]]:
    base = data_dir or Config.DATA_DIR
    kb_path = base / "knowledge_base.json"
    if not kb_path.exists():
        return []
    with kb_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def score_entry(query_norm: str, query_tokens: set[str], entry: dict[str, Any]) -> float:
    """Compute a deterministic relevance score between query and KB entry."""
    score = 0.0

    # Exact or substring keyword matches
    for kw in entry.get("keywords", []):
        kw_norm = normalize_text(kw)
        if not kw_norm:
            continue
        if kw_norm in query_norm:
            score += 3.0 if " " in kw_norm else 2.2
        else:
            kw_tokens = {t for t in kw_norm.split() if t not in STOPWORDS}
            overlap = len(kw_tokens & query_tokens)
            if overlap:
                score += overlap * 1.2

    # Question text token overlap
    q_tokens = set(tokenize(entry.get("question", "")))
    if q_tokens and query_tokens:
        overlap = len(q_tokens & query_tokens)
        score += (overlap / max(len(q_tokens), 1)) * 2.5

    # Category match boost
    cat_tokens = set(tokenize(entry.get("category", "")))
    if cat_tokens & query_tokens:
        score += 1.0

    return round(score, 3)


def retrieve_relevant_knowledge(
    query: str,
    top_k: int = 3,
    min_score: float = 1.2,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Detect best intent and return top-K relevant KB entries."""
    kb = load_knowledge_base(data_dir)
    query_norm = normalize_text(query)
    query_tokens = set(tokenize(query))

    if not query_norm:
        return {"intent": "unknown", "top_score": 0.0, "entries": []}

    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in kb:
        s = score_entry(query_norm, query_tokens, entry)
        if s >= min_score:
            scored.append((s, entry))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_entries = [item[1] for item in scored[:top_k]]
    top_score = scored[0][0] if scored else 0.0
    intent = top_entries[0].get("intent", "general") if top_entries else "unknown"

    return {
        "intent": intent,
        "top_score": top_score,
        "entries": top_entries,
    }
