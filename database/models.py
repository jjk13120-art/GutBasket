"""Data models and row-conversion helpers for Daily Brew Tech Suite."""

from dataclasses import dataclass, asdict
from typing import Any


VALID_ORDER_STATUSES = ("Pending", "Processing", "Shipped", "Delivered", "Cancelled")
VALID_PAYMENT_STATUSES = ("Paid", "Pending", "Refunded", "Failed")
VALID_TICKET_STATUSES = ("Open", "In Progress", "Resolved", "Closed")


@dataclass
class Order:
    order_id: str
    customer_name: str
    customer_phone: str
    customer_email: str
    product: str
    quantity: int
    order_amount: float
    order_date: str
    order_status: str
    shipping_date: str | None = None
    delivery_date: str | None = None
    awb_number: str | None = None
    payment_status: str = "Paid"
    is_synthetic: int = 1
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SupportTicket:
    ticket_id: str
    order_id: str
    customer_phone: str
    customer_name: str
    subject: str
    status: str
    priority: str = "Medium"
    is_synthetic: int = 1
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
