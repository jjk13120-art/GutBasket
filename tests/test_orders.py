"""Tests for Part C: SQLite seeding, search, flags, CSV import, and suggested replies."""

from services.order_service import (
    generate_suggested_reply,
    get_dashboard_stats,
    get_support_flags,
    import_orders_csv,
    search_orders,
)


def test_seeded_orders_and_stats(app_instance):
    db_path = app_instance.config["DB_PATH"]
    stats = get_dashboard_stats(db_path=db_path)
    assert stats["total_orders"] == 1000
    assert stats["delayed_7d_count"] >= 20
    assert stats["multi_ticket_customers_count"] >= 5


def test_order_search_and_newest_first_sorting(app_instance):
    db_path = app_instance.config["DB_PATH"]
    res = search_orders(page=1, per_page=10, db_path=db_path)
    dates = [o["order_date"] for o in res["orders"]]
    assert dates == sorted(dates, reverse=True)

    by_id = search_orders(query="DB-10001", search_by="order_id", db_path=db_path)
    assert by_id["total"] == 1
    assert by_id["orders"][0]["order_id"] == "DB-10001"

    sample_phone = by_id["orders"][0]["customer_phone"]
    by_phone = search_orders(query=sample_phone, search_by="phone", db_path=db_path)
    assert by_phone["total"] >= 1

    by_awb = search_orders(query="AWB-800001", search_by="awb", db_path=db_path)
    assert by_awb["total"] == 1


def test_support_flags_and_suggested_reply(app_instance):
    db_path = app_instance.config["DB_PATH"]
    flags = get_support_flags(db_path=db_path)
    assert len(flags["delayed_shipments"]) >= 20
    assert len(flags["multi_ticket_customers"]) >= 5

    # DB-10001 is seeded as shipped > 7 days ago
    reply = generate_suggested_reply("DB-10001", template_type="auto", db_path=db_path)
    assert reply is not None
    assert reply["template_type"] == "delivery_delay"
    assert "DB-10001" in reply["reply_text"]


def test_csv_import_validation_and_duplicate_prevention(app_instance):
    db_path = app_instance.config["DB_PATH"]
    csv_payload = (
        "order_id,customer_name,customer_phone,customer_email,product,quantity,order_amount,order_date,order_status,payment_status,awb_number\n"
        "DB-99001,Test User,9876543210,test@example.com,Daily Brew Arabica Reserve,1,549.00,2026-12-10 10:00:00,Shipped,Paid,AWB-99001\n"
        "DB-10001,Dup Order,9876543210,dup@example.com,Daily Brew Arabica Reserve,1,549.00,2026-12-10 10:00:00,Shipped,Paid,AWB-800001\n"
        "DB-99002,Bad Status,9876543210,bad@example.com,Daily Brew Arabica Reserve,1,549.00,2026-12-10 10:00:00,UnknownStatus,Paid,\n"
    )
    summary = import_orders_csv(csv_payload, db_path=db_path)
    assert summary["success"] is True
    assert summary["inserted"] == 1
    assert summary["duplicates_skipped"] == 1
    assert summary["invalid_rows"] == 1


def test_dashboard_routes(client):
    assert client.get("/dashboard").status_code == 200
    assert client.get("/api/orders").status_code == 200
    assert client.get("/api/orders/stats").status_code == 200
    assert client.get("/api/orders/flags").status_code == 200
    assert client.get("/api/orders/DB-10001/suggested-reply").status_code == 200
