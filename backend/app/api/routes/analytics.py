from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rate_limit import limiter, token_or_ip_key
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.analytics import (
    CancellationsAnalyticsResponse,
    DashboardOverviewResponse,
    OrdersSummaryResponse,
    PerformanceAnalyticsResponse,
    RevenueByMonthResponse,
    RevenueByPeriodResponse,
    SalesAnalyticsResponse,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(tags=["analytics"])


@router.get("/dashboard/overview", response_model=DashboardOverviewResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def dashboard_overview(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    status: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> DashboardOverviewResponse:
    service = AnalyticsService(session)
    payload = await service.get_dashboard_overview(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        status=status,
    )
    return DashboardOverviewResponse(**payload)


@router.get("/orders/summary", response_model=OrdersSummaryResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def orders_summary(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    group_by: str = Query(default="day", pattern="^(day|hour)$"),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> OrdersSummaryResponse:
    service = AnalyticsService(session)
    payload = await service.get_orders_summary(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        group_by=group_by,
    )
    return OrdersSummaryResponse(**payload)


@router.get("/analytics/revenue-by-period", response_model=RevenueByPeriodResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_revenue_by_period(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    group_by: str = Query(default="week", pattern="^(day|week)$"),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> RevenueByPeriodResponse:
    service = AnalyticsService(session)
    payload = await service.get_revenue_by_period(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        group_by=group_by,
    )
    return RevenueByPeriodResponse(**payload)


@router.get("/analytics/revenue-by-month", response_model=RevenueByMonthResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_revenue_by_month(
    request: Request,
    response: Response,
    months: int = Query(default=6, ge=1, le=36),
    source: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> RevenueByMonthResponse:
    service = AnalyticsService(session)
    payload = await service.get_revenue_by_month(
        tenant_id=user.tenant_id,
        source=source,
        months=months,
    )
    return RevenueByMonthResponse(**payload)


@router.get("/analytics/sales", response_model=SalesAnalyticsResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_sales(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    top_n: int = Query(default=10, ge=1, le=20),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> SalesAnalyticsResponse:
    service = AnalyticsService(session)
    payload = await service.get_sales_analytics(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        top_n=top_n,
    )
    return SalesAnalyticsResponse(**payload)


@router.get("/analytics/cancellations", response_model=CancellationsAnalyticsResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_cancellations(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    group_by: str = Query(default="day", pattern="^(day|week)$"),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> CancellationsAnalyticsResponse:
    service = AnalyticsService(session)
    payload = await service.get_cancellations_analytics(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        group_by=group_by,
    )
    return CancellationsAnalyticsResponse(**payload)


@router.get("/analytics/table-heatmap")
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_table_heatmap(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> list[dict[str, float | int]]:
    """
    Dados agregados por mesa (pedidos Saipos presencial com `table_number`) para mapa de calor do salão.
    """
    service = AnalyticsService(session)
    return await service.get_table_heatmap(tenant_id=user.tenant_id, start_date=start_date, end_date=end_date)


@router.get("/analytics/performance", response_model=PerformanceAnalyticsResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def analytics_performance(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    source: str | None = Query(default=None),
    hour_from: int | None = Query(default=None, ge=0, le=23),
    hour_to: int | None = Query(default=None, ge=0, le=23),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> PerformanceAnalyticsResponse:
    service = AnalyticsService(session)
    payload = await service.get_performance_analytics(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        source=source,
        hour_from=hour_from,
        hour_to=hour_to,
    )
    return PerformanceAnalyticsResponse(**payload)
