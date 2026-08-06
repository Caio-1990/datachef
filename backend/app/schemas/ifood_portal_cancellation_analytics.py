"""Schemas analytics cancelamentos iFood Portal (Story 6.2)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class IfoodPortalCancellationSummaryResponse(BaseModel):
    has_data: bool = False
    period_dimension: str = "ordered_at"
    ordered_from: datetime | None = None
    ordered_to: datetime | None = None
    store_id: str | None = None
    disclaimer: str

    occurrences_count: int = 0
    distinct_linked_affected_orders: int = 0
    estimated_distinct_unresolved_keys: int = 0
    cancelled_value_total: Decimal = Decimal("0")
    average_value_per_occurrence: Decimal | None = None

    total_cancellations: int = 0
    partial_cancellations: int = 0
    unknown_type_cancellations: int = 0

    total_orders: int = 0
    cancellation_rate_percent: Decimal | None = None

    exact_count: int = 0
    time_window_count: int = 0
    unresolved_count: int = 0
    linked_count: int = 0
    linked_percent: Decimal | None = None

    contestable_count: int = 0
    non_contestable_count: int = 0
    contestability_unknown_count: int = 0
    contestable_percent: Decimal | None = None
    due_soon_count: int = 0
    expired_count: int = 0

    distinct_reasons_count: int = 0
    stores_with_cancellations: int = 0

    notes: str = (
        "Taxa = pedidos distintos vinculados com cancelamento / pedidos totais (ordered_at). "
        "Unresolved nao entra no numerador. "
        "Valor = SUM(cancellation_value_with_delivery). "
        "Nao representa perda liquida nem ressarcimento."
    )


class IfoodPortalCancellationTrendPoint(BaseModel):
    period_start: date
    period_label: str
    occurrences_count: int = 0
    distinct_linked_affected_orders: int = 0
    cancelled_value_total: Decimal = Decimal("0")
    total_orders: int = 0
    cancellation_rate_percent: Decimal | None = None
    total_cancellations: int = 0
    partial_cancellations: int = 0
    contestable_count: int = 0
    unresolved_count: int = 0


class IfoodPortalCancellationTrendResponse(BaseModel):
    has_data: bool = False
    granularity: str = "day"
    points: list[IfoodPortalCancellationTrendPoint] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalCancellationReasonItem(BaseModel):
    reason: str
    occurrences_count: int
    distinct_linked_affected_orders: int
    cancelled_value_total: Decimal
    percent_of_occurrences: Decimal | None = None
    percent_of_value: Decimal | None = None
    total_cancellations: int = 0
    partial_cancellations: int = 0
    contestable_count: int = 0
    unresolved_count: int = 0


class IfoodPortalCancellationReasonsResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalCancellationReasonItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalCancellationOriginItem(BaseModel):
    origin: str
    occurrences_count: int
    distinct_linked_affected_orders: int
    cancelled_value_total: Decimal
    percent_of_occurrences: Decimal | None = None
    contestable_count: int = 0


class IfoodPortalCancellationOriginsResponse(BaseModel):
    has_data: bool = False
    available: bool = False
    items: list[IfoodPortalCancellationOriginItem] = Field(default_factory=list)
    disclaimer: str
    notes: str = "Origem vazia/nula nao inventada. available=false se nenhum origin preenchido."


class IfoodPortalCancellationMatchingGroup(BaseModel):
    match_method: str
    label: str
    occurrences_count: int
    percent_of_occurrences: Decimal | None = None
    cancelled_value_total: Decimal
    distinct_linked_affected_orders: int = 0


class IfoodPortalCancellationMatchingResponse(BaseModel):
    has_data: bool = False
    groups: list[IfoodPortalCancellationMatchingGroup] = Field(default_factory=list)
    linked_count: int = 0
    unresolved_count: int = 0
    disclaimer: str


class IfoodPortalCancellationContestabilityResponse(BaseModel):
    has_data: bool = False
    contestable_count: int = 0
    non_contestable_count: int = 0
    unknown_count: int = 0
    contestable_value: Decimal = Decimal("0")
    non_contestable_value: Decimal = Decimal("0")
    unknown_value: Decimal = Decimal("0")
    due_soon_count: int = 0
    expired_count: int = 0
    future_count: int = 0
    no_deadline_count: int = 0
    due_soon_days: int = 3
    by_contest_status: list[dict[str, int | str | Decimal]] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalCancellationStoreItem(BaseModel):
    store_id: str
    store_name: str | None = None
    store_is_active: bool | None = None
    occurrences_count: int
    distinct_linked_affected_orders: int
    total_orders: int
    cancellation_rate_percent: Decimal | None = None
    cancelled_value_total: Decimal
    average_value: Decimal | None = None
    contestable_count: int = 0
    unresolved_count: int = 0


class IfoodPortalCancellationByStoreResponse(BaseModel):
    has_data: bool = False
    items: list[IfoodPortalCancellationStoreItem] = Field(default_factory=list)
    disclaimer: str


class IfoodPortalCancellationEntryItem(BaseModel):
    id: str
    ordered_at: datetime
    cancelled_at: datetime | None = None
    store_id: str
    store_name: str | None = None
    ifood_order_short_id: str
    ifood_order_uuid: str | None = None
    cancellation_type: str
    order_status: str
    cancellation_reason: str
    cancellation_origin: str | None = None
    cancelled_value: Decimal
    match_method: str
    match_method_label: str
    match_time_difference_seconds: int | None = None
    is_contestable: bool | None = None
    contest_deadline: date | None = None
    contest_deadline_bucket: str | None = None
    contest_status: str | None = None
    import_id: str


class IfoodPortalCancellationEntriesResponse(BaseModel):
    entries: list[IfoodPortalCancellationEntryItem]
    total: int
    limit: int
    offset: int
    has_data: bool = False
    disclaimer: str
