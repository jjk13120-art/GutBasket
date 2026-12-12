"""Tests for Part A: Storefront, JSON products, offers, and server-side cart."""

from datetime import date

from services.store_service import calculate_cart_summary, get_active_offers, get_all_products


def test_products_load_from_json():
    products = get_all_products()
    assert len(products) >= 2
    for p in products:
        assert all(k in p for k in ("id", "name", "description", "image", "price", "original_price", "discount", "category", "available_quantity"))


def test_offer_date_filtering():
    active = get_active_offers(reference_date=date(2026, 12, 12))
    ids = [o["id"] for o in active]
    assert "offer-winter-roast-2026" in ids
    assert "offer-archive-2025" not in ids
    assert "offer-future-2028" not in ids


def test_store_pages_render(client):
    assert client.get("/").status_code == 200
    assert client.get("/products").status_code == 200
    assert client.get("/products/db-arabica-reserve").status_code == 200
    assert client.get("/products/non-existent-id").status_code == 404
    assert client.get("/cart").status_code == 200


def test_cart_operations_and_server_pricing(client):
    # Invalid product
    res = client.post("/api/cart/add", json={"product_id": "bad-id", "quantity": 1})
    assert res.status_code == 404

    # Invalid quantity
    res = client.post("/api/cart/add", json={"product_id": "db-arabica-reserve", "quantity": 0})
    assert res.status_code == 400

    # Add 2 Arabica Reserve (2 * 549 = 1098 -> qualifies for BREW15 & free shipping)
    res = client.post("/api/cart/add", json={"product_id": "db-arabica-reserve", "quantity": 2})
    assert res.status_code == 200
    data = res.get_json()
    assert data["item_count"] == 2
    assert data["subtotal"] == 1098.0
    assert data["shipping_fee"] == 0.0

    # Apply promo BREW15
    res = client.post("/api/cart/promo", json={"code": "BREW15"})
    data = res.get_json()
    assert data["applied_promo"] == "BREW15"
    assert data["promo_discount"] == round(1098.0 * 0.15, 2)

    # Update quantity to 1 (549 -> under 999, shipping 69, promo no longer applies)
    res = client.post("/api/cart/update", json={"product_id": "db-arabica-reserve", "quantity": 1})
    data = res.get_json()
    assert data["item_count"] == 1
    assert data["subtotal"] == 549.0
    assert data["shipping_fee"] == 69.0
    assert data["total"] == 618.0

    # Remove item
    res = client.post("/api/cart/remove", json={"product_id": "db-arabica-reserve"})
    assert res.get_json()["item_count"] == 0


def test_cart_ignores_unknown_items():
    summary = calculate_cart_summary({"fake-id": 3})
    assert summary["item_count"] == 0
    assert summary["total"] == 0.0
