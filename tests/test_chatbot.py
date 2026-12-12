"""Tests for Part B AI mode, Baseline vs Optimized, and 15-question evaluation."""

from unittest.mock import patch

from services.ai_service import generate_chat_reply
from services.cache_service import ResponseCache
from services.evaluation_service import load_evaluation_questions, run_evaluation


def test_evaluation_questions_count():
    questions = load_evaluation_questions()
    assert len(questions) == 15


@patch("services.ai_service.requests.post")
def test_valid_llm_api_response_and_optimized_skip(mock_post, app_instance):
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {
        "choices": [{"message": {"content": "Store coffee in an airtight container away from sunlight."}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 18},
    }

    db_path = app_instance.config["DB_PATH"]
    cache = ResponseCache(db_path=db_path)
    cache.clear()

    # Non-deterministic question calls LLM in AI mode
    res_ai = generate_chat_reply(
        "How should I store my coffee beans?",
        strategy="optimized",
        cache=cache,
        db_path=db_path,
        api_key="sk-valid-mock",
    )
    assert res_ai["mode"] == "ai"
    assert res_ai["input_tokens"] == 120
    assert res_ai["output_tokens"] == 18

    # Deterministic question skips LLM call in optimized mode (0 tokens)
    mock_post.reset_mock()
    res_det = generate_chat_reply(
        "What payment methods does Daily Brew accept?",
        strategy="optimized",
        cache=cache,
        db_path=db_path,
        api_key="sk-valid-mock",
    )
    assert res_det["skipped_llm"] is True
    assert res_det["input_tokens"] == 0
    assert mock_post.call_count == 0


def test_chat_endpoints_and_evaluation(client):
    assert client.get("/chatbot").status_code == 200
    status_res = client.get("/api/chat/status")
    assert status_res.status_code == 200
    assert status_res.get_json()["mode"] == "rule_based"

    chat_res = client.post("/api/chat", json={"message": "What coffee products do you sell?"})
    assert chat_res.status_code == 200
    assert "Arabica Reserve" in chat_res.get_json()["reply"]

    empty_res = client.post("/api/chat", json={"message": "   "})
    assert empty_res.status_code == 400

    eval_report = run_evaluation(strategy="optimized", db_path=client.application.config["DB_PATH"], api_key="")
    assert eval_report["total_questions"] == 15
    assert eval_report["correct_answers"] >= 13
