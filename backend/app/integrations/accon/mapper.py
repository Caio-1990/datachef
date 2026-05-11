from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.integrations.open_delivery.base_mapper import (
    BaseOpenDeliveryMapper,
    extract_event_id,
    extract_gross_value,
    extract_order_id_from_event,
    extract_raw_status_from_order,
    map_open_delivery_items,
    map_open_delivery_status_to_canonical,
)


def extract_accon_order_external_id(order: dict[str, Any]) -> str | None:
    """Identificador canonico do pedido para upsert: externalId (negocio, alinha ao CSV) ou id."""
    value = order.get("externalId") or order.get("id")
    if value is None:
        return None
    s = str(value).strip()
    return s or None


class AcconOpenDeliveryMapper(BaseOpenDeliveryMapper):
    """Mapeamento Accon com suporte ao payload real de pedidos."""

    @classmethod
    def extract_raw_status_from_order(cls, order: dict[str, Any]) -> str | None:
        # Accon envia o status corrente em lastEvent.
        last_event = order.get("lastEvent")
        if isinstance(last_event, str) and last_event.strip():
            return last_event.strip()
        return super().extract_raw_status_from_order(order)

    @classmethod
    def extract_gross_value(cls, order: dict[str, Any]) -> Decimal:
        total = order.get("total")
        if isinstance(total, dict):
            order_amount = total.get("orderAmount")
            if isinstance(order_amount, dict):
                value = order_amount.get("value")
                if isinstance(value, (int, float)):
                    return Decimal(str(value))
                if isinstance(value, str):
                    try:
                        return Decimal(value)
                    except Exception:
                        pass
        return super().extract_gross_value(order)

    @classmethod
    def extract_platform_discount(cls, order: dict[str, Any]) -> Decimal:
        discounts = order.get("discounts")
        if not isinstance(discounts, list):
            return Decimal("0")
        total = Decimal("0")
        for discount in discounts:
            if not isinstance(discount, dict):
                continue
            value_obj = discount.get("value")
            if isinstance(value_obj, dict):
                value = value_obj.get("value")
            else:
                value = value_obj
            if isinstance(value, (int, float)):
                total += Decimal(str(value))
            elif isinstance(value, str):
                try:
                    total += Decimal(value)
                except Exception:
                    continue
        return total

    @classmethod
    def extract_commission_value(cls, order: dict[str, Any]) -> Decimal:
        fees = order.get("otherFees")
        if not isinstance(fees, list):
            return Decimal("0")
        total = Decimal("0")
        for fee in fees:
            if not isinstance(fee, dict):
                continue
            value_obj = fee.get("value")
            if isinstance(value_obj, dict):
                value = value_obj.get("value")
            else:
                value = value_obj
            if isinstance(value, (int, float)):
                total += Decimal(str(value))
            elif isinstance(value, str):
                try:
                    total += Decimal(str(value))
                except Exception:
                    continue
        return total

    @classmethod
    def map_open_delivery_items(cls, order: dict[str, Any]) -> list[dict[str, Any]]:
        raw_items = order.get("items")
        if not isinstance(raw_items, list):
            return []
        parsed: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            total_price_obj = item.get("totalPrice")
            total_price = total_price_obj.get("value") if isinstance(total_price_obj, dict) else total_price_obj
            qty = item.get("quantity", 0)
            unit_price: Any = item.get("unitPrice")
            if isinstance(unit_price, dict):
                unit_price = unit_price.get("value")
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
                    "total_price": total_price or 0,
                }
            )
        return parsed


def map_open_delivery_status_to_canonical(raw_status: str | None):
    return AcconOpenDeliveryMapper.map_open_delivery_status_to_canonical(raw_status)


def extract_order_id_from_event(event: dict[str, Any]) -> str | None:
    return AcconOpenDeliveryMapper.extract_order_id_from_event(event)


def extract_event_id(event: dict[str, Any]) -> str | None:
    return AcconOpenDeliveryMapper.extract_event_id(event)


def extract_raw_status_from_order(order: dict[str, Any]) -> str | None:
    return AcconOpenDeliveryMapper.extract_raw_status_from_order(order)


def extract_gross_value(order: dict[str, Any]) -> Decimal:
    return AcconOpenDeliveryMapper.extract_gross_value(order)


def extract_platform_discount(order: dict[str, Any]) -> Decimal:
    return AcconOpenDeliveryMapper.extract_platform_discount(order)


def extract_commission_value(order: dict[str, Any]) -> Decimal:
    return AcconOpenDeliveryMapper.extract_commission_value(order)


def map_open_delivery_items(order: dict[str, Any]) -> list[dict[str, Any]]:
    return AcconOpenDeliveryMapper.map_open_delivery_items(order)


__all__ = [
    "AcconOpenDeliveryMapper",
    "BaseOpenDeliveryMapper",
    "extract_accon_order_external_id",
    "extract_commission_value",
    "extract_event_id",
    "extract_gross_value",
    "extract_order_id_from_event",
    "extract_platform_discount",
    "extract_raw_status_from_order",
    "map_open_delivery_items",
    "map_open_delivery_status_to_canonical",
]
