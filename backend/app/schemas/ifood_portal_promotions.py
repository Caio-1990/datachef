"""Schemas — analytics de promoções iFood Portal (Story 8.1)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CoverageMeta(BaseModel):
    available_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None


class FieldAvailability(BaseModel):
    field: str
    available: bool = False
    filled_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None
    origin: str | None = None
    unit: str | None = None
    note: str | None = None


class IfoodPortalPromotionsAvailabilityResponse(BaseModel):
    has_orders: bool = False
    has_order_promo_signals: bool = False
    has_financial_promo_signals: bool = False
    has_data: bool = False
    total_orders: int = 0
    fields: list[FieldAvailability] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class PromotionsOrdersBlock(BaseModel):
    total_orders: int = 0
    promoted_orders: int = 0
    non_promoted_known_orders: int = 0
    promo_unknown_orders: int = 0
    promo_known_orders: int = 0
    promoted_share_percent: Decimal | None = None
    store_promotion_value_total: Decimal | None = None
    ifood_promotion_value_total: Decimal | None = None
    network_promotion_value_total: Decimal | None = None
    observed_promotion_value_total: Decimal | None = None
    customer_paid_promoted: Decimal = Decimal("0")
    customer_paid_non_promoted: Decimal = Decimal("0")
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None
    ticket_delta_absolute: Decimal | None = None
    ticket_delta_percent: Decimal | None = None
    stores_with_promotions: int = 0
    first_ordered_at: datetime | None = None
    last_ordered_at: datetime | None = None
    coverage: CoverageMeta | None = None


class PromotionsFinancialBlock(BaseModel):
    available: bool = False
    store_promotion_entries: int = 0
    store_promotion_net: Decimal | None = None
    ifood_subsidy_entries: int = 0
    ifood_subsidy_net: Decimal | None = None
    entries_count: int = 0
    stores_with_entries: int = 0


class IfoodPortalPromotionsSummaryResponse(BaseModel):
    has_data: bool = False
    has_orders: bool = False
    month_from: date | None = None
    month_to: date | None = None
    store_id: str | None = None
    disclaimer: str
    causal_inference: bool = False
    orders: PromotionsOrdersBlock
    financial: PromotionsFinancialBlock
    notes: str | None = None


class PromotionsTrendPoint(BaseModel):
    month: date
    label: str
    total_orders: int = 0
    promoted_orders: int = 0
    promoted_share_percent: Decimal | None = None
    store_promotion_value_total: Decimal | None = None
    ifood_promotion_value_total: Decimal | None = None
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None
    financial_store_promotion_net: Decimal | None = None
    financial_ifood_subsidy_net: Decimal | None = None
    has_orders: bool = False
    has_financial: bool = False


class IfoodPortalPromotionsTrendResponse(BaseModel):
    has_data: bool = False
    granularity: str = "month"
    points: list[PromotionsTrendPoint] = Field(default_factory=list)
    disclaimer: str
    causal_inference: bool = False


class PromotionsStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    store_is_active: bool | None = None
    orders_count: int = 0
    promoted_orders: int = 0
    promoted_share_percent: Decimal | None = None
    store_promotion_value_total: Decimal | None = None
    ifood_promotion_value_total: Decimal | None = None
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None
    ticket_delta_absolute: Decimal | None = None
    ticket_delta_percent: Decimal | None = None
    financial_store_promotion_net: Decimal | None = None
    financial_ifood_subsidy_net: Decimal | None = None
    has_orders: bool = False
    has_financial: bool = False


class IfoodPortalPromotionsByStoreResponse(BaseModel):
    has_data: bool = False
    items: list[PromotionsStoreItem] = Field(default_factory=list)
    disclaimer: str
    causal_inference: bool = False


class IfoodPortalPromotionsTypesResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    items: list[dict] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class PromotionsHourItem(BaseModel):
    hour: int
    orders_count: int = 0
    promoted_orders: int = 0
    promoted_share_percent: Decimal | None = None
    store_promotion_value_total: Decimal | None = None
    ifood_promotion_value_total: Decimal | None = None
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None


class IfoodPortalPromotionsByHourResponse(BaseModel):
    has_data: bool = False
    timezone: str
    timezone_mode: str
    items: list[PromotionsHourItem] = Field(default_factory=list)
    disclaimer: str
    causal_inference: bool = False


class PromotionsWeekdayItem(BaseModel):
    weekday: int
    label: str
    orders_count: int = 0
    promoted_orders: int = 0
    promoted_share_percent: Decimal | None = None
    store_promotion_value_total: Decimal | None = None
    ifood_promotion_value_total: Decimal | None = None
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None


class IfoodPortalPromotionsByWeekdayResponse(BaseModel):
    has_data: bool = False
    timezone: str
    items: list[PromotionsWeekdayItem] = Field(default_factory=list)
    disclaimer: str
    causal_inference: bool = False


class ComparisonGroup(BaseModel):
    orders_count: int = 0
    share_percent: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    items_value_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    cancelled_orders: int = 0
    cancellation_rate_percent: Decimal | None = None
    avg_prep_time_seconds: Decimal | None = None
    prep_coverage: CoverageMeta | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None


class IfoodPortalPromotionsComparisonResponse(BaseModel):
    has_data: bool = False
    with_promotion: ComparisonGroup
    without_promotion: ComparisonGroup
    causal_inference: bool = False
    disclaimer: str
    notes: str | None = None


class FinancialCompositionItem(BaseModel):
    category: str
    category_label: str
    net_amount: Decimal
    abs_amount: Decimal
    entries_count: int = 0
    stores_count: int = 0
    competence_from: date | None = None
    competence_to: date | None = None


class IfoodPortalPromotionsFinancialCompositionResponse(BaseModel):
    has_data: bool = False
    items: list[FinancialCompositionItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None
    financial_entries_link: str = "/ifood/financeiro"


class PromotionsOrderItem(BaseModel):
    id: str
    ordered_at: datetime
    store_id: str
    store_name: str | None = None
    ifood_order_uuid: str
    ifood_order_short_id: str
    status: str
    items_value: Decimal
    customer_paid_total: Decimal
    store_promotion_value: Decimal | None = None
    ifood_promotion_value: Decimal | None = None
    network_promotion_value: Decimal | None = None
    is_promoted: bool = False
    payment_method: str | None = None
    delivery_type: str | None = None
    last_import_id: str | None = None


class IfoodPortalPromotionsOrdersResponse(BaseModel):
    has_data: bool = False
    total: int = 0
    limit: int = 20
    offset: int = 0
    items: list[PromotionsOrderItem] = Field(default_factory=list)
    disclaimer: str
