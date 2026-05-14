"""Mapeamento Saipos → pedido canônico DataChef."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from app.integrations.saipos.channel_mapper import SaiposChannel
from app.models.order_enums import OrderSource


def generate_external_id(sale: dict, channel: SaiposChannel) -> str:
    partner = sale.get("partner_sale") if isinstance(sale.get("partner_sale"), dict) else {}
    partner_id = partner.get("cod_sale1")
    saipos_id = sale.get("id_sale")
    if partner_id is not None:
        partner_id = str(partner_id).strip()
    if saipos_id is not None:
        saipos_id = str(saipos_id).strip()

    if channel == "ifood" and partner_id:
        return f"ifood_{partner_id}"
    if channel == "accon" and partner_id:
        return f"accon_{partner_id}"
    if channel == "goomer" and partner_id:
        return f"goomer_{partner_id}"
    return f"saipos_{saipos_id or 'unknown'}"


def order_source_for_channel(channel: SaiposChannel) -> OrderSource:
    if channel == "ifood":
        return OrderSource.IFOOD
    if channel == "accon":
        return OrderSource.ACCON
    if channel == "goomer":
        return OrderSource.GOOMER
    return OrderSource.SAIPOS


def _totals_dict(sale: dict) -> dict[str, Any]:
    t = sale.get("totals")
    return t if isinstance(t, dict) else {}


def extract_gross_value(sale: dict) -> Decimal:
    totals = _totals_dict(sale)
    for key in ("total_amount_items", "totalAmountItems", "subtotal"):
        v = totals.get(key)
        if v is not None:
            try:
                return Decimal(str(v))
            except Exception:
                continue
    return Decimal("0")


def extract_net_value(sale: dict) -> Decimal:
    totals = _totals_dict(sale)
    for key in ("total_amount", "totalAmount"):
        v = totals.get(key)
        if v is not None:
            try:
                return Decimal(str(v))
            except Exception:
                continue
    return extract_gross_value(sale)


def extract_table_number(notes: str | None) -> int | None:
    """Extrai número da mesa de notes como 'Referência Mesa: 19'."""
    if not notes:
        return None
    match = re.search(r"Referência Mesa:\s*(\d+)", notes, re.IGNORECASE)
    return int(match.group(1)) if match else None


def map_saipos_to_order(sale: dict) -> dict[str, Any]:
    """Fragmento canônico com rastreamento de mesa (notes Saipos)."""
    notes = sale.get("notes", "")
    if not isinstance(notes, str):
        notes = str(notes) if notes is not None else ""
    return {
        "table_number": extract_table_number(notes),
        "table_notes": notes if notes and "Mesa" in notes else None,
    }


def extract_store_discount(sale: dict) -> Decimal:
    totals = _totals_dict(sale)
    for key in ("total_discount", "totalDiscount"):
        v = totals.get(key)
        if v is not None:
            try:
                return Decimal(str(v))
            except Exception:
                continue
    return Decimal("0")


def map_saipos_items_for_sale(*, sale_id: str | int, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in items:
        if str(row.get("id_sale")) != str(sale_id):
            continue
        name = (
            row.get("desc_sale_item")
            or row.get("description")
            or row.get("product_name")
            or row.get("name")
            or "Item"
        )
        qty = row.get("quantity") or 0
        try:
            qty_dec = Decimal(str(qty))
        except Exception:
            qty_dec = Decimal("0")
        unit = row.get("unit_value") or row.get("unit_price")
        total = row.get("total_value") or row.get("total_price")
        try:
            unit_d = Decimal(str(unit)) if unit is not None else Decimal("0")
        except Exception:
            unit_d = Decimal("0")
        try:
            total_d = Decimal(str(total)) if total is not None else unit_d * qty_dec
        except Exception:
            total_d = unit_d * qty_dec
        ext = row.get("id_product") or row.get("id_sale_item") or row.get("id")
        out.append(
            {
                "item_external_id": str(ext) if ext is not None else None,
                "item_name": str(name)[:255],
                "quantity": float(qty_dec),
                "unit_price": float(unit_d),
                "total_price": float(total_d),
            }
        )
    return out


def sale_cancelled(sale: dict) -> bool:
    c = sale.get("canceled") or sale.get("cancelled")
    if isinstance(c, str):
        return c.strip().upper() == "S" or c.strip().upper() == "Y" or c.strip().lower() == "true"
    if isinstance(c, bool):
        return c
    return False
