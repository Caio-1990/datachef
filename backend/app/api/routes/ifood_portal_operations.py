"""Rotas analíticas de operação iFood Portal (Story 4.2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_operations_analytics import (
    IfoodPortalOperationsByHourResponse,
    IfoodPortalOperationsByStoreResponse,
    IfoodPortalOperationsByWeekdayResponse,
    IfoodPortalOperationsChannelsResponse,
    IfoodPortalOperationsChannelItem,
    IfoodPortalOperationsDeliveryItem,
    IfoodPortalOperationsDeliveryResponse,
    IfoodPortalOperationsHourItem,
    IfoodPortalOperationsOrderItem,
    IfoodPortalOperationsOrdersResponse,
    IfoodPortalOperationsPaymentItem,
    IfoodPortalOperationsPaymentsResponse,
    IfoodPortalOperationsPromotionsResponse,
    IfoodPortalOperationsStatusItem,
    IfoodPortalOperationsStatusesResponse,
    IfoodPortalOperationsStoreItem,
    IfoodPortalOperationsSummaryResponse,
    IfoodPortalOperationsTrendPoint,
    IfoodPortalOperationsTrendResponse,
    IfoodPortalOperationsWeekdayItem,
)
from app.services.ifood_portal_cancellation_analytics_service import parse_ordered_bound
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)

router = APIRouter(prefix="/ifood-portal/operations", tags=["ifood-portal-operations"])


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
    sales_channel: str | None,
    delivery_type: str | None,
    logistics_product: str | None,
    payment_method: str | None,
    is_promoted: str | None,
    is_cancelled: str | None,
) -> dict:
    o_from, o_to = _period(ordered_from, ordered_to)
    return {
        "ordered_from": o_from,
        "ordered_to": o_to,
        "store_id": store_id,
        "status": status_filter,
        "sales_channel": sales_channel,
        "delivery_type": delivery_type,
        "logistics_product": logistics_product,
        "payment_method": payment_method,
        "is_promoted": _bool_query(is_promoted, field="is_promoted"),
        "is_cancelled": _bool_query(is_cancelled, field="is_cancelled"),
    }


@router.get("/summary", response_model=IfoodPortalOperationsSummaryResponse)
async def operations_summary(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsSummaryResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).summary(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsSummaryResponse(**data)


@router.get("/trend", response_model=IfoodPortalOperationsTrendResponse)
async def operations_trend(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    granularity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsTrendResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).trend(
        current_user,
        granularity=granularity,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsTrendResponse(
        has_data=data["has_data"],
        granularity=data["granularity"],
        points=[IfoodPortalOperationsTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/statuses", response_model=IfoodPortalOperationsStatusesResponse)
async def operations_statuses(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsStatusesResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).statuses(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsStatusesResponse(
        has_data=data["has_data"],
        items=[IfoodPortalOperationsStatusItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-hour", response_model=IfoodPortalOperationsByHourResponse)
async def operations_by_hour(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsByHourResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).by_hour(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsByHourResponse(
        has_data=data["has_data"],
        timezone_mode=data["timezone_mode"],
        timezone_note=data["timezone_note"],
        items=[IfoodPortalOperationsHourItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-weekday", response_model=IfoodPortalOperationsByWeekdayResponse)
async def operations_by_weekday(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsByWeekdayResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).by_weekday(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsByWeekdayResponse(
        has_data=data["has_data"],
        items=[IfoodPortalOperationsWeekdayItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-store", response_model=IfoodPortalOperationsByStoreResponse)
async def operations_by_store(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsByStoreResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).by_store(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsByStoreResponse(
        has_data=data["has_data"],
        items=[IfoodPortalOperationsStoreItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/channels", response_model=IfoodPortalOperationsChannelsResponse)
async def operations_channels(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsChannelsResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).channels(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsChannelsResponse(
        has_data=data["has_data"],
        available=data["available"],
        items=[IfoodPortalOperationsChannelItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/delivery", response_model=IfoodPortalOperationsDeliveryResponse)
async def operations_delivery(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsDeliveryResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).delivery(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsDeliveryResponse(
        has_data=data["has_data"],
        by_logistics_product=[
            IfoodPortalOperationsDeliveryItem(**i) for i in data["by_logistics_product"]
        ],
        by_delivery_type=[
            IfoodPortalOperationsDeliveryItem(**i) for i in data["by_delivery_type"]
        ],
        disclaimer=data["disclaimer"],
    )


@router.get("/payments", response_model=IfoodPortalOperationsPaymentsResponse)
async def operations_payments(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsPaymentsResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).payments(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsPaymentsResponse(
        has_data=data["has_data"],
        items=[IfoodPortalOperationsPaymentItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/promotions", response_model=IfoodPortalOperationsPromotionsResponse)
async def operations_promotions(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsPromotionsResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).promotions(
        current_user,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsPromotionsResponse(**data)


@router.get("/orders", response_model=IfoodPortalOperationsOrdersResponse)
async def operations_orders(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
    delivery_type: str | None = Query(default=None),
    logistics_product: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    is_cancelled: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OPERATIONS)),
) -> IfoodPortalOperationsOrdersResponse:
    data = await IfoodPortalOperationsAnalyticsService(session).list_orders(
        current_user,
        limit=limit,
        offset=offset,
        **_common_kwargs(
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_id=store_id,
            status_filter=status,
            sales_channel=sales_channel,
            delivery_type=delivery_type,
            logistics_product=logistics_product,
            payment_method=payment_method,
            is_promoted=is_promoted,
            is_cancelled=is_cancelled,
        ),
    )
    return IfoodPortalOperationsOrdersResponse(
        orders=[IfoodPortalOperationsOrderItem(**o) for o in data["orders"]],
        total=data["total"],
        limit=data["limit"],
        offset=data["offset"],
        has_data=data["has_data"],
        disclaimer=data["disclaimer"],
    )
