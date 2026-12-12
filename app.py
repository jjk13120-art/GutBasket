"""Main Flask application factory and entrypoint for Daily Brew Tech Suite."""

import os
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request, session

from config import Config
from database.database import init_db
from database.seed import seed_database
from routes.chat_routes import chat_bp
from routes.order_routes import order_bp
from routes.store_routes import store_bp
from services.store_service import get_active_offers


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(Config)
    app.config["DATA_DIR"] = Config.DATA_DIR
    app.config["DB_PATH"] = Config.get_db_path()

    if test_config:
        app.config.update(test_config)

    db_path = app.config.get("DB_PATH")
    init_db(db_path)
    if not app.config.get("SKIP_SEED"):
        seed_database(db_path=db_path, total_orders=1000)

    app.register_blueprint(store_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(order_bp)

    @app.context_processor
    def inject_global_context():
        cart = session.get("cart") or {}
        cart_count = sum(int(v) for v in cart.values() if isinstance(v, int) or str(v).isdigit())
        offers = get_active_offers(data_dir=app.config.get("DATA_DIR"))
        return {
            "cart_count": cart_count,
            "active_offer": offers[0] if offers else None,
        }

    @app.errorhandler(404)
    def not_found(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def file_too_large(err):
        return jsonify({"success": False, "error": "Uploaded file exceeds 5 MB limit."}), 413

    @app.errorhandler(500)
    def internal_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return render_template("404.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=Config.DEBUG)
