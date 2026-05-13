"""Modelos Pydantic opcionais para payloads Saipos (campos flexíveis)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class SaiposPartnerSale(BaseModel):
    desc_store_partner: str | None = None
    cod_sale1: str | None = None


class SaiposTotals(BaseModel):
    total_amount_items: Decimal = Field(default=Decimal("0"))
    total_amount: Decimal = Field(default=Decimal("0"))
    total_discount: Decimal = Field(default=Decimal("0"))


class SaiposSale(BaseModel):
    """Subconjunto de campos usados no mapper; demais chaves ignoradas."""

    model_config = {"extra": "allow"}

    id_sale: int | str
    canceled: str = "N"
    created_at: str | None = None
    updated_at: str | None = None
    id_sale_type: int | None = None
    partner_sale: SaiposPartnerSale | dict[str, Any] | None = None
    totals: SaiposTotals | dict[str, Any] | None = None

    def partner_dict(self) -> dict[str, Any]:
        ps = self.partner_sale
        if isinstance(ps, SaiposPartnerSale):
            return ps.model_dump()
        if isinstance(ps, dict):
            return ps
        return {}


class SaiposSaleItem(BaseModel):
    model_config = {"extra": "allow"}

    id_sale: int | str
    description: str | None = None
    product_name: str | None = None
    quantity: Decimal | int | float | str = 0
    unit_value: Decimal | int | float | str | None = None
    total_value: Decimal | int | float | str | None = None
    id_product: str | int | None = None
