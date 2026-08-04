"""Mapeamento de linha → campos de pedido (Story 4.1)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from unicodedata import combining, normalize

from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at
from app.integrations.ifood_portal.error_codes import IfoodPortalOrdersErrorCode
from app.integrations.ifood_portal.value_normalizer import (
    normalize_short_id,
    normalize_text,
    parse_duration_minutes_to_seconds,
    parse_money,
)

KNOWN_STATUSES = frozenset(
    {
        "CONCLUIDO",
        "CANCELADO",
        "CANCELAMENTO PARCIAL",
    }
)


@dataclass
class MappedOrderProps:
    ifood_order_uuid: str
    ifood_order_short_id: str
    external_store_id: str
    external_store_name: str | None
    ordered_at: datetime
    status: str
    items_value: Decimal
    customer_paid_total: Decimal
    delivery_fee: Decimal | None = None
    service_fee: Decimal | None = None
    fees_and_commissions: Decimal | None = None
    net_value: Decimal | None = None
    ifood_promotion_value: Decimal | None = None
    store_promotion_value: Decimal | None = None
    network_promotion_value: Decimal | None = None
    cancellation_value: Decimal | None = None
    payment_method: str | None = None
    delivery_type: str | None = None
    logistics_product: str | None = None
    sales_channel: str | None = None
    shift: str | None = None
    is_scheduled: str | None = None
    cancellation_type: str | None = None
    cancellation_reason: str | None = None
    cancellation_origin: str | None = None
    prep_time_seconds: int | None = None
    promised_delivery_seconds: int | None = None
    actual_delivery_seconds: int | None = None
    delivery_delay_seconds: int | None = None
    distance_km: Decimal | None = None


@dataclass
class MapRowError:
    code: IfoodPortalOrdersErrorCode
    message: str
    field_name: str | None = None
    preview: str | None = None


def _cell(row: tuple[object | None, ...], col_map: dict[str, int], key: str) -> object | None:
    idx = col_map.get(key)
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _preview(value: object | None, max_len: int = 80) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[: max_len - 1] + "…" if len(text) > max_len else text


def map_order_row(
    row: tuple[object | None, ...],
    *,
    col_map: dict[str, int],
    timezone_name: str = "America/Sao_Paulo",
) -> tuple[MappedOrderProps | None, MapRowError | None]:
    """Mapeia uma linha. Não resolve store_id (feito no service)."""
    try:
        raw_uuid = normalize_text(_cell(row, col_map, "ifood_order_uuid"))
        if raw_uuid is None:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_UUID_MISSING,
                "UUID completo do pedido ausente.",
                field_name="ifood_order_uuid",
            )
        try:
            parsed_uuid = str(uuid.UUID(raw_uuid))
        except ValueError:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_UUID_INVALID,
                "UUID do pedido invalido.",
                field_name="ifood_order_uuid",
                preview=_preview(raw_uuid),
            )

        short_id = normalize_short_id(_cell(row, col_map, "ifood_order_short_id"))
        if short_id is None:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_SHORT_ID_MISSING,
                "ID curto do pedido ausente.",
                field_name="ifood_order_short_id",
            )

        external_store_id = normalize_text(_cell(row, col_map, "external_store_id"))
        if external_store_id is None:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_STORE_NOT_MAPPED,
                "ID da loja ausente na linha.",
                field_name="external_store_id",
            )

        try:
            ordered_at = parse_ordered_at(
                _cell(row, col_map, "ordered_at"), timezone_name=timezone_name
            )
        except ValueError:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_DATE_INVALID,
                "Data/hora do pedido invalida.",
                field_name="ordered_at",
                preview=_preview(_cell(row, col_map, "ordered_at")),
            )

        status_raw = normalize_text(_cell(row, col_map, "status_final"))
        if status_raw is None:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_STATUS_INVALID,
                "Status final ausente.",
                field_name="status",
            )
        status_norm = status_raw.upper()
        status_ascii = "".join(
            ch for ch in normalize("NFKD", status_norm) if not combining(ch)
        )
        if status_ascii not in KNOWN_STATUSES:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_STATUS_INVALID,
                "Status final nao reconhecido.",
                field_name="status",
                preview=_preview(status_raw),
            )

        try:
            items_value = parse_money(_cell(row, col_map, "items_value"))
            customer_paid = parse_money(_cell(row, col_map, "total_paid_by_customer"))
        except ValueError as exc:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_VALUE_INVALID,
                "Valor monetario invalido.",
                field_name="items_value",
                preview=_preview(str(exc)),
            )
        if items_value is None or customer_paid is None:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_VALUE_INVALID,
                "Valor dos itens ou total pago ausente.",
                field_name="items_value",
            )

        def opt_money(key: str) -> Decimal | None:
            try:
                return parse_money(_cell(row, col_map, key))
            except ValueError as exc:
                raise ValueError(key) from exc

        try:
            props = MappedOrderProps(
                ifood_order_uuid=parsed_uuid,
                ifood_order_short_id=short_id,
                external_store_id=external_store_id,
                external_store_name=normalize_text(_cell(row, col_map, "store_name_raw")),
                ordered_at=ordered_at,
                status=status_ascii,
                items_value=items_value,
                customer_paid_total=customer_paid,
                delivery_fee=opt_money("delivery_fee_customer"),
                service_fee=opt_money("service_fee"),
                fees_and_commissions=opt_money("fees_and_commissions"),
                net_value=opt_money("net_value"),
                ifood_promotion_value=opt_money("promo_incentive_ifood"),
                store_promotion_value=opt_money("promo_incentive_store"),
                network_promotion_value=opt_money("promo_incentive_network"),
                cancellation_value=opt_money("cancelled_items_value"),
                payment_method=normalize_text(_cell(row, col_map, "payment_method")),
                delivery_type=normalize_text(_cell(row, col_map, "delivery_type")),
                logistics_product=normalize_text(_cell(row, col_map, "logistics_product")),
                sales_channel=normalize_text(_cell(row, col_map, "sales_channel")),
                shift=normalize_text(_cell(row, col_map, "shift")),
                is_scheduled=normalize_text(_cell(row, col_map, "is_scheduled")),
                cancellation_type=normalize_text(_cell(row, col_map, "cancellation_type")),
                cancellation_reason=normalize_text(_cell(row, col_map, "cancellation_reason")),
                cancellation_origin=normalize_text(_cell(row, col_map, "cancellation_origin")),
                prep_time_seconds=parse_duration_minutes_to_seconds(
                    _cell(row, col_map, "prep_time_min")
                ),
                promised_delivery_seconds=parse_duration_minutes_to_seconds(
                    _cell(row, col_map, "promised_delivery_min")
                ),
                actual_delivery_seconds=parse_duration_minutes_to_seconds(
                    _cell(row, col_map, "actual_delivery_min")
                ),
                delivery_delay_seconds=parse_duration_minutes_to_seconds(
                    _cell(row, col_map, "delivery_delay_min")
                ),
                distance_km=opt_money("distance_km"),
            )
        except ValueError as exc:
            return None, MapRowError(
                IfoodPortalOrdersErrorCode.ORDER_VALUE_INVALID,
                "Campo monetario opcional invalido.",
                field_name=str(exc) if str(exc) else "value",
            )

        return props, None
    except Exception as exc:  # noqa: BLE001
        return None, MapRowError(
            IfoodPortalOrdersErrorCode.ORDER_ROW_PARSE_ERROR,
            "Falha ao interpretar a linha.",
            preview=_preview(type(exc).__name__),
        )


def critical_conflict(a: MappedOrderProps, b: MappedOrderProps) -> bool:
    if a.ifood_order_short_id != b.ifood_order_short_id:
        return True
    if a.ordered_at != b.ordered_at:
        return True
    return False


def props_to_update_dict(props: MappedOrderProps) -> dict[str, Any]:
    return {
        "ifood_order_short_id": props.ifood_order_short_id,
        "ordered_at": props.ordered_at,
        "status": props.status,
        "external_store_id": props.external_store_id,
        "external_store_name": props.external_store_name,
        "items_value": props.items_value,
        "customer_paid_total": props.customer_paid_total,
        "delivery_fee": props.delivery_fee,
        "service_fee": props.service_fee,
        "fees_and_commissions": props.fees_and_commissions,
        "net_value": props.net_value,
        "ifood_promotion_value": props.ifood_promotion_value,
        "store_promotion_value": props.store_promotion_value,
        "network_promotion_value": props.network_promotion_value,
        "cancellation_value": props.cancellation_value,
        "payment_method": props.payment_method,
        "delivery_type": props.delivery_type,
        "logistics_product": props.logistics_product,
        "sales_channel": props.sales_channel,
        "shift": props.shift,
        "is_scheduled": props.is_scheduled,
        "cancellation_type": props.cancellation_type,
        "cancellation_reason": props.cancellation_reason,
        "cancellation_origin": props.cancellation_origin,
        "prep_time_seconds": props.prep_time_seconds,
        "promised_delivery_seconds": props.promised_delivery_seconds,
        "actual_delivery_seconds": props.actual_delivery_seconds,
        "delivery_delay_seconds": props.delivery_delay_seconds,
        "distance_km": props.distance_km,
    }
