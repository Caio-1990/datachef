"""Rotas analytics de promoções iFood Portal (Story 8.1)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_promotions import (
    ComparisonGroup,
    FieldAvailability,
    FinancialCompositionItem,
    IfoodPortalPromotionsAvailabilityResponse,
    IfoodPortalPromotionsByHourResponse,
    IfoodPortalPromotionsByStoreResponse,
    IfoodPortalPromotionsByWeekdayResponse,
    IfoodPortalPromotionsComparisonResponse,
    IfoodPortalPromotionsFinancialCompositionResponse,
    IfoodPortalPromotionsOrdersResponse,
    IfoodPortalPromotionsSummaryResponse,
    IfoodPortalPromotionsTrendResponse,
    IfoodPortalPromotionsTypesResponse,
    PromotionsFinancialBlock,
    PromotionsHourItem,
    PromotionsOrderItem,
    PromotionsOrdersBlock,
    PromotionsStoreItem,
    PromotionsTrendPoint,
    PromotionsWeekdayItem,
)
from app.services.ifood_portal_promotion_analytics_service import (
    IfoodPortalPromotionAnalyticsService,
)

router = APIRouter(prefix="/ifood-portal/promotions", tags=["ifood-portal-promotions"])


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


def _q(
    month_from: str = Query(..., description="YYYY-MM"),
    month_to: str = Query(..., description="YYYY-MM"),
    store_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    is_promoted: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
) -> dict:
    return {
        "month_from": month_from,
        "month_to": month_to,
        "store_id": store_id,
        "status": status,
        "is_promoted": _bool_query(is_promoted, field="is_promoted"),
        "sales_channel": sales_channel,
    }


@router.get("/availability", response_model=IfoodPortalPromotionsAvailabilityResponse)
async def promotions_availability(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsAvailabilityResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).availability(
        current_user, **params
    )
    return IfoodPortalPromotionsAvailabilityResponse(
        **{**data, "fields": [FieldAvailability(**f) for f in data["fields"]]}
    )


@router.get("/summary", response_model=IfoodPortalPromotionsSummaryResponse)
async def promotions_summary(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsSummaryResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).summary(
        current_user, **params
    )
    return IfoodPortalPromotionsSummaryResponse(
        has_data=data["has_data"],
        has_orders=data["has_orders"],
        month_from=data["month_from"],
        month_to=data["month_to"],
        store_id=data["store_id"],
        disclaimer=data["disclaimer"],
        causal_inference=data["causal_inference"],
        orders=PromotionsOrdersBlock(**data["orders"]),
        financial=PromotionsFinancialBlock(**data["financial"]),
        notes=data.get("notes"),
    )


@router.get("/trend", response_model=IfoodPortalPromotionsTrendResponse)
async def promotions_trend(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsTrendResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).trend(
        current_user, **params
    )
    return IfoodPortalPromotionsTrendResponse(
        has_data=data["has_data"],
        granularity=data["granularity"],
        points=[PromotionsTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
        causal_inference=data["causal_inference"],
    )


@router.get("/by-store", response_model=IfoodPortalPromotionsByStoreResponse)
async def promotions_by_store(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsByStoreResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).by_store(
        current_user, **params
    )
    return IfoodPortalPromotionsByStoreResponse(
        has_data=data["has_data"],
        items=[PromotionsStoreItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        causal_inference=data["causal_inference"],
    )


@router.get("/types", response_model=IfoodPortalPromotionsTypesResponse)
async def promotions_types(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsTypesResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).types(
        current_user, **params
    )
    return IfoodPortalPromotionsTypesResponse(**data)


@router.get("/by-hour", response_model=IfoodPortalPromotionsByHourResponse)
async def promotions_by_hour(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsByHourResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).by_hour(
        current_user, **params
    )
    return IfoodPortalPromotionsByHourResponse(
        has_data=data["has_data"],
        timezone=data["timezone"],
        timezone_mode=data["timezone_mode"],
        items=[PromotionsHourItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        causal_inference=data["causal_inference"],
    )


@router.get("/by-weekday", response_model=IfoodPortalPromotionsByWeekdayResponse)
async def promotions_by_weekday(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsByWeekdayResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).by_weekday(
        current_user, **params
    )
    return IfoodPortalPromotionsByWeekdayResponse(
        has_data=data["has_data"],
        timezone=data["timezone"],
        items=[PromotionsWeekdayItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        causal_inference=data["causal_inference"],
    )


@router.get("/comparison", response_model=IfoodPortalPromotionsComparisonResponse)
async def promotions_comparison(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsComparisonResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).comparison(
        current_user, **params
    )
    return IfoodPortalPromotionsComparisonResponse(
        has_data=data["has_data"],
        with_promotion=ComparisonGroup(**data["with_promotion"]),
        without_promotion=ComparisonGroup(**data["without_promotion"]),
        causal_inference=data["causal_inference"],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
    )


@router.get(
    "/financial-composition",
    response_model=IfoodPortalPromotionsFinancialCompositionResponse,
)
async def promotions_financial_composition(
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsFinancialCompositionResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).financial_composition(
        current_user, **params
    )
    return IfoodPortalPromotionsFinancialCompositionResponse(
        has_data=data["has_data"],
        items=[FinancialCompositionItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
        notes=data.get("notes"),
        financial_entries_link=data["financial_entries_link"],
    )


@router.get("/orders", response_model=IfoodPortalPromotionsOrdersResponse)
async def promotions_orders(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    params: dict = Depends(_q),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_PROMOTIONS)),
) -> IfoodPortalPromotionsOrdersResponse:
    data = await IfoodPortalPromotionAnalyticsService(session).orders(
        current_user, limit=limit, offset=offset, **params
    )
    return IfoodPortalPromotionsOrdersResponse(
        has_data=data["has_data"],
        total=data["total"],
        limit=data["limit"],
        offset=data["offset"],
        items=[PromotionsOrderItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )
