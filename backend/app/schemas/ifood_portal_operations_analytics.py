"""Schemas analytics operação iFood Portal (Story 4.2)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CoverageMeta(BaseModel):
    available_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None


class IfoodPortalOperationsSummaryResponse(BaseModel):
    has_data: bool = False
    period_dimension: str = "ordered_at"
    ordered_from: datetime | None = None
    ordered_to: datetime | None = None
    store_id: str | None = None
    disclaimer: str

    total_orders: int = 0
    items_value_total: Decimal = Decimal("0")
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    ticket_orders_count: int = 0
    ticket_coverage: CoverageMeta | None = None

    completed_orders: int = 0
    cancelled_orders: int = 0
    cancellation_rate_percent: Decimal | None = None

    promoted_orders: int = 0
    store_promotion_total: Decimal = Decimal("0")
    ifood_promotion_total: Decimal = Decimal("0")

    delivery_orders: int = 0
    pickup_orders: int = 0
    own_delivery_orders: int = 0
    ifood_logistics_orders: int = 0

    avg_prep_time_seconds: Decimal | None = None
    prep_time_coverage: CoverageMeta | None = None
    avg_wait_time_seconds: Decimal | None = None
    wait_time_coverage: CoverageMeta | None = None
    wait_time_available: bool = False
    avg_total_time_seconds: Decimal | None = None
    total_time_coverage: CoverageMeta | None = None
    total_time_available: bool = False
    avg_actual_delivery_seconds: Decimal | None = None
    actual_delivery_coverage: CoverageMeta | None = None

    delayed_orders: int = 0
    delay_known_orders: int = 0
    delay_unknown_orders: int = 0
    delay_rate_percent: Decimal | None = None

    stores_with_orders: int = 0
    first_ordered_at: datetime | None = None
    last_ordered_at: datetime | None = None

    notes: str = (
        "Ticket = SUM(customer_paid_total)/COUNT(com valor). "
        "Cancelamento operacional = status CANCELADO|CANCELAMENTO PARCIAL / total. "
        "Espera e tempo total de ciclo nao persistidos no MVP."
    )


class IfoodPortalOperationsTrendPoint(BaseModel):
    period_start: str
    period_label: str
    orders_count: int = 0
    items_value_total: Decimal = Decimal("0")
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    cancelled_orders: int = 0
    delayed_orders: int = 0
    avg_prep_time_seconds: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None


class IfoodPortalOperationsTrendResponse(BaseModel):
    has_data: bool = False
    granularity: str = "day"
    points: list[IfoodPortalOperationsTrendPoint] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsStatusItem(BaseModel):
    status: str
    orders_count: int
    percent_of_orders: Decimal | None = None
    items_value_total: Decimal = Decimal("0")
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None


class IfoodPortalOperationsStatusesResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalOperationsStatusItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsHourItem(BaseModel):
    hour: int
    label: str
    orders_count: int
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    percent_of_orders: Decimal | None = None
    avg_prep_time_seconds: Decimal | None = None
    delayed_orders: int = 0


class IfoodPortalOperationsByHourResponse(BaseModel):
    has_data: bool = False
    timezone_mode: str
    timezone_note: str
    items: list[IfoodPortalOperationsHourItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsWeekdayItem(BaseModel):
    weekday: int
    label: str
    orders_count: int
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    avg_prep_time_seconds: Decimal | None = None
    percent_of_orders: Decimal | None = None


class IfoodPortalOperationsByWeekdayResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalOperationsWeekdayItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    store_is_active: bool | None = None
    orders_count: int
    items_value_total: Decimal = Decimal("0")
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    cancelled_orders: int = 0
    cancellation_rate_percent: Decimal | None = None
    avg_prep_time_seconds: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    promoted_orders: int = 0
    volume_share_percent: Decimal | None = None


class IfoodPortalOperationsByStoreResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalOperationsStoreItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsChannelItem(BaseModel):
    channel: str
    orders_count: int
    percent_of_orders: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None


class IfoodPortalOperationsChannelsResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    items: list[IfoodPortalOperationsChannelItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsDeliveryItem(BaseModel):
    key: str
    label: str
    orders_count: int
    percent_of_orders: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    avg_prep_time_seconds: Decimal | None = None
    delayed_orders: int = 0
    avg_distance_km: Decimal | None = None


class IfoodPortalOperationsDeliveryResponse(BaseModel):
    has_data: bool = False
    by_logistics_product: list[IfoodPortalOperationsDeliveryItem] = Field(default_factory=list)
    by_delivery_type: list[IfoodPortalOperationsDeliveryItem] = Field(default_factory=list)
    disclaimer: str
    notes: str = "Visao operacional resumida — analitica profunda de entregas em epico posterior."


class IfoodPortalOperationsPaymentItem(BaseModel):
    payment_method: str
    orders_count: int
    percent_of_orders: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None


class IfoodPortalOperationsPaymentsResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalOperationsPaymentItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalOperationsPromotionsResponse(BaseModel):
    has_data: bool = False
    promoted_orders: int = 0
    non_promoted_orders: int = 0
    promoted_percent: Decimal | None = None
    store_promotion_total: Decimal = Decimal("0")
    ifood_promotion_total: Decimal = Decimal("0")
    network_promotion_total: Decimal = Decimal("0")
    ticket_medio_promoted: Decimal | None = None
    ticket_medio_non_promoted: Decimal | None = None
    disclaimer: str
    notes: str = "Sem ROI nem causalidade. Promovido = qualquer valor promocional > 0."


class IfoodPortalOperationsOrderItem(BaseModel):
    id: str
    ordered_at: datetime
    store_id: str
    store_name: str | None = None
    ifood_order_uuid: str
    ifood_order_short_id: str
    status: str
    items_value: Decimal
    customer_paid_total: Decimal
    payment_method: str | None = None
    delivery_type: str | None = None
    logistics_product: str | None = None
    sales_channel: str | None = None
    is_promoted: bool = False
    prep_time_seconds: int | None = None
    actual_delivery_seconds: int | None = None
    delivery_delay_seconds: int | None = None
    is_delayed: bool | None = None
    last_import_id: str | None = None


class IfoodPortalOperationsOrdersResponse(BaseModel):
    orders: list[IfoodPortalOperationsOrderItem]
    total: int
    limit: int
    offset: int
    has_data: bool = False
    disclaimer: str
