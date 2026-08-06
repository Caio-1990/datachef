"""Rotas analíticas financeiras iFood Portal (Story 5.2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_financial_analytics import (
    IfoodPortalFinancialCompositionResponse,
    IfoodPortalFinancialEntriesResponse,
    IfoodPortalFinancialEntryItem,
    IfoodPortalFinancialCompositionItem,
    IfoodPortalFinancialSummaryResponse,
    IfoodPortalFinancialTrendPoint,
    IfoodPortalFinancialTrendResponse,
    IfoodPortalUnclassifiedGroup,
    IfoodPortalUnclassifiedSummaryResponse,
)
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
    parse_competence_bound,
)

router = APIRouter(prefix="/ifood-portal/financial", tags=["ifood-portal-financial"])


def _competence_params(
    competence_from: str | None,
    competence_to: str | None,
):
    return parse_competence_bound(competence_from), parse_competence_bound(competence_to)


@router.get("/summary", response_model=IfoodPortalFinancialSummaryResponse)
async def financial_summary(
    competence_from: str | None = Query(default=None),
    competence_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_FINANCIAL)),
) -> IfoodPortalFinancialSummaryResponse:
    c_from, c_to = _competence_params(competence_from, competence_to)
    data = await IfoodPortalFinancialAnalyticsService(session).summary(
        current_user,
        competence_from=c_from,
        competence_to=c_to,
        store_id=store_id,
    )
    return IfoodPortalFinancialSummaryResponse(**data)


@router.get("/composition", response_model=IfoodPortalFinancialCompositionResponse)
async def financial_composition(
    competence_from: str | None = Query(default=None),
    competence_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_FINANCIAL)),
) -> IfoodPortalFinancialCompositionResponse:
    c_from, c_to = _competence_params(competence_from, competence_to)
    data = await IfoodPortalFinancialAnalyticsService(session).composition(
        current_user,
        competence_from=c_from,
        competence_to=c_to,
        store_id=store_id,
    )
    return IfoodPortalFinancialCompositionResponse(
        has_data=data["has_data"],
        items=[IfoodPortalFinancialCompositionItem(**i) for i in data["items"]],
        total_abs=data["total_abs"],
        financial_inflows=data["financial_inflows"],
        disclaimer=data["disclaimer"],
    )


@router.get("/trend", response_model=IfoodPortalFinancialTrendResponse)
async def financial_trend(
    competence_from: str | None = Query(default=None),
    competence_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    group_by: str = Query(default="competence"),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_FINANCIAL)),
) -> IfoodPortalFinancialTrendResponse:
    c_from, c_to = _competence_params(competence_from, competence_to)
    data = await IfoodPortalFinancialAnalyticsService(session).trend(
        current_user,
        competence_from=c_from,
        competence_to=c_to,
        store_id=store_id,
        group_by=group_by,
    )
    return IfoodPortalFinancialTrendResponse(
        has_data=data["has_data"],
        group_by=data["group_by"],
        points=[IfoodPortalFinancialTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/entries", response_model=IfoodPortalFinancialEntriesResponse)
async def financial_entries(
    competence_from: str | None = Query(default=None),
    competence_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    order_link_status: str | None = Query(default=None),
    entry_type: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_FINANCIAL)),
) -> IfoodPortalFinancialEntriesResponse:
    c_from, c_to = _competence_params(competence_from, competence_to)
    data = await IfoodPortalFinancialAnalyticsService(session).list_entries(
        current_user,
        competence_from=c_from,
        competence_to=c_to,
        store_id=store_id,
        category=category,
        order_link_status=order_link_status,
        entry_type=entry_type,
        limit=limit,
        offset=offset,
    )
    return IfoodPortalFinancialEntriesResponse(
        entries=[IfoodPortalFinancialEntryItem(**e) for e in data["entries"]],
        total=data["total"],
        limit=data["limit"],
        offset=data["offset"],
        has_data=data["has_data"],
        disclaimer=data["disclaimer"],
    )


@router.get("/unclassified-summary", response_model=IfoodPortalUnclassifiedSummaryResponse)
async def financial_unclassified_summary(
    competence_from: str | None = Query(default=None),
    competence_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_FINANCIAL)),
) -> IfoodPortalUnclassifiedSummaryResponse:
    c_from, c_to = _competence_params(competence_from, competence_to)
    data = await IfoodPortalFinancialAnalyticsService(session).unclassified_summary(
        current_user,
        competence_from=c_from,
        competence_to=c_to,
        store_id=store_id,
    )
    return IfoodPortalUnclassifiedSummaryResponse(
        has_data=data["has_data"],
        groups=[IfoodPortalUnclassifiedGroup(**g) for g in data["groups"]],
        total_entries=data["total_entries"],
        net_amount=data["net_amount"],
        disclaimer=data["disclaimer"],
    )
