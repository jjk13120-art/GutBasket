"""Brew Buddy hybrid AI assistant routes."""

from flask import Blueprint, current_app, jsonify, render_template, request

from config import Config
from services.ai_service import generate_chat_reply
from services.cache_service import default_cache
from services.evaluation_service import run_evaluation

chat_bp = Blueprint("chat", __name__)


@chat_bp.route("/chatbot")
def chatbot_page():
    api_configured = bool(current_app.config.get("LLM_API_KEY") or Config.LLM_API_KEY)
    return render_template(
        "chatbot.html",
        api_configured=api_configured,
        provider=Config.LLM_PROVIDER,
        model=Config.LLM_MODEL,
    )


@chat_bp.route("/api/chat/status")
def api_chat_status():
    api_key = current_app.config.get("LLM_API_KEY")
    if api_key is None:
        api_key = Config.LLM_API_KEY
    return jsonify(
        {
            "api_configured": bool(str(api_key or "").strip()),
            "mode": "ai" if str(api_key or "").strip() else "rule_based",
            "provider": Config.LLM_PROVIDER,
            "model": Config.LLM_MODEL,
            "cache_stats": default_cache.stats(),
        }
    )


@chat_bp.route("/api/chat", methods=["POST"])
def api_chat():
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400
    if len(message) > 1000:
        return jsonify({"error": "Message exceeds 1000 character limit."}), 400

    history = payload.get("history") if isinstance(payload.get("history"), list) else []
    strategy = str(payload.get("strategy") or "optimized").strip().lower()
    if strategy not in ("optimized", "baseline"):
        strategy = "optimized"

    api_key = current_app.config.get("LLM_API_KEY")
    result = generate_chat_reply(
        message=message,
        history=history,
        strategy=strategy,
        data_dir=current_app.config.get("DATA_DIR"),
        db_path=current_app.config.get("DB_PATH"),
        api_key=api_key,
    )
    return jsonify(result)


@chat_bp.route("/api/chat/clear", methods=["POST"])
def api_chat_clear():
    default_cache.clear()
    return jsonify({"cleared": True})


@chat_bp.route("/api/chat/evaluate")
def api_chat_evaluate():
    strategy = str(request.args.get("strategy") or "optimized").strip().lower()
    if strategy not in ("optimized", "baseline"):
        strategy = "optimized"
    api_key = current_app.config.get("LLM_API_KEY")
    report = run_evaluation(
        strategy=strategy,
        data_dir=current_app.config.get("DATA_DIR"),
        db_path=current_app.config.get("DB_PATH"),
        api_key=api_key,
    )
    return jsonify(report)
