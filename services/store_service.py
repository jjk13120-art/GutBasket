"""Storefront product, promotional offer, and server-side cart calculation service."""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from config import Config


def _load_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_all_products(data_dir: Path | None = None) -> list[dict[str, Any]]:
    base = data_dir or Config.DATA_DIR
    return _load_json(base / "products.json")


def get_product_by_id(product_id: str, data_dir: Path | None = None) -> dict[str, Any] | None:
    for product in get_all_products(data_dir):
        if product.get("id") == product_id:
            return product
    return None


def get_active_offers(
    reference_date: date | None = None,
    data_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Return only offers whose start_date <= reference_date <= expiry_date."""
    base = data_dir or Config.DATA_DIR
    today = reference_date or date.today()
    active = []
    for offer in _load_json(base / "offers.json"):
        try:
            start = datetime.strptime(offer["start_date"], "%Y-%m-%d").date()
            expiry = datetime.strptime(offer["expiry_date"], "%Y-%m-%d").date()
        except (KeyError, ValueError, TypeError):
            continue
        if start <= today <= expiry:
            active.append(offer)
    return active


def calculate_cart_summary(
    cart_items: dict[str, int],
    promo_code: str | None = None,
    reference_date: date | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Calculate cart line items, subtotal, discount, shipping, and total server-side."""
    products_by_id = {p["id"]: p for p in get_all_products(data_dir)}
    line_items = []
    subtotal = 0.0
    total_original = 0.0
    total_quantity = 0

    for product_id, raw_qty in (cart_items or {}).items():
        product = products_by_id.get(product_id)
        if not product:
            continue
        try:
            qty = int(raw_qty)
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue

        max_qty = int(product.get("available_quantity", 99))
        qty = min(qty, max_qty)

        unit_price = float(product["price"])
        orig_price = float(product.get("original_price", unit_price))
        line_total = round(unit_price * qty, 2)
        subtotal += line_total
        total_original += round(orig_price * qty, 2)
        total_quantity += qty

        line_items.append(
            {
                "id": product["id"],
                "name": product["name"],
                "image": product["image"],
                "category": product.get("category", ""),
                "unit_price": unit_price,
                "original_price": orig_price,
                "discount": product.get("discount", 0),
                "quantity": qty,
                "available_quantity": max_qty,
                "line_total": line_total,
            }
        )

    subtotal = round(subtotal, 2)
    promo_discount = 0.0
    applied_promo = None

    normalized_code = (promo_code or "").strip().upper()
    if normalized_code and subtotal > 0:
        active_offers = get_active_offers(reference_date=reference_date, data_dir=data_dir)
        for offer in active_offers:
            if offer.get("discount_code", "").upper() == normalized_code:
                if normalized_code == "BREW15" and subtotal >= 999:
                    promo_discount = round(subtotal * 0.15, 2)
                    applied_promo = normalized_code
                break

    after_discount = round(max(0.0, subtotal - promo_discount), 2)
    shipping_fee = 0.0 if (subtotal == 0 or after_discount >= 999 or applied_promo == "BREW15") else 69.0
    grand_total = round(after_discount + shipping_fee, 2)
    product_savings = round(max(0.0, total_original - subtotal), 2)

    return {
        "items": line_items,
        "item_count": total_quantity,
        "subtotal": subtotal,
        "product_savings": product_savings,
        "promo_discount": promo_discount,
        "applied_promo": applied_promo,
        "shipping_fee": shipping_fee,
        "total": grand_total,
    }
