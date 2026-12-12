"""Storefront, product catalog, promotional offer, and cart routes."""

from pathlib import Path
from flask import Blueprint, abort, current_app, jsonify, render_template, request, send_file, session

from services.store_service import (
    calculate_cart_summary,
    get_active_offers,
    get_all_products,
    get_product_by_id,
)

store_bp = Blueprint("store", __name__)


def _get_session_cart() -> dict[str, int]:
    cart = session.get("cart")
    if not isinstance(cart, dict):
        cart = {}
        session["cart"] = cart
    return cart


def _current_cart_summary() -> dict:
    data_dir = current_app.config.get("DATA_DIR")
    return calculate_cart_summary(
        _get_session_cart(),
        promo_code=session.get("promo_code"),
        data_dir=data_dir,
    )


@store_bp.route("/")
def index():
    data_dir = current_app.config.get("DATA_DIR")
    products = get_all_products(data_dir)
    offers = get_active_offers(data_dir=data_dir)
    return render_template("index.html", products=products[:3], offers=offers, is_hero_page=True)


@store_bp.route("/nocturne")
def nocturne_hero():
    nocturne_path = Path(current_app.root_path) / "nocturne.html"
    return send_file(nocturne_path)


@store_bp.route("/products")
def products_page():
    data_dir = current_app.config.get("DATA_DIR")
    products = get_all_products(data_dir)
    categories = sorted({p.get("category", "Coffee") for p in products})
    return render_template("products.html", products=products, categories=categories)


@store_bp.route("/products/<product_id>")
def product_detail(product_id: str):
    data_dir = current_app.config.get("DATA_DIR")
    product = get_product_by_id(product_id, data_dir=data_dir)
    if not product:
        abort(404)
    related = [p for p in get_all_products(data_dir) if p["id"] != product_id][:3]
    return render_template("product_detail.html", product=product, related_products=related)


@store_bp.route("/cart")
def cart_page():
    summary = _current_cart_summary()
    return render_template("cart.html", cart=summary)


@store_bp.route("/api/products")
def api_products():
    data_dir = current_app.config.get("DATA_DIR")
    return jsonify({"products": get_all_products(data_dir)})


@store_bp.route("/api/offers")
def api_offers():
    data_dir = current_app.config.get("DATA_DIR")
    return jsonify({"offers": get_active_offers(data_dir=data_dir)})


@store_bp.route("/api/cart")
def api_cart():
    return jsonify(_current_cart_summary())


@store_bp.route("/api/cart/add", methods=["POST"])
def api_cart_add():
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get("product_id") or "").strip()
    try:
        quantity = int(payload.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "Quantity must be a valid integer."}), 400

    if quantity <= 0:
        return jsonify({"error": "Quantity must be greater than zero."}), 400

    data_dir = current_app.config.get("DATA_DIR")
    product = get_product_by_id(product_id, data_dir=data_dir)
    if not product:
        return jsonify({"error": "Product not found."}), 404

    cart = _get_session_cart()
    max_qty = int(product.get("available_quantity", 99))
    new_qty = min(max_qty, int(cart.get(product_id, 0)) + quantity)
    cart[product_id] = new_qty
    session["cart"] = cart
    session.modified = True
    return jsonify(_current_cart_summary())


@store_bp.route("/api/cart/update", methods=["POST"])
def api_cart_update():
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get("product_id") or "").strip()
    try:
        quantity = int(payload.get("quantity", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Quantity must be a valid integer."}), 400

    data_dir = current_app.config.get("DATA_DIR")
    product = get_product_by_id(product_id, data_dir=data_dir)
    if not product:
        return jsonify({"error": "Product not found."}), 404

    cart = _get_session_cart()
    if quantity <= 0:
        cart.pop(product_id, None)
    else:
        max_qty = int(product.get("available_quantity", 99))
        cart[product_id] = min(max_qty, quantity)
    session["cart"] = cart
    session.modified = True
    return jsonify(_current_cart_summary())


@store_bp.route("/api/cart/remove", methods=["POST"])
def api_cart_remove():
    payload = request.get_json(silent=True) or {}
    product_id = str(payload.get("product_id") or "").strip()
    cart = _get_session_cart()
    cart.pop(product_id, None)
    session["cart"] = cart
    session.modified = True
    return jsonify(_current_cart_summary())


@store_bp.route("/api/cart/promo", methods=["POST"])
def api_cart_promo():
    payload = request.get_json(silent=True) or {}
    code = str(payload.get("code") or "").strip().upper()
    session["promo_code"] = code if code else None
    session.modified = True
    summary = _current_cart_summary()
    return jsonify(summary)


@store_bp.route("/api/cart/clear", methods=["POST"])
def api_cart_clear():
    session["cart"] = {}
    session["promo_code"] = None
    session.modified = True
    return jsonify(_current_cart_summary())
