"""Schemas analíticos financeiros iFood Portal (Story 5.2)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class IfoodPortalFinancialSummaryResponse(BaseModel):
    has_data: bool = False
    competence_from: date | None = None
    competence_to: date | None = None
    store_id: str | None = None
    period_dimension: str = "competence"
    period_granularity: str = "month"
    disclaimer: str

    financial_inflows: Decimal = Decimal("0")
    store_promotions: Decimal = Decimal("0")
    ifood_subsidies: Decimal = Decimal("0")
    ifood_fees: Decimal = Decimal("0")
    transaction_fees: Decimal = Decimal("0")
    service_fees: Decimal = Decimal("0")
    logistics_costs: Decimal = Decimal("0")
    advertising: Decimal = Decimal("0")
    retentions: Decimal = Decimal("0")
    cancellations_financial: Decimal = Decimal("0")
    adjustments: Decimal = Decimal("0")
    refunds: Decimal = Decimal("0")
    reimbursements: Decimal = Decimal("0")
    unclassified: Decimal = Decimal("0")
    other: Decimal = Decimal("0")

    # Totais derivados
    net_result: Decimal = Decimal("0")
    channel_costs_abs: Decimal = Decimal("0")
    channel_cost_percent: Decimal | None = None
    financial_inflows_positive: Decimal = Decimal("0")

    entries_count: int = 0
    related_orders_count: int = 0
    orphan_entries_count: int = 0
    unclassified_entries_count: int = 0

    notes: str = (
        "Resultado liquido = soma de amount com sinal original. "
        "Custos do canal = soma |amount| das categorias de custo documentadas. "
        "% custo = custos_abs / entradas financeiras positivas. "
        "Nao representa repasse bancario."
    )


class IfoodPortalFinancialCompositionItem(BaseModel):
    category: str
    category_label: str
    net_amount: Decimal
    abs_amount: Decimal
    entries_count: int
    percent_of_total_abs: Decimal | None = None
    percent_of_inflows: Decimal | None = None


class IfoodPortalFinancialCompositionResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalFinancialCompositionItem] = Field(default_factory=list)
    total_abs: Decimal = Decimal("0")
    financial_inflows: Decimal = Decimal("0")
    denominator_notes: str = (
        "percent_of_total_abs usa soma dos |amount| de todas as categorias. "
        "percent_of_inflows usa soma signed de financial_inflow (denominador zero → null)."
    )
    disclaimer: str


class IfoodPortalFinancialTrendPoint(BaseModel):
    competence: date
    store_id: str | None = None
    category: str | None = None
    financial_inflows: Decimal = Decimal("0")
    channel_costs_abs: Decimal = Decimal("0")
    ifood_subsidies: Decimal = Decimal("0")
    net_result: Decimal = Decimal("0")
    entries_count: int = 0


class IfoodPortalFinancialTrendResponse(BaseModel):
    has_data: bool = False
    group_by: str = "competence"
    points: list[IfoodPortalFinancialTrendPoint] = Field(default_factory=list)
    disclaimer: str
    notes: str = "Agrupamento mensal por competence (1º dia do mês). Sem série diária inventada."


class IfoodPortalFinancialEntryItem(BaseModel):
    id: str
    competence: date
    store_id: str
    store_name: str | None = None
    ifood_order_uuid: str | None = None
    ifood_order_short_id: str | None = None
    trigger_event: str
    entry_type: str
    entry_description: str
    normalized_category: str
    category_label: str
    amount: Decimal
    order_link_status: str
    import_id: str
    event_date: date | None = None
    accrual_period_start: date | None = None
    accrual_period_end: date | None = None


class IfoodPortalFinancialEntriesResponse(BaseModel):
    entries: list[IfoodPortalFinancialEntryItem]
    total: int
    limit: int
    offset: int
    has_data: bool = False
    disclaimer: str


class IfoodPortalUnclassifiedGroup(BaseModel):
    entry_description: str
    entry_type: str
    entries_count: int
    net_amount: Decimal
    first_competence: date | None = None
    last_competence: date | None = None


class IfoodPortalUnclassifiedSummaryResponse(BaseModel):
    has_data: bool = False
    groups: list[IfoodPortalUnclassifiedGroup] = Field(default_factory=list)
    total_entries: int = 0
    net_amount: Decimal = Decimal("0")
    disclaimer: str
