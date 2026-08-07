"""Schemas — analytics de entregas iFood Portal (Story 7.1)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CoverageMeta(BaseModel):
    available_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None


class OptionalMetric(BaseModel):
    value: Decimal | int | str | None = None
    available: bool = False
    coverage: CoverageMeta | None = None


class FieldAvailability(BaseModel):
    field: str
    available: bool = False
    filled_count: int = 0
    total_count: int = 0
    coverage_percentage: Decimal | None = None
    unit: str | None = None
    note: str | None = None


class IfoodPortalDeliveriesAvailabilityResponse(BaseModel):
    has_orders: bool = False
    has_delivery_signals: bool = False
    has_data: bool = False
    total_orders: int = 0
    fields: list[FieldAvailability] = Field(default_factory=list)
    distance_unit: str = "km"
    duration_unit: str = "seconds"
    median_supported: bool = False
    disclaimer: str
    notes: str | None = None


class IfoodPortalDeliveriesSummaryResponse(BaseModel):
    has_data: bool = False
    has_orders: bool = False
    has_delivery_signals: bool = False
    period_dimension: str = "ordered_at"
    ordered_from: datetime | None = None
    ordered_to: datetime | None = None
    store_id: str | None = None
    disclaimer: str
    total_orders: int = 0
    delivery_orders: int = 0
    pickup_orders: int = 0
    modality_unknown_orders: int = 0
    delivery_share_percent: Decimal | None = None
    own_delivery_orders: int = 0
    ifood_logistics_orders: int = 0
    top_logistics_product: str | None = None
    avg_distance_km: OptionalMetric | None = None
    avg_actual_delivery_seconds: OptionalMetric | None = None
    delayed_orders: int = 0
    delay_known_orders: int = 0
    delay_unknown_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_delay_seconds: OptionalMetric | None = None
    delivery_fee_total: OptionalMetric | None = None
    avg_delivery_fee: OptionalMetric | None = None
    stores_with_orders: int = 0
    first_ordered_at: datetime | None = None
    last_ordered_at: datetime | None = None
    customer_paid_total: Decimal = Decimal("0")
    distance_unit: str = "km"
    duration_unit: str = "seconds"
    median_supported: bool = False


class DeliveriesTrendPoint(BaseModel):
    period_label: str
    delivery_orders: int = 0
    own_delivery_orders: int = 0
    ifood_logistics_orders: int = 0
    avg_actual_delivery_seconds: Decimal | None = None
    delay_rate_percent: Decimal | None = None
    avg_delay_seconds: Decimal | None = None
    avg_distance_km: Decimal | None = None
    avg_delivery_fee: Decimal | None = None


class IfoodPortalDeliveriesTrendResponse(BaseModel):
    has_data: bool = False
    granularity: str = "day"
    points: list[DeliveriesTrendPoint] = Field(default_factory=list)
    disclaimer: str


class DeliveriesGroupItem(BaseModel):
    label: str
    orders_count: int = 0
    share_percent: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    avg_distance_km: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_delivery_fee: Decimal | None = None
    coverage: CoverageMeta | None = None


class IfoodPortalDeliveriesLogisticProductsResponse(BaseModel):
    has_data: bool = False
    items: list[DeliveriesGroupItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class DeliveriesTypeItem(BaseModel):
    delivery_type: str
    delivery_responsibility: str | None = None
    orders_count: int = 0
    share_percent: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_distance_km: Decimal | None = None


class IfoodPortalDeliveriesTypesResponse(BaseModel):
    has_data: bool = False
    items: list[DeliveriesTypeItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class DeliveriesHourItem(BaseModel):
    hour: int
    delivery_orders: int = 0
    share_percent: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_distance_km: Decimal | None = None
    avg_delivery_fee: Decimal | None = None


class IfoodPortalDeliveriesByHourResponse(BaseModel):
    has_data: bool = False
    timezone: str
    timezone_mode: str
    items: list[DeliveriesHourItem] = Field(default_factory=list)
    disclaimer: str


class DeliveriesWeekdayItem(BaseModel):
    weekday: int
    label: str
    delivery_orders: int = 0
    share_percent: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_distance_km: Decimal | None = None
    avg_delivery_fee: Decimal | None = None


class IfoodPortalDeliveriesByWeekdayResponse(BaseModel):
    has_data: bool = False
    timezone: str
    items: list[DeliveriesWeekdayItem] = Field(default_factory=list)
    disclaimer: str


class DeliveriesStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    store_is_active: bool | None = None
    delivery_orders: int = 0
    orders_count: int = 0
    volume_share_percent: Decimal | None = None
    own_delivery_orders: int = 0
    ifood_logistics_orders: int = 0
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    avg_distance_km: Decimal | None = None
    delivery_fee_total: Decimal | None = None
    avg_delivery_fee: Decimal | None = None
    coverage: CoverageMeta | None = None


class IfoodPortalDeliveriesByStoreResponse(BaseModel):
    has_data: bool = False
    items: list[DeliveriesStoreItem] = Field(default_factory=list)
    disclaimer: str


class DistanceBandItem(BaseModel):
    band: str
    label: str
    orders_count: int = 0
    share_percent: Decimal | None = None
    avg_actual_delivery_seconds: Decimal | None = None
    delayed_orders: int = 0
    delay_rate_percent: Decimal | None = None
    customer_paid_total: Decimal = Decimal("0")
    ticket_medio: Decimal | None = None
    avg_delivery_fee: Decimal | None = None


class IfoodPortalDeliveriesDistanceBandsResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    unit: str = "km"
    items: list[DistanceBandItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class DelayBandItem(BaseModel):
    band: str
    label: str
    orders_count: int = 0
    share_percent: Decimal | None = None


class DelayStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    delayed_orders: int = 0
    delay_known_orders: int = 0
    delay_rate_percent: Decimal | None = None


class DelayProductItem(BaseModel):
    label: str
    delayed_orders: int = 0
    delay_known_orders: int = 0
    delay_rate_percent: Decimal | None = None


class IfoodPortalDeliveriesDelaysResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    known_count: int = 0
    unknown_count: int = 0
    on_time_count: int = 0
    delayed_count: int = 0
    delay_rate_percent: Decimal | None = None
    avg_delay_seconds: Decimal | None = None
    median_delay_seconds: Decimal | None = None
    median_supported: bool = False
    bands: list[DelayBandItem] = Field(default_factory=list)
    by_store: list[DelayStoreItem] = Field(default_factory=list)
    by_logistics_product: list[DelayProductItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class FeeBreakdownItem(BaseModel):
    store_id: str | None = None
    store_name: str | None = None
    label: str | None = None
    band: str | None = None
    total: Decimal | None = None
    average: Decimal | None = None
    orders_with_fee: int = 0


class IfoodPortalDeliveriesFeesResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    label: str = "Taxa de entrega cobrada do cliente"
    total: Decimal | None = None
    average: Decimal | None = None
    median: Decimal | None = None
    median_supported: bool = False
    orders_with_fee: int = 0
    orders_without_fee: int = 0
    by_store: list[FeeBreakdownItem] = Field(default_factory=list)
    by_logistics_product: list[FeeBreakdownItem] = Field(default_factory=list)
    by_distance_band: list[FeeBreakdownItem] = Field(default_factory=list)
    disclaimer: str
    notes: str | None = None


class DeliveriesOrderItem(BaseModel):
    id: str
    ordered_at: datetime
    store_id: str
    store_name: str | None = None
    ifood_order_short_id: str
    ifood_order_uuid: str
    status: str
    logistics_product: str | None = None
    delivery_type: str | None = None
    delivery_responsibility: str | None = None
    distance_km: Decimal | None = None
    actual_delivery_seconds: int | None = None
    delivery_delay_seconds: int | None = None
    is_delayed: bool | None = None
    delivery_fee: Decimal | None = None
    customer_paid_total: Decimal
    last_import_id: str | None = None


class IfoodPortalDeliveriesOrdersResponse(BaseModel):
    has_data: bool = False
    total: int = 0
    limit: int = 20
    offset: int = 0
    items: list[DeliveriesOrderItem] = Field(default_factory=list)
    disclaimer: str
