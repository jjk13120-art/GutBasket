"""Idempotent synthetic seed generator for ~1,000 orders and support tickets."""

import random
from datetime import datetime, timedelta
from pathlib import Path

from database.database import db_session, init_db


FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Neha", "Kabir", "Meera",
    "Siddharth", "Isha", "Arjun", "Kavya", "Aditya", "Diya", "Rahul", "Sneha",
    "Karan", "Pooja", "Nikhil", "Riya", "Dev", "Shreya", "Pranav", "Tanvi",
    "Varun", "Aditi", "Harsh", "Nandini", "Yash", "Sanya",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Mehta",
    "Kulkarni", "Joshi", "Singh", "Kapoor", "Malhotra", "Bhat", "Rao",
    "Desai", "Chopra", "Bose", "Menon", "Agarwal",
]

PRODUCTS = [
    ("Daily Brew Arabica Reserve", 549.0),
    ("Daily Brew Espresso Roast", 649.0),
    ("Daily Brew Cold Brew Concentrate", 499.0),
    ("Daily Brew Hazelnut Drip", 599.0),
    ("Daily Brew Pour-Over Starter Kit", 1299.0),
    ("Daily Brew Precision Kettle", 1899.0),
]

TICKET_SUBJECTS = [
    "Delayed shipment inquiry",
    "Tracking number not updating",
    "Request for invoice copy",
    "Address update before delivery",
    "Damaged outer packaging report",
    "Refund status follow-up",
    "Grind size clarification",
]


def seed_database(
    db_path: Path | str | None = None,
    total_orders: int = 1000,
    seed: int = 42,
) -> dict[str, int]:
    """Seed synthetic orders and support tickets only if the database is empty."""
    init_db(db_path)

    with db_session(db_path) as conn:
        existing_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if existing_count > 0:
            return {"orders_inserted": 0, "tickets_inserted": 0, "existing_orders": existing_count}

        rng = random.Random(seed)
        now = datetime.now()
        orders_rows = [
            (
                "DB10231", "Asha R", "9876500011", "asha.r@example.test",
                "Cold Brew 6-pack x1", 1, 540.0, "2026-11-20 10:12:00",
                "Shipped", "2026-11-21 09:00:00", None, "DL883201", "Paid", 1, now.strftime("%Y-%m-%d %H:%M:%S"),
            ),
            (
                "DB10232", "Rohit K", "9876500022", "rohit.k@example.test",
                "Beans 250g x2", 2, 798.0, "2026-11-21 14:40:00",
                "Delivered", "2026-11-22 10:00:00", "2026-11-25 16:30:00", "BD772110", "Paid", 1, now.strftime("%Y-%m-%d %H:%M:%S"),
            ),
            (
                "DB10233", "Asha R", "9876500011", "asha.r@example.test",
                "Instant Coffee x3", 3, 747.0, "2026-11-25 09:05:00",
                "Processing", None, None, None, "Paid", 1, now.strftime("%Y-%m-%d %H:%M:%S"),
            ),
            (
                "DB10234", "Meera S", "9876500033", "meera.s@example.test",
                "Cold Brew 6-pack x1", 1, 540.0, "2026-11-18 18:22:00",
                "Cancelled", "2026-11-19 11:00:00", None, "DL883355", "Refunded", 1, now.strftime("%Y-%m-%d %H:%M:%S"),
            ),
        ]
        tickets_rows = [
            (
                "T501", "DB10231", "9876500011", "Asha R",
                "where is my order??", "Open", "High", 1, "2026-11-26 11:00:00",
            ),
            (
                "T502", "DB10234", "9876500033", "Meera S",
                "I never got my coffee, refund please", "Open", "High", 1, "2026-11-26 12:30:00",
            ),
        ]

        # Create a pool of ~650 customers so some customers naturally have repeat orders
        customers = []
        for idx in range(650):
            fn = rng.choice(FIRST_NAMES)
            ln = rng.choice(LAST_NAMES)
            phone = f"9{rng.randint(100000000, 999999999)}"
            email = f"{fn.lower()}.{ln.lower()}{idx}@example.test"
            customers.append((f"{fn} {ln}", phone, email))

        statuses_weighted = (
            ["Delivered"] * 52
            + ["Shipped"] * 20
            + ["Processing"] * 12
            + ["Pending"] * 10
            + ["Cancelled"] * 6
        )

        for i in range(1, total_orders - 3):
            order_id = f"DB-{10000 + i}"
            cust_name, cust_phone, cust_email = rng.choice(customers)
            product_name, unit_price = rng.choice(PRODUCTS)
            qty = rng.choices([1, 2, 3], weights=[75, 20, 5])[0]
            amount = round(unit_price * qty, 2)

            days_ago = rng.randint(0, 90)
            order_dt = now - timedelta(days=days_ago, hours=rng.randint(0, 23), minutes=rng.randint(0, 59))

            # Guarantee ~25 orders that were shipped > 7 days ago and not yet delivered
            if i <= 25:
                status = "Shipped"
                ship_days_ago = rng.randint(8, 18)
                order_dt = now - timedelta(days=ship_days_ago + 1, hours=rng.randint(1, 10))
                ship_dt = now - timedelta(days=ship_days_ago)
                deliv_dt = None
                awb = f"AWB-{800000 + i}"
                payment_status = "Paid"
            else:
                status = rng.choice(statuses_weighted)
                ship_dt = None
                deliv_dt = None
                awb = None

                if status == "Pending":
                    payment_status = rng.choice(["Pending", "Paid"])
                elif status == "Processing":
                    payment_status = "Paid"
                elif status == "Shipped":
                    ship_offset = rng.randint(1, 2)
                    ship_dt = min(now - timedelta(hours=2), order_dt + timedelta(days=ship_offset))
                    awb = f"AWB-{800000 + i}"
                    payment_status = "Paid"
                elif status == "Delivered":
                    ship_dt = order_dt + timedelta(days=1)
                    deliv_dt = ship_dt + timedelta(days=rng.randint(2, 5))
                    if deliv_dt > now:
                        deliv_dt = now - timedelta(hours=3)
                    awb = f"AWB-{800000 + i}"
                    payment_status = "Paid"
                else:  # Cancelled
                    payment_status = rng.choice(["Refunded", "Failed", "Pending"])

            orders_rows.append(
                (
                    order_id,
                    cust_name,
                    cust_phone,
                    cust_email,
                    product_name,
                    qty,
                    amount,
                    order_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    status,
                    ship_dt.strftime("%Y-%m-%d %H:%M:%S") if ship_dt else None,
                    deliv_dt.strftime("%Y-%m-%d %H:%M:%S") if deliv_dt else None,
                    awb,
                    payment_status,
                    1,
                    now.strftime("%Y-%m-%d %H:%M:%S"),
                )
            )

        conn.executemany(
            """
            INSERT INTO orders (
                order_id, customer_name, customer_phone, customer_email,
                product, quantity, order_amount, order_date, order_status,
                shipping_date, delivery_date, awb_number, payment_status,
                is_synthetic, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            orders_rows,
        )

        # Seed support tickets: ~80 tickets, with ~10 customers having 2-3 open tickets
        ticket_counter = 1
        # Pick 10 customers from first 25 orders to have multiple open tickets
        multi_ticket_customers = orders_rows[:10]
        for row in multi_ticket_customers:
            for _ in range(rng.randint(2, 3)):
                tickets_rows.append(
                    (
                        f"TKT-{5000 + ticket_counter}",
                        row[0],
                        row[2],
                        row[1],
                        rng.choice(TICKET_SUBJECTS),
                        "Open",
                        rng.choice(["Medium", "High"]),
                        1,
                        (now - timedelta(days=rng.randint(1, 6))).strftime("%Y-%m-%d %H:%M:%S"),
                    )
                )
                ticket_counter += 1

        # Add 55 more varied tickets
        for _ in range(55):
            row = rng.choice(orders_rows)
            tickets_rows.append(
                (
                    f"TKT-{5000 + ticket_counter}",
                    row[0],
                    row[2],
                    row[1],
                    rng.choice(TICKET_SUBJECTS),
                    rng.choice(["Open", "In Progress", "Resolved", "Closed"]),
                    rng.choice(["Low", "Medium", "High"]),
                    1,
                    (now - timedelta(days=rng.randint(1, 20))).strftime("%Y-%m-%d %H:%M:%S"),
                )
            )
            ticket_counter += 1

        conn.executemany(
            """
            INSERT INTO support_tickets (
                ticket_id, order_id, customer_phone, customer_name,
                subject, status, priority, is_synthetic, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tickets_rows,
        )

        return {
            "orders_inserted": len(orders_rows),
            "tickets_inserted": len(tickets_rows),
            "existing_orders": 0,
        }
