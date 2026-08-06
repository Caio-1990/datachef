"""Rotas analíticas de cancelamentos iFood Portal (Story 6.2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_cancellation_analytics import (
    IfoodPortalCancellationByStoreResponse,
    IfoodPortalCancellationContestabilityResponse,
    IfoodPortalCancellationEntriesResponse,
    IfoodPortalCancellationEntryItem,
    IfoodPortalCancellationMatchingGroup,
    IfoodPortalCancellationMatchingResponse,
    IfoodPortalCancellationOriginItem,
    IfoodPortalCancellationOriginsResponse,
    IfoodPortalCancellationReasonItem,
    IfoodPortalCancellationReasonsResponse,
    IfoodPortalCancellationStoreItem,
    IfoodPortalCancellationSummaryResponse,
    IfoodPortalCancellationTrendPoint,
    IfoodPortalCancellationTrendResponse,
)
from app.services.ifood_portal_cancellation_analytics_service import (
    IfoodPortalCancellationAnalyticsService,
    parse_ordered_bound,
)

router = APIRouter(prefix="/ifood-portal/cancellations", tags=["ifood-portal-cancellations"])


def _period_params(ordered_from: str | None, ordered_to: str | None):
    return (
        parse_ordered_bound(ordered_from, end_of_day=False),
        parse_ordered_bound(ordered_to, end_of_day=True),
    )


def _bool_query(raw: str | None) -> bool | None:
    if raw is None or raw == "":
        return None
    lowered = raw.strip().lower()
    if lowered in {"true", "1", "yes"}:
        return True
    if lowered in {"false", "0", "no"}:
        return False
    from fastapi import HTTPException, status

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="is_contestable invalido. Use true/false.",
    )


@router.get("/summary", response_model=IfoodPortalCancellationSummaryResponse)
async def cancellations_summary(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationSummaryResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).summary(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationSummaryResponse(**data)


@router.get("/trend", response_model=IfoodPortalCancellationTrendResponse)
async def cancellations_trend(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationTrendResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).trend(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationTrendResponse(
        has_data=data["has_data"],
        granularity=data["granularity"],
        points=[IfoodPortalCancellationTrendPoint(**p) for p in data["points"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/reasons", response_model=IfoodPortalCancellationReasonsResponse)
async def cancellations_reasons(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationReasonsResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).reasons(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationReasonsResponse(
        has_data=data["has_data"],
        items=[IfoodPortalCancellationReasonItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/origins", response_model=IfoodPortalCancellationOriginsResponse)
async def cancellations_origins(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationOriginsResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).origins(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationOriginsResponse(
        has_data=data["has_data"],
        available=data["available"],
        items=[IfoodPortalCancellationOriginItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/matching", response_model=IfoodPortalCancellationMatchingResponse)
async def cancellations_matching(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationMatchingResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).matching(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationMatchingResponse(
        has_data=data["has_data"],
        groups=[IfoodPortalCancellationMatchingGroup(**g) for g in data["groups"]],
        linked_count=data["linked_count"],
        unresolved_count=data["unresolved_count"],
        disclaimer=data["disclaimer"],
    )


@router.get("/contestability", response_model=IfoodPortalCancellationContestabilityResponse)
async def cancellations_contestability(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationContestabilityResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).contestability(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationContestabilityResponse(**data)


@router.get("/by-store", response_model=IfoodPortalCancellationByStoreResponse)
async def cancellations_by_store(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationByStoreResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).by_store(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
    )
    return IfoodPortalCancellationByStoreResponse(
        has_data=data["has_data"],
        items=[IfoodPortalCancellationStoreItem(**i) for i in data["items"]],
        disclaimer=data["disclaimer"],
    )


@router.get("/entries", response_model=IfoodPortalCancellationEntriesResponse)
async def cancellations_entries(
    ordered_from: str | None = Query(default=None),
    ordered_to: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    cancellation_type: str | None = Query(default=None),
    match_method: str | None = Query(default=None),
    is_contestable: str | None = Query(default=None),
    contest_status: str | None = Query(default=None),
    reason: str | None = Query(default=None),
    origin: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_CANCELLATIONS)),
) -> IfoodPortalCancellationEntriesResponse:
    o_from, o_to = _period_params(ordered_from, ordered_to)
    data = await IfoodPortalCancellationAnalyticsService(session).list_entries(
        current_user,
        ordered_from=o_from,
        ordered_to=o_to,
        store_id=store_id,
        cancellation_type=cancellation_type,
        match_method=match_method,
        is_contestable=_bool_query(is_contestable),
        contest_status=contest_status,
        reason=reason,
        origin=origin,
        limit=limit,
        offset=offset,
    )
    return IfoodPortalCancellationEntriesResponse(
        entries=[IfoodPortalCancellationEntryItem(**e) for e in data["entries"]],
        total=data["total"],
        limit=data["limit"],
        offset=data["offset"],
        has_data=data["has_data"],
        disclaimer=data["disclaimer"],
    )
