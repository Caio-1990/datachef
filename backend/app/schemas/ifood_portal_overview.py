"""Schemas Visão Geral consolidada iFood Portal (Story 4.3)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ComparisonMetric(BaseModel):
    current: Decimal | int | None = None
    previous: Decimal | int | None = None
    absolute_change: Decimal | None = None
    percent_change: Decimal | None = None
    direction: str | None = None


class CoverageMeta(BaseModel):
    available_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None


class OverviewOperationsBlock(BaseModel):
    available: bool = False
    total_orders: int = 0
    customer_paid_total: Decimal | None = None
    ticket_medio: Decimal | None = None
    cancelled_orders: int = 0
    cancellation_rate_percent: Decimal | None = None
    promoted_orders: int = 0
    avg_prep_time_seconds: Decimal | None = None
    prep_time_coverage: CoverageMeta | None = None
    delay_rate_percent: Decimal | None = None
    delay_known_orders: int = 0
    delayed_orders: int = 0


class OverviewFinancialBlock(BaseModel):
    available: bool = False
    financial_inflows: Decimal | None = None
    channel_costs_abs: Decimal | None = None
    channel_cost_percent: Decimal | None = None
    net_result: Decimal | None = None
    store_promotions: Decimal | None = None
    ifood_subsidies: Decimal | None = None
    advertising: Decimal | None = None
    reimbursements: Decimal | None = None
    unclassified_entries_count: int = 0
    entries_count: int = 0


class OverviewCancellationsBlock(BaseModel):
    available: bool = False
    occurrences_count: int = 0
    distinct_linked_affected_orders: int = 0
    cancellation_rate_percent: Decimal | None = None
    cancelled_value_total: Decimal | None = None
    contestable_count: int = 0
    due_soon_count: int = 0
    expired_count: int = 0
    unresolved_count: int = 0
    linked_percent: Decimal | None = None


class OverviewAvailabilityBlock(BaseModel):
    has_orders: bool = False
    has_financial: bool = False
    has_cancellations: bool = False
    stores_with_orders: int = 0
    stores_with_financial: int = 0
    stores_with_cancellations: int = 0
    first_ordered_at: datetime | None = None
    last_ordered_at: datetime | None = None
    last_orders_import_at: datetime | None = None
    last_financial_import_at: datetime | None = None
    last_cancellations_import_at: datetime | None = None
    imports_completed_with_errors: int = 0


class OverviewDataQualityBlock(BaseModel):
    ticket_coverage: CoverageMeta | None = None
    prep_time_coverage: CoverageMeta | None = None
    delay_coverage: CoverageMeta | None = None
    linked_cancellations_percent: Decimal | None = None
    unclassified_entries_count: int = 0
    imports_completed_with_errors: int = 0


class OverviewComparisonsBlock(BaseModel):
    orders: ComparisonMetric | None = None
    customer_paid_total: ComparisonMetric | None = None
    ticket_medio: ComparisonMetric | None = None
    net_result: ComparisonMetric | None = None
    channel_costs_abs: ComparisonMetric | None = None
    operational_cancellation_rate: ComparisonMetric | None = None
    analytical_cancellation_rate: ComparisonMetric | None = None
    cancelled_value_total: ComparisonMetric | None = None


class IfoodPortalOverviewSummaryResponse(BaseModel):
    has_data: bool = False
    month_from: date | None = None
    month_to: date | None = None
    compare_month_from: date | None = None
    compare_month_to: date | None = None
    store_id: str | None = None
    disclaimer: str
    operations: OverviewOperationsBlock
    financial: OverviewFinancialBlock
    cancellations: OverviewCancellationsBlock
    availability: OverviewAvailabilityBlock
    data_quality: OverviewDataQualityBlock
    comparisons: OverviewComparisonsBlock
    notes: str = (
        "Taxa analitica = pedidos distintos vinculados cancelados / pedidos totais. "
        "Taxa operacional = status cancelado no arquivo de pedidos / total. "
        "Nao sao iguais por definicao."
    )


class OverviewTrendPoint(BaseModel):
    month: date
    label: str
    orders_count: int = 0
    customer_paid_total: Decimal | None = None
    ticket_medio: Decimal | None = None
    financial_inflows: Decimal | None = None
    channel_costs_abs: Decimal | None = None
    net_result: Decimal | None = None
    distinct_linked_affected_orders: int = 0
    analytical_cancellation_rate: Decimal | None = None
    cancelled_value_total: Decimal | None = None
    has_orders: bool = False
    has_financial: bool = False
    has_cancellations: bool = False


class IfoodPortalOverviewTrendResponse(BaseModel):
    has_data: bool = False
    granularity: str = "month"
    points: list[OverviewTrendPoint] = Field(default_factory=list)
    disclaimer: str


class OverviewStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    store_is_active: bool | None = None
    orders_count: int = 0
    volume_share_percent: Decimal | None = None
    customer_paid_total: Decimal | None = None
    ticket_medio: Decimal | None = None
    net_result: Decimal | None = None
    channel_costs_abs: Decimal | None = None
    channel_cost_percent: Decimal | None = None
    operational_cancellation_rate: Decimal | None = None
    analytical_cancellation_rate: Decimal | None = None
    cancelled_value_total: Decimal | None = None
    unresolved_count: int = 0
    has_orders: bool = False
    has_financial: bool = False
    has_cancellations: bool = False


class IfoodPortalOverviewByStoreResponse(BaseModel):
    has_data: bool = False
    items: list[OverviewStoreItem] = Field(default_factory=list)
    disclaimer: str


class OverviewAttentionItem(BaseModel):
    code: str
    title: str
    description: str
    level: str  # info | warning | critical
    count: int = 0
    link_path: str | None = None


class IfoodPortalOverviewAttentionResponse(BaseModel):
    has_data: bool = False
    items: list[OverviewAttentionItem] = Field(default_factory=list)
    disclaimer: str
