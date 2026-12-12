"""Internal Order Support Dashboard routes."""

from flask import Blueprint, current_app, jsonify, render_template, request

from services.order_service import (
    generate_suggested_reply,
    get_dashboard_stats,
    get_support_flags,
    import_orders_csv,
    search_orders,
)

order_bp = Blueprint("orders", __name__)


@order_bp.route("/dashboard")
def dashboard_page():
    db_path = current_app.config.get("DB_PATH")
    stats = get_dashboard_stats(db_path=db_path)
    flags = get_support_flags(db_path=db_path)
    initial_orders = search_orders(page=1, per_page=15, db_path=db_path)
    return render_template(
        "dashboard.html",
        stats=stats,
        flags=flags,
        initial_orders=initial_orders,
    )


@order_bp.route("/api/orders")
def api_orders():
    db_path = current_app.config.get("DB_PATH")
    q = request.args.get("q", "")
    search_by = request.args.get("search_by", "all")
    status = request.args.get("status", "")
    flag = request.args.get("flag", "")
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 15))
    except ValueError:
        return jsonify({"error": "Invalid pagination parameters."}), 400

    result = search_orders(
        query=q,
        search_by=search_by,
        status_filter=status,
        flag_filter=flag,
        page=page,
        per_page=per_page,
        db_path=db_path,
    )
    return jsonify(result)


@order_bp.route("/api/orders/stats")
def api_orders_stats():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_dashboard_stats(db_path=db_path))


@order_bp.route("/api/orders/flags")
def api_orders_flags():
    db_path = current_app.config.get("DB_PATH")
    return jsonify(get_support_flags(db_path=db_path))


@order_bp.route("/api/orders/<order_id>/suggested-reply")
def api_suggested_reply(order_id: str):
    db_path = current_app.config.get("DB_PATH")
    template_type = request.args.get("template", "auto")
    reply = generate_suggested_reply(order_id=order_id, template_type=template_type, db_path=db_path)
    if not reply:
        return jsonify({"error": f"Order '{order_id}' not found."}), 404
    return jsonify(reply)


@order_bp.route("/api/orders/import-csv", methods=["POST"])
def api_import_csv():
    db_path = current_app.config.get("DB_PATH")
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No CSV file uploaded under 'file' field."}), 400

    uploaded = request.files["file"]
    if not uploaded or not uploaded.filename:
        return jsonify({"success": False, "error": "No file selected."}), 400

    if not uploaded.filename.lower().endswith(".csv"):
        return jsonify({"success": False, "error": "Only .csv files are supported."}), 400

    try:
        raw_bytes = uploaded.read()
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return jsonify({"success": False, "error": "CSV file must be UTF-8 encoded."}), 400

    summary = import_orders_csv(csv_text, db_path=db_path)
    status_code = 200 if summary.get("success") else 400
    return jsonify(summary), status_code
