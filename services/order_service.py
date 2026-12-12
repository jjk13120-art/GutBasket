"""Order support dashboard service: search, flags, CSV import, and suggested replies."""

import csv
import io
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from database.database import db_session, init_db
from database.models import VALID_ORDER_STATUSES, VALID_PAYMENT_STATUSES

REQUIRED_CSV_COLUMNS = {
    "order_id",
    "customer_name",
    "customer_phone",
    "customer_email",
    "product",
    "order_amount",
    "order_date",
    "order_status",
    "payment_status",
}


def _seven_days_ago_str(reference_now: datetime | None = None) -> str:
    now = reference_now or datetime.now()
    return (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")


def get_dashboard_stats(db_path: Path | str | None = None) -> dict[str, Any]:
    init_db(db_path)
    cutoff = _seven_days_ago_str()
    with db_session(db_path) as conn:
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        total_revenue = conn.execute(
            "SELECT COALESCE(SUM(order_amount), 0) FROM orders WHERE order_status != 'Cancelled'"
        ).fetchone()[0]

        status_rows = conn.execute(
            "SELECT order_status, COUNT(*) AS cnt FROM orders GROUP BY order_status"
        ).fetchall()
        status_counts = {s: 0 for s in VALID_ORDER_STATUSES}
        for r in status_rows:
            status_counts[r["order_status"]] = r["cnt"]

        delayed_7d_count = conn.execute(
            """
            SELECT COUNT(*) FROM orders
            WHERE order_status = 'Shipped'
              AND shipping_date IS NOT NULL
              AND shipping_date < ?
              AND (delivery_date IS NULL OR delivery_date = '')
            """,
            (cutoff,),
        ).fetchone()[0]

        multi_ticket_customers_count = conn.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT customer_phone
                FROM support_tickets
                WHERE status = 'Open'
                GROUP BY customer_phone
                HAVING COUNT(*) > 1
            )
            """
        ).fetchone()[0]

        open_tickets_count = conn.execute(
            "SELECT COUNT(*) FROM support_tickets WHERE status = 'Open'"
        ).fetchone()[0]

        return {
            "total_orders": total_orders,
            "total_revenue": round(float(total_revenue), 2),
            "status_counts": status_counts,
            "delayed_7d_count": delayed_7d_count,
            "multi_ticket_customers_count": multi_ticket_customers_count,
            "open_tickets_count": open_tickets_count,
        }


def get_support_flags(db_path: Path | str | None = None) -> dict[str, Any]:
    """Return orders shipped > 7 days ago without delivery and customers with > 1 open ticket."""
    init_db(db_path)
    now = datetime.now()
    cutoff = _seven_days_ago_str(now)

    with db_session(db_path) as conn:
        delayed_rows = conn.execute(
            """
            SELECT order_id, customer_name, customer_phone, product, order_amount,
                   order_date, shipping_date, awb_number, order_status, payment_status
            FROM orders
            WHERE order_status = 'Shipped'
              AND shipping_date IS NOT NULL
              AND shipping_date < ?
              AND (delivery_date IS NULL OR delivery_date = '')
            ORDER BY shipping_date ASC
            """,
            (cutoff,),
        ).fetchall()

        delayed_shipments = []
        for r in delayed_rows:
            item = dict(r)
            try:
                ship_dt = datetime.strptime(r["shipping_date"][:19], "%Y-%m-%d %H:%M:%S")
                item["days_since_shipped"] = (now - ship_dt).days
            except ValueError:
                item["days_since_shipped"] = 8
            delayed_shipments.append(item)

        multi_rows = conn.execute(
            """
            SELECT customer_phone, MAX(customer_name) AS customer_name,
                   COUNT(*) AS open_ticket_count,
                   GROUP_CONCAT(ticket_id, ', ') AS ticket_ids,
                   GROUP_CONCAT(subject, ' | ') AS subjects
            FROM support_tickets
            WHERE status = 'Open'
            GROUP BY customer_phone
            HAVING COUNT(*) > 1
            ORDER BY open_ticket_count DESC, customer_name ASC
            """
        ).fetchall()
        multi_ticket_customers = [dict(r) for r in multi_rows]

        return {
            "delayed_shipments": delayed_shipments,
            "multi_ticket_customers": multi_ticket_customers,
        }


def search_orders(
    query: str = "",
    search_by: str = "all",
    status_filter: str = "",
    flag_filter: str = "",
    page: int = 1,
    per_page: int = 20,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Search orders by phone, order_id, or AWB, sorted newest first."""
    init_db(db_path)
    q = (query or "").strip()
    sb = (search_by or "all").strip().lower()
    st = (status_filter or "").strip()
    ff = (flag_filter or "").strip().lower()
    page = max(1, int(page))
    per_page = min(100, max(1, int(per_page)))
    cutoff = _seven_days_ago_str()

    where_clauses: list[str] = []
    params: list[Any] = []

    if q:
        like_q = f"%{q}%"
        if sb == "phone":
            where_clauses.append("o.customer_phone LIKE ?")
            params.append(like_q)
        elif sb == "order_id":
            where_clauses.append("UPPER(o.order_id) LIKE UPPER(?)")
            params.append(like_q)
        elif sb == "awb":
            where_clauses.append("UPPER(COALESCE(o.awb_number, '')) LIKE UPPER(?)")
            params.append(like_q)
        else:
            where_clauses.append(
                "(o.customer_phone LIKE ? OR UPPER(o.order_id) LIKE UPPER(?) OR UPPER(COALESCE(o.awb_number, '')) LIKE UPPER(?))"
            )
            params.extend([like_q, like_q, like_q])

    if st in VALID_ORDER_STATUSES:
        where_clauses.append("o.order_status = ?")
        params.append(st)

    if ff == "delayed_7d":
        where_clauses.append(
            "o.order_status = 'Shipped' AND o.shipping_date IS NOT NULL AND o.shipping_date < ? AND (o.delivery_date IS NULL OR o.delivery_date = '')"
        )
        params.append(cutoff)
    elif ff == "multi_ticket":
        where_clauses.append(
            "o.customer_phone IN (SELECT customer_phone FROM support_tickets WHERE status = 'Open' GROUP BY customer_phone HAVING COUNT(*) > 1)"
        )

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    with db_session(db_path) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM orders o {where_sql}", params).fetchone()[0]
        total_pages = max(1, math.ceil(total / per_page))
        page = min(page, total_pages)
        offset = (page - 1) * per_page

        rows = conn.execute(
            f"""
            SELECT o.*,
                   (
                       SELECT COUNT(*) FROM support_tickets t
                       WHERE t.customer_phone = o.customer_phone AND t.status = 'Open'
                   ) AS open_tickets_for_customer
            FROM orders o
            {where_sql}
            ORDER BY o.order_date DESC, o.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, per_page, offset],
        ).fetchall()

        now = datetime.now()
        orders = []
        for r in rows:
            item = dict(r)
            is_delayed = False
            if (
                item["order_status"] == "Shipped"
                and item.get("shipping_date")
                and not item.get("delivery_date")
                and item["shipping_date"] < cutoff
            ):
                is_delayed = True
            item["flag_delayed_7d"] = is_delayed
            item["flag_multi_ticket"] = (item.get("open_tickets_for_customer") or 0) > 1
            orders.append(item)

        return {
            "orders": orders,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }


def generate_suggested_reply(
    order_id: str,
    template_type: str = "auto",
    db_path: Path | str | None = None,
) -> dict[str, Any] | None:
    """Generate an editable customer support reply strictly from actual database fields."""
    init_db(db_path)
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM orders WHERE UPPER(order_id) = UPPER(?)", (order_id,)).fetchone()
        if not row:
            return None

    order = dict(row)
    name = order["customer_name"]
    oid = order["order_id"]
    product = order["product"]
    status = order["order_status"]
    payment = order["payment_status"]
    awb = order.get("awb_number") or "Pending assignment"
    ship_date = (order.get("shipping_date") or "")[:10]
    deliv_date = (order.get("delivery_date") or "")[:10]

    cutoff = _seven_days_ago_str()
    is_delayed = (
        status == "Shipped"
        and bool(order.get("shipping_date"))
        and not order.get("delivery_date")
        and order["shipping_date"] < cutoff
    )

    chosen = template_type
    if chosen == "auto":
        if is_delayed:
            chosen = "delivery_delay"
        elif status == "Pending":
            chosen = "order_confirmation"
        elif status == "Processing":
            chosen = "order_processing"
        elif status == "Shipped":
            chosen = "shipping_update"
        elif status == "Delivered":
            chosen = "delivered_order"
        elif status == "Cancelled":
            chosen = "refund_info" if payment == "Refunded" else "cancellation_info"
        else:
            chosen = "order_confirmation"

    templates = {
        "order_confirmation": (
            f"Hi {name},\n\n"
            f"Thank you for your order {oid} for {product} (₹{order['order_amount']:.2f}). "
            f"Your order is currently in '{status}' status (Payment: {payment}). "
            "We will share your AWB tracking number as soon as it is dispatched.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
        "order_processing": (
            f"Hi {name},\n\n"
            f"Your order {oid} ({product}) is currently being freshly roasted and packed ('{status}'). "
            f"Payment status is '{payment}'. You will receive tracking details once handed over to our courier partner.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
        "shipping_update": (
            f"Hi {name},\n\n"
            f"Great news! Your order {oid} ({product}) was shipped"
            + (f" on {ship_date}" if ship_date else "")
            + f". Your AWB tracking number is {awb}. "
            "Please allow standard courier transit time for delivery updates.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
        "delivery_delay": (
            f"Hi {name},\n\n"
            f"We noticed your order {oid} ({product}) shipped on {ship_date or 'record'} "
            f"(AWB: {awb}) has been in transit for over 7 days without a delivery scan. "
            "We have flagged your shipment for priority courier escalation and will update you as soon as the carrier responds.\n\n"
            "Sincerely,\nDaily Brew Support"
        ),
        "delivered_order": (
            f"Hi {name},\n\n"
            f"Your order {oid} ({product}) shows as Delivered"
            + (f" on {deliv_date}" if deliv_date else "")
            + f" (AWB: {awb}). We hope you enjoy your brew! If anything arrived damaged, please reply within 48 hours.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
        "refund_info": (
            f"Hi {name},\n\n"
            f"Regarding your cancelled order {oid} ({product}), your payment status is '{payment}'. "
            "Approved refunds are initiated within 24–48 hours and reflect in your original payment method within 5–7 business days.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
        "cancellation_info": (
            f"Hi {name},\n\n"
            f"Your order {oid} ({product}) is currently marked as '{status}' with payment status '{payment}'. "
            "If you need further assistance with this cancellation, please reply to this message.\n\n"
            "Warm regards,\nDaily Brew Support"
        ),
    }

    return {
        "order_id": oid,
        "template_type": chosen,
        "reply_text": templates.get(chosen, templates["order_confirmation"]),
        "order_status": status,
        "is_delayed_7d": is_delayed,
    }


def import_orders_csv(csv_text: str, db_path: Path | str | None = None) -> dict[str, Any]:
    """Validate and import orders from CSV text without corrupting existing data."""
    init_db(db_path)
    if not csv_text or not csv_text.strip():
        return {
            "success": False,
            "error": "Uploaded CSV file is empty.",
            "inserted": 0,
            "duplicates_skipped": 0,
            "invalid_rows": 0,
            "errors": ["CSV file is empty."],
        }

    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    if not reader.fieldnames:
        return {
            "success": False,
            "error": "CSV header row is missing.",
            "inserted": 0,
            "duplicates_skipped": 0,
            "invalid_rows": 0,
            "errors": ["Missing CSV header row."],
        }

    normalized_headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing_cols = sorted(REQUIRED_CSV_COLUMNS - normalized_headers)
    if missing_cols:
        return {
            "success": False,
            "error": f"Missing required columns: {', '.join(missing_cols)}",
            "inserted": 0,
            "duplicates_skipped": 0,
            "invalid_rows": 0,
            "errors": [f"Missing required columns: {', '.join(missing_cols)}"],
        }

    inserted = 0
    duplicates_skipped = 0
    invalid_rows = 0
    errors: list[str] = []
    seen_in_file: set[str] = set()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with db_session(db_path) as conn:
        existing_ids = {
            r[0].upper() for r in conn.execute("SELECT order_id FROM orders").fetchall()
        }

        to_insert = []
        for idx, raw_row in enumerate(reader, start=2):
            row = {
                (k.strip().lower() if k else ""): (v.strip() if isinstance(v, str) else "")
                for k, v in raw_row.items()
            }

            oid = row.get("order_id", "")
            if not oid:
                invalid_rows += 1
                errors.append(f"Row {idx}: Missing order_id.")
                continue

            oid_upper = oid.upper()
            if oid_upper in existing_ids or oid_upper in seen_in_file:
                duplicates_skipped += 1
                continue

            # Check required non-empty fields
            missing_vals = [col for col in REQUIRED_CSV_COLUMNS if not row.get(col)]
            if missing_vals:
                invalid_rows += 1
                errors.append(f"Row {idx} ({oid}): Missing values for {', '.join(sorted(missing_vals))}.")
                continue

            # Validate order_status & payment_status
            status = row["order_status"].title()
            if status not in VALID_ORDER_STATUSES:
                invalid_rows += 1
                errors.append(f"Row {idx} ({oid}): Invalid order_status '{row['order_status']}'.")
                continue

            pay_status = row["payment_status"].title()
            if pay_status not in VALID_PAYMENT_STATUSES:
                invalid_rows += 1
                errors.append(f"Row {idx} ({oid}): Invalid payment_status '{row['payment_status']}'.")
                continue

            try:
                amount = float(row["order_amount"])
                if amount < 0:
                    raise ValueError("negative")
            except ValueError:
                invalid_rows += 1
                errors.append(f"Row {idx} ({oid}): Invalid order_amount '{row['order_amount']}'.")
                continue

            try:
                qty = int(row.get("quantity") or 1)
                if qty <= 0:
                    raise ValueError("non-positive")
            except ValueError:
                invalid_rows += 1
                errors.append(f"Row {idx} ({oid}): Invalid quantity '{row.get('quantity')}'.")
                continue

            seen_in_file.add(oid_upper)
            to_insert.append(
                (
                    oid,
                    row["customer_name"],
                    row["customer_phone"],
                    row["customer_email"],
                    row["product"],
                    qty,
                    round(amount, 2),
                    row["order_date"],
                    status,
                    row.get("shipping_date") or None,
                    row.get("delivery_date") or None,
                    row.get("awb_number") or None,
                    pay_status,
                    0,
                    now_str,
                )
            )

        if to_insert:
            conn.executemany(
                """
                INSERT INTO orders (
                    order_id, customer_name, customer_phone, customer_email,
                    product, quantity, order_amount, order_date, order_status,
                    shipping_date, delivery_date, awb_number, payment_status,
                    is_synthetic, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                to_insert,
            )
            inserted = len(to_insert)

    return {
        "success": True,
        "inserted": inserted,
        "duplicates_skipped": duplicates_skipped,
        "invalid_rows": invalid_rows,
        "errors": errors[:20],
    }
