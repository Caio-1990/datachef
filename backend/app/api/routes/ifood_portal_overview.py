"""Rotas Visão Geral consolidada iFood Portal (Story 4.3)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_overview import (
    IfoodPortalOverviewAttentionResponse,
    IfoodPortalOverviewByStoreResponse,
    IfoodPortalOverviewSummaryResponse,
    IfoodPortalOverviewTrendResponse,
    OverviewAttentionItem,
    OverviewStoreItem,
    OverviewTrendPoint,
)
from app.services.ifood_portal_overview_service import IfoodPortalOverviewService

router = APIRouter(prefix="/ifood-portal/overview", tags=["ifood-portal-overview"])


@router.get("/summary", response_model=IfoodPortalOverviewSummaryResponse)
async def overview_summary(
    month_from: str = Query(..., description="YYYY-MM"),
    month_to: str = Query(..., description="YYYY-MM"),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OVERVIEW)),
) -> IfoodPortalOverviewSummaryResponse:
    data = await IfoodPortalOverviewService(session).summary(
        current_user,
        month_from=month_from,
        month_to=month_to,
        store_id=store_id,
    )
    return IfoodPortalOverviewSummaryResponse(**data)


@router.get("/trend", response_model=IfoodPortalOverviewTrendResponse)
async def overview_trend(
    month_from: str = Query(...),
    month_to: str = Query(...),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OVERVIEW)),
) -> IfoodPortalOverviewTrendResponse:
    data = await IfoodPortalOverviewService(session).trend(
        current_user,
        month_from=month_from,
        month_to=month_to,
        store_id=store_id,
    )
    return IfoodPortalOverviewTrendResponse(
        has_data=data["has_data"],
        granularity=data["granularity"],
        points=[OverviewTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/by-store", response_model=IfoodPortalOverviewByStoreResponse)
async def overview_by_store(
    month_from: str = Query(...),
    month_to: str = Query(...),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OVERVIEW)),
) -> IfoodPortalOverviewByStoreResponse:
    data = await IfoodPortalOverviewService(session).by_store(
        current_user,
        month_from=month_from,
        month_to=month_to,
        store_id=store_id,
    )
    return IfoodPortalOverviewByStoreResponse(
        has_data=data["has_data"],
        items=[OverviewStoreItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/attention", response_model=IfoodPortalOverviewAttentionResponse)
async def overview_attention(
    month_from: str = Query(...),
    month_to: str = Query(...),
    store_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_OVERVIEW)),
) -> IfoodPortalOverviewAttentionResponse:
    data = await IfoodPortalOverviewService(session).attention(
        current_user,
        month_from=month_from,
        month_to=month_to,
        store_id=store_id,
    )
    return IfoodPortalOverviewAttentionResponse(
        has_data=data["has_data"],
        items=[OverviewAttentionItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )
