from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.models.order_enums import CanonicalOrderStatus

FOODY_STATUS_MAP: dict[str, CanonicalOrderStatus] = {
    "open": CanonicalOrderStatus.PENDING,
    "ready": CanonicalOrderStatus.PREPARING,
    "dispatched": CanonicalOrderStatus.DISPATCHED,
    "accepted": CanonicalOrderStatus.DISPATCHED,
    "ongoing": CanonicalOrderStatus.DISPATCHED,
    "delivered": CanonicalOrderStatus.DELIVERED,
    "closed": CanonicalOrderStatus.DELIVERED,
    "cancelled": CanonicalOrderStatus.CANCELLED,
    "rejected": CanonicalOrderStatus.CANCELLED,
}


def map_food_delivery_status_to_canonical(raw_status: str | None) -> CanonicalOrderStatus:
    if raw_status is None:
        return CanonicalOrderStatus.PENDING
    return FOODY_STATUS_MAP.get(raw_status.strip().lower(), CanonicalOrderStatus.PENDING)


def extract_uid(order_payload: dict[str, Any]) -> str | None:
    for key in ("uid", "id", "orderUid", "orderId"):
        value = order_payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def extract_raw_status(order_payload: dict[str, Any]) -> str | None:
    value = order_payload.get("status")
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        code = value.get("code") or value.get("value") or value.get("name")
        if isinstance(code, str):
            return code
    return None


def extract_order_total(order_payload: dict[str, Any]) -> Decimal:
    value = order_payload.get("orderTotal")
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except Exception:
            return Decimal("0")

    totals = order_payload.get("totals")
    if isinstance(totals, dict):
        nested = totals.get("orderTotal")
        if isinstance(nested, (int, float)):
            return Decimal(str(nested))
        if isinstance(nested, str):
            try:
                return Decimal(nested)
            except Exception:
                return Decimal("0")
    return Decimal("0")


def map_items(order_payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw_items = order_payload.get("items")
    if not isinstance(raw_items, list):
        return []

    parsed: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        qty = item.get("quantity") or item.get("qty") or 0
        total = item.get("totalPrice") or item.get("total") or item.get("price") or 0
        unit = item.get("unitPrice")
        if unit is None:
            try:
                unit = float(total) / float(qty) if float(qty) else 0
            except Exception:
                unit = 0
        parsed.append(
            {
                "item_external_id": item.get("uid") or item.get("id"),
                "item_name": str(item.get("name", "Item sem nome")),
                "quantity": qty,
                "unit_price": unit or 0,
                "total_price": total,
            }
        )
    return parsed
