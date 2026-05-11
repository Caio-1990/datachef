from __future__ import annotations

from decimal import Decimal
from typing import Any, ClassVar

from app.models.order_enums import CanonicalOrderStatus


class BaseOpenDeliveryMapper:
    """Mapeamento padrão Open Delivery → modelo canônico DataChef (status, itens, valores)."""

    OPEN_DELIVERY_STATUS_MAP: ClassVar[dict[str, CanonicalOrderStatus]] = {
        "CREATED": CanonicalOrderStatus.PENDING,
        "CONFIRMED": CanonicalOrderStatus.CONFIRMED,
        "PREPARATION_REQUESTED": CanonicalOrderStatus.PREPARING,
        "PREPARATION_STARTED": CanonicalOrderStatus.PREPARING,
        "PREPARING": CanonicalOrderStatus.PREPARING,
        "READY_FOR_PICKUP": CanonicalOrderStatus.PREPARING,
        "DISPATCHED": CanonicalOrderStatus.DISPATCHED,
        "PICKUP_AREA_ASSIGNED": CanonicalOrderStatus.DISPATCHED,
        "PICKED_UP": CanonicalOrderStatus.DISPATCHED,
        "DELIVERED": CanonicalOrderStatus.DELIVERED,
        "CONCLUDED": CanonicalOrderStatus.DELIVERED,
        "CANCELLED": CanonicalOrderStatus.CANCELLED,
        "CANCELLATION_REQUESTED": CanonicalOrderStatus.CANCELLED,
        "CANCELLATION_REQUEST_DENIED": CanonicalOrderStatus.CONFIRMED,
        "ORDER_CANCELLATION_REQUEST": CanonicalOrderStatus.CANCELLED,
    }

    @classmethod
    def map_open_delivery_status_to_canonical(cls, raw_status: str | None) -> CanonicalOrderStatus:
        if raw_status is None:
            return CanonicalOrderStatus.PENDING
        key = raw_status.strip().upper()
        return cls.OPEN_DELIVERY_STATUS_MAP.get(key, CanonicalOrderStatus.PENDING)

    @classmethod
    def extract_order_id_from_event(cls, event: dict[str, Any]) -> str | None:
        for key in ("orderId", "order_id", "id"):
            value = event.get(key)
            if isinstance(value, str) and value:
                return value
        order = event.get("order")
        if isinstance(order, dict):
            oid = order.get("id") or order.get("orderId")
            if isinstance(oid, str) and oid:
                return oid
        return None

    @classmethod
    def extract_event_id(cls, event: dict[str, Any]) -> str | None:
        value = event.get("id") or event.get("eventId") or event.get("event_id")
        if isinstance(value, str) and value:
            return value
        return None

    @classmethod
    def extract_raw_status_from_order(cls, order: dict[str, Any]) -> str | None:
        status = order.get("status")
        if isinstance(status, str):
            return status
        if isinstance(status, dict):
            code = status.get("value") or status.get("type") or status.get("code")
            if isinstance(code, str):
                return code
        return None

    @classmethod
    def extract_gross_value(cls, order: dict[str, Any]) -> Decimal:
        for key in ("total", "orderAmount", "totalAmount", "price"):
            value = order.get(key)
            if isinstance(value, (int, float)):
                return Decimal(str(value))
            if isinstance(value, str):
                try:
                    return Decimal(value)
                except Exception:
                    continue
        payments = order.get("payments")
        if isinstance(payments, list):
            total = Decimal("0")
            for payment in payments:
                if not isinstance(payment, dict):
                    continue
                v = payment.get("value") or payment.get("amount")
                if isinstance(v, (int, float)):
                    total += Decimal(str(v))
                elif isinstance(v, str):
                    try:
                        total += Decimal(v)
                    except Exception:
                        continue
            if total > 0:
                return total
        return Decimal("0")

    @classmethod
    def map_open_delivery_items(cls, order: dict[str, Any]) -> list[dict[str, Any]]:
        raw_items = order.get("items")
        if not isinstance(raw_items, list):
            return []
        parsed: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            qty = item.get("quantity", 0)
            total_price = item.get("totalPrice") or item.get("total_price") or item.get("price", 0)
            unit_price = item.get("unitPrice") or item.get("unit_price")
            if unit_price is None and qty not in (0, None, "0"):
                try:
                    unit_price = float(total_price) / float(qty)
                except Exception:
                    unit_price = 0
            parsed.append(
                {
                    "item_external_id": item.get("id") or item.get("externalId"),
                    "item_name": str(item.get("name", "Item sem nome")),
                    "quantity": qty,
                    "unit_price": unit_price or 0,
                    "total_price": total_price,
                }
            )
        return parsed


def map_open_delivery_status_to_canonical(raw_status: str | None) -> CanonicalOrderStatus:
    return BaseOpenDeliveryMapper.map_open_delivery_status_to_canonical(raw_status)


def extract_order_id_from_event(event: dict[str, Any]) -> str | None:
    return BaseOpenDeliveryMapper.extract_order_id_from_event(event)


def extract_event_id(event: dict[str, Any]) -> str | None:
    return BaseOpenDeliveryMapper.extract_event_id(event)


def extract_raw_status_from_order(order: dict[str, Any]) -> str | None:
    return BaseOpenDeliveryMapper.extract_raw_status_from_order(order)


def extract_gross_value(order: dict[str, Any]) -> Decimal:
    return BaseOpenDeliveryMapper.extract_gross_value(order)


def map_open_delivery_items(order: dict[str, Any]) -> list[dict[str, Any]]:
    return BaseOpenDeliveryMapper.map_open_delivery_items(order)
