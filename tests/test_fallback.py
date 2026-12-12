"""Tests for Part B Fallback: error classification, retrieval, caching, and SQLite order lookup."""

from unittest.mock import patch
import requests

from services.ai_service import generate_chat_reply
from services.cache_service import ResponseCache
from services.fallback_service import generate_fallback_reply
from services.retrieval_service import retrieve_relevant_knowledge


def test_missing_api_key_triggers_fallback(app_instance):
    cache = ResponseCache(db_path=app_instance.config["DB_PATH"])
    cache.clear()
    res = generate_chat_reply(
        "How should I store my coffee beans?",
        strategy="baseline",
        cache=cache,
        db_path=app_instance.config["DB_PATH"],
        api_key="",
    )
    assert res["mode"] == "rule_based"
    assert res["fallback_reason"] == "missing_api_key"
    assert "airtight" in res["reply"].lower()


@patch("services.ai_service.requests.post")
def test_api_error_classifications_trigger_fallback(mock_post, app_instance):
    db_path = app_instance.config["DB_PATH"]
    cases = [
        (401, '{"error": "invalid key"}', "invalid_api_key"),
        (429, '{"error": {"code": "insufficient_quota"}}', "quota_exceeded"),
        (429, '{"error": {"message": "rate limit reached"}}', "rate_limited"),
        (503, "Service Unavailable", "provider_unavailable"),
    ]
    for status_code, body, expected_reason in cases:
        mock_post.return_value.status_code = status_code
        mock_post.return_value.text = body
        cache = ResponseCache(db_path=":memory:")
        res = generate_chat_reply(
            "How should I brew a pour-over?",
            strategy="baseline",
            cache=cache,
            db_path=db_path,
            api_key="sk-test-key",
        )
        assert res["mode"] == "rule_based"
        assert res["fallback_reason"] == expected_reason


@patch("services.ai_service.requests.post")
def test_network_and_timeout_trigger_fallback(mock_post, app_instance):
    db_path = app_instance.config["DB_PATH"]

    mock_post.side_effect = requests.Timeout("timed out")
    res_timeout = generate_chat_reply(
        "How should I brew a pour-over?",
        strategy="baseline",
        cache=ResponseCache(db_path=":memory:"),
        db_path=db_path,
        api_key="sk-test-key",
    )
    assert res_timeout["mode"] == "rule_based"
    assert res_timeout["fallback_reason"] == "timeout"

    mock_post.side_effect = requests.ConnectionError("offline")
    res_net = generate_chat_reply(
        "How should I brew a pour-over?",
        strategy="baseline",
        cache=ResponseCache(db_path=":memory:"),
        db_path=db_path,
        api_key="sk-test-key",
    )
    assert res_net["mode"] == "rule_based"
    assert res_net["fallback_reason"] == "network_error"


def test_retrieval_and_unknown_question_and_caching(app_instance):
    db_path = app_instance.config["DB_PATH"]
    cache = ResponseCache(db_path=db_path)
    cache.clear()

    ret = retrieve_relevant_knowledge("What payment methods do you accept?")
    assert ret["intent"] == "payment_methods"
    assert len(ret["entries"]) >= 1

    first = generate_fallback_reply("What payment methods do you accept?", cache=cache, db_path=db_path)
    second = generate_fallback_reply("What payment methods do you accept?", cache=cache, db_path=db_path)
    assert first["cached"] is False
    assert second["cached"] is True
    assert "UPI" in second["reply"]

    unknown = generate_fallback_reply("Who won the 1998 chess championship?", cache=cache, db_path=db_path)
    assert unknown["intent"] == "unknown"
    assert "don't have verified information" in unknown["reply"].lower()


def test_order_lookup_via_fallback_hides_pii(app_instance):
    db_path = app_instance.config["DB_PATH"]
    res = generate_fallback_reply("Check order DB-10001", db_path=db_path)
    assert res["intent"] == "order_lookup"
    assert "DB-10001" in res["reply"]
    assert "@example.test" not in res["reply"]
