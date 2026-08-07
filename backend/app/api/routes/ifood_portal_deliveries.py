"""Rotas analytics de entregas iFood Portal (Story 7.1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_deliveries import (
    DeliveriesGroupItem,
    DeliveriesHourItem,
    DeliveriesOrderItem,
    DeliveriesStoreItem,
    DeliveriesTrendPoint,
    DeliveriesTypeItem,
    DeliveriesWeekdayItem,
    DelayBandItem,
    DelayProductItem,
    DelayStoreItem,
    DistanceBandItem,
    FeeBreakdownItem,
    FieldAvailability,
    IfoodPortalDeliveriesAvailabilityResponse,
    IfoodPortalDeliveriesByHourResponse,
    IfoodPortalDeliveriesByStoreResponse,
    IfoodPortalDeliveriesByWeekdayResponse,
    IfoodPortalDeliveriesDelaysResponse,
    IfoodPortalDeliveriesDistanceBandsResponse,
    IfoodPortalDeliveriesFeesResponse,
    IfoodPortalDeliveriesLogisticProductsResponse,
    IfoodPortalDeliveriesOrdersResponse,
    IfoodPortalDeliveriesSummaryResponse,
    IfoodPortalDeliveriesTrendResponse,
    IfoodPortalDeliveriesTypesResponse,
    OptionalMetric,
)
from app.services.ifood_portal_cancellation_analytics_service import parse_ordered_bound
from app.services.ifood_portal_delivery_analytics_service import (
    IfoodPortalDeliveryAnalyticsService,
)

router = APIRouter(prefix="/ifood-portal/deliveries", tags=["ifood-portal-deliveries"])


def _period(ordered_from: str | None, ordered_to: str | None):
    return (
        parse_ordered_bound(ordered_from, end_of_day=False),
        parse_ordered_bound(ordered_to, end_of_day=True),
    )


def _bool_query(raw: str | None, *, field: str) -> bool | None:
    if raw is None or raw == "":
        return None
    lowered = raw.strip().lower()
    if lowered in {"true", "1", "yes"}:
        return True
    if lowered in {"false", "0", "no"}:
        return False
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=f"{field} invalido. Use true/false.",
    )


def _common_kwargs(
    *,
    ordered_from: str | None,
    ordered_to: str | None,
    store_id: str | None,
    status_filter: str | None,
    delivery_type: str | None,
    logistics_product: str | None,
    delivery_responsibility: str | None,
    delay_known: str | None,
    is_delayed: str | None,
    has_distance: str | None,
) -> dict:
    o_from, o_to = _period(ordered_from, ordered_to)
    if delivery_responsibility and delivery_responsibility not in {
        "own",
        "ifood",
        "unknown",
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="delivery_responsibility invalido. Use own|ifood|unknown.",
        )
    return {
        "ordered_from": o_from,
        "ordered_to": o_to,
        "store_id": store_id,
        "status": status_filter,
        "delivery_type": delivery_type,
        "logistics_product": logistics_product,
        "delivery_responsibility": delivery_responsibility,
        "delay_known": _bool_query(delay_known, field="delay_known"),
        "is_delayed": _bool_query(is_delayed, field="is_delayed"),
        "has_distance": _bool_query(has_distance, field="has_distance"),
    }


def _q(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    delivery_responsibility: str | None = Query(default=None),
    delay_known: str | None = Query(default=None),
    is_delayed: str | None = Query(default=None),
    has_distance: str | None = Query(default=None),
) -> dict:
    return _common_kwargs(
        ordered_from=ordered_from,
        ordered_to=ordered_to,
        store_id=store_id,
        status_filter=status,
        delivery_type=delivery_type,
        logistics_product=logistics_product,
        delivery_responsibility=delivery_responsibility,
        delay_known=delay_known,
        is_delayed=is_delayed,
        has_distance=has_distance,
    )


@router.get("/availability", response_model=IfoodPortalDeliveriesAvailabilityResponse)
async def deliveries_availability(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesAvailabilityResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).availability(
        current_user, **params
    )
    return IfoodPortalDeliveriesAvailabilityResponse(
        **{**data, "fields": [FieldAvailability(**f) for f in data["fields"]]}
    )


@router.get("/summary", response_model=IfoodPortalDeliveriesSummaryResponse)
async def deliveries_summary(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesSummaryResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).summary(
        current_user, **params
    )
    for key in (
        "avg_distance_km",
        "avg_actual_delivery_seconds",
        "avg_delay_seconds",
        "delivery_fee_total",
        "avg_delivery_fee",
    ):
        if isinstance(data.get(key), dict):
            data[key] = OptionalMetric(**data[key])
    return IfoodPortalDeliveriesSummaryResponse(**data)


@router.get("/trend", response_model=IfoodPortalDeliveriesTrendResponse)
async def deliveries_trend(
    granularity: str | None = Query(default=None),
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesTrendResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).trend(
        current_user, granularity=granularity, **params
    )
    return IfoodPortalDeliveriesTrendResponse(
        has_data=data["has_data"],
        granularity=data["granularity"],
        points=[DeliveriesTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/logistic-products", response_model=IfoodPortalDeliveriesLogisticProductsResponse)
async def deliveries_logistic_products(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesLogisticProductsResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).logistic_products(
        current_user, **params
    )
    return IfoodPortalDeliveriesLogisticProductsResponse(
        has_data=data["has_data"],
        items=[DeliveriesGroupItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get("/types", response_model=IfoodPortalDeliveriesTypesResponse)
async def deliveries_types(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesTypesResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).types(current_user, **params)
    return IfoodPortalDeliveriesTypesResponse(
        has_data=data["has_data"],
        items=[DeliveriesTypeItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get("/by-hour", response_model=IfoodPortalDeliveriesByHourResponse)
async def deliveries_by_hour(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesByHourResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).by_hour(
        current_user, **params
    )
    return IfoodPortalDeliveriesByHourResponse(
        has_data=data["has_data"],
        timezone=data["timezone"],
        timezone_mode=data["timezone_mode"],
        items=[DeliveriesHourItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-weekday", response_model=IfoodPortalDeliveriesByWeekdayResponse)
async def deliveries_by_weekday(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesByWeekdayResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).by_weekday(
        current_user, **params
    )
    return IfoodPortalDeliveriesByWeekdayResponse(
        has_data=data["has_data"],
        timezone=data["timezone"],
        items=[DeliveriesWeekdayItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-store", response_model=IfoodPortalDeliveriesByStoreResponse)
async def deliveries_by_store(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesByStoreResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).by_store(
        current_user, **params
    )
    return IfoodPortalDeliveriesByStoreResponse(
        has_data=data["has_data"],
        items=[DeliveriesStoreItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/distance-bands", response_model=IfoodPortalDeliveriesDistanceBandsResponse)
async def deliveries_distance_bands(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesDistanceBandsResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).distance_bands(
        current_user, **params
    )
    return IfoodPortalDeliveriesDistanceBandsResponse(
        has_data=data["has_data"],
        available=data["available"],
        unit=data["unit"],
        items=[DistanceBandItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get("/delays", response_model=IfoodPortalDeliveriesDelaysResponse)
async def deliveries_delays(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesDelaysResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).delays(current_user, **params)
    return IfoodPortalDeliveriesDelaysResponse(
        has_data=data["has_data"],
        available=data["available"],
        known_count=data["known_count"],
        unknown_count=data["unknown_count"],
        on_time_count=data["on_time_count"],
        delayed_count=data["delayed_count"],
        delay_rate_percent=data["delay_rate_percent"],
        avg_delay_seconds=data["avg_delay_seconds"],
        median_delay_seconds=data["median_delay_seconds"],
        median_supported=data["median_supported"],
        bands=[DelayBandItem(**b) for b in data["bands"]],
        by_store=[DelayStoreItem(**s) for s in data["by_store"]],
        by_logistics_product=[DelayProductItem(**p) for p in data["by_logistics_product"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get("/fees", response_model=IfoodPortalDeliveriesFeesResponse)
async def deliveries_fees(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesFeesResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).fees(current_user, **params)
    return IfoodPortalDeliveriesFeesResponse(
        has_data=data["has_data"],
        available=data["available"],
        label=data["label"],
        total=data.get("total"),
        average=data.get("average"),
        median=data.get("median"),
        median_supported=data.get("median_supported", False),
        orders_with_fee=data["orders_with_fee"],
        orders_without_fee=data["orders_without_fee"],
        by_store=[FeeBreakdownItem(**i) for i in data["by_store"]],
        by_logistics_product=[FeeBreakdownItem(**i) for i in data["by_logistics_product"]],
        by_distance_band=[FeeBreakdownItem(**i) for i in data["by_distance_band"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get("/orders", response_model=IfoodPortalDeliveriesOrdersResponse)
async def deliveries_orders(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_DELIVERIES)),
) -> IfoodPortalDeliveriesOrdersResponse:
    data = await IfoodPortalDeliveryAnalyticsService(session).orders(
        current_user, limit=limit, offset=offset, **params
    )
    return IfoodPortalDeliveriesOrdersResponse(
        has_data=data["has_data"],
        total=data["total"],
        limit=data["limit"],
        offset=data["offset"],
        items=[DeliveriesOrderItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )
