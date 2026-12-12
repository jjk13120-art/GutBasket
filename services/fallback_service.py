"""Rule-based local chatbot fallback service (works 100% offline)."""

import re
from pathlib import Path
from typing import Any

from database.database import db_session, init_db
from services.cache_service import ResponseCache, default_cache
from services.retrieval_service import normalize_text, retrieve_relevant_knowledge
from services.store_service import get_active_offers

GREETING_WORDS = {"hi", "hello", "hey", "greetings", "good morning", "good afternoon", "good evening", "namaste"}
ORDER_ID_RE = re.compile(r"\b(DB-?\d{4,7})\b", re.IGNORECASE)
AWB_RE = re.compile(r"\b((?:AWB-\d{5,9})|(?:(?:DL|BD)\d{6,9}))\b", re.IGNORECASE)


def _lookup_order_summary(query: str, db_path: Path | str | None = None) -> dict[str, Any] | None:
    """Safely look up non-sensitive order status when user provides an Order ID or AWB."""
    order_match = ORDER_ID_RE.search(query or "")
    awb_match = AWB_RE.search(query or "")
    if not order_match and not awb_match:
        return None

    try:
        init_db(db_path)
        with db_session(db_path) as conn:
            if order_match:
                oid = order_match.group(1).upper()
                row = conn.execute(
                    """
                    SELECT order_id, product, quantity, order_status, shipping_date,
                           delivery_date, awb_number, payment_status
                    FROM orders WHERE UPPER(order_id) = ?
                    """,
                    (oid,),
                ).fetchone()
            else:
                awb = awb_match.group(1).upper()
                row = conn.execute(
                    """
                    SELECT order_id, product, quantity, order_status, shipping_date,
                           delivery_date, awb_number, payment_status
                    FROM orders WHERE UPPER(awb_number) = ?
                    """,
                    (awb,),
                ).fetchone()

            if not row:
                ref = order_match.group(1).upper() if order_match else awb_match.group(1).upper()
                return {
                    "found": False,
                    "reply": (
                        f"I could not find an order matching '{ref}' in our system. "
                        "Please double-check your Order ID (e.g. DB-10001) or AWB tracking number, "
                        "or contact our Order Support team."
                    ),
                }

            parts = [
                f"Order {row['order_id']} ({row['product']} × {row['quantity']}) is currently **{row['order_status']}**.",
                f"Payment status: {row['payment_status']}.",
            ]
            if row["awb_number"]:
                parts.append(f"AWB Tracking: {row['awb_number']}.")
            if row["shipping_date"]:
                parts.append(f"Shipped on: {row['shipping_date'][:10]}.")
            if row["delivery_date"]:
                parts.append(f"Delivered on: {row['delivery_date'][:10]}.")
            return {"found": True, "reply": " ".join(parts)}
    except Exception:
        return None


def generate_fallback_reply(
    message: str,
    cache: ResponseCache | None = None,
    data_dir: Path | None = None,
    db_path: Path | str | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Generate a deterministic rule-based response using KB retrieval and SQLite."""
    raw = (message or "").strip()
    if not raw:
        return {
            "reply": "Please type a question about Daily Brew coffee, shipping, offers, or your Order ID.",
            "mode": "rule_based",
            "intent": "empty_input",
            "cached": False,
            "sources": [],
        }

    # 1. Check explicit Order ID / AWB lookup (never cached, always live from SQLite)
    order_lookup = _lookup_order_summary(raw, db_path=db_path)
    if order_lookup is not None:
        return {
            "reply": order_lookup["reply"],
            "mode": "rule_based",
            "intent": "order_lookup",
            "cached": False,
            "sources": ["sqlite:orders"],
        }

    norm = normalize_text(raw)
    active_cache = cache or default_cache

    # 2. Check cache
    if use_cache:
        cached = active_cache.get(norm, mode_scope="rule_based")
        if cached:
            return {
                "reply": cached["response"],
                "mode": "rule_based",
                "intent": cached.get("intent") or "cached",
                "cached": True,
                "sources": ["cache"],
            }

    # 3. Greeting check
    if norm in GREETING_WORDS or any(norm.startswith(g + " ") and len(norm.split()) <= 4 for g in GREETING_WORDS):
        reply = (
            "Hello! Welcome to Daily Brew. I'm Brew Buddy (Rule-Based Mode). "
            "Ask me about our coffee blends, brewing guides, shipping, active promo codes, "
            "returns, or share an Order ID like DB-10001 to check order status."
        )
        return {
            "reply": reply,
            "mode": "rule_based",
            "intent": "greeting",
            "cached": False,
            "sources": ["predefined:greeting"],
        }

    # 4. Knowledge base retrieval
    retrieval = retrieve_relevant_knowledge(raw, top_k=3, min_score=1.2, data_dir=data_dir)
    entries = retrieval["entries"]
    intent = retrieval["intent"]

    if entries:
        primary = entries[0]
        reply = primary["answer"]

        # Enrich active discount queries with live date-filtered offers
        if intent == "active_discounts":
            offers = get_active_offers(data_dir=data_dir)
            if offers:
                offer = offers[0]
                reply = (
                    f"{offer['title']}: {offer['description']} "
                    f"(Valid {offer['start_date']} to {offer['expiry_date']})."
                )

        if use_cache:
            active_cache.set(norm, reply, mode="rule_based", intent=intent, mode_scope="rule_based")

        return {
            "reply": reply,
            "mode": "rule_based",
            "intent": intent,
            "cached": False,
            "sources": [e["id"] for e in entries],
        }

    # 5. Honest unknown-question fallback (never fabricates facts)
    unknown_reply = (
        "I don't have verified information on that specific topic in my local knowledge base. "
        "I can help with Daily Brew coffee products, brewing tips, shipping & delivery timelines, "
        "returns & refunds, payment methods, active offers, or checking an Order ID (e.g. DB-10001)."
    )
    return {
        "reply": unknown_reply,
        "mode": "rule_based",
        "intent": "unknown",
        "cached": False,
        "sources": [],
    }
