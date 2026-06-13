from datetime import date

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rate_limit import limiter, token_or_ip_key
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.logistics import (
    CourierRankingResponse,
    DeliveryPerformanceResponse,
    LogisticsDashboardKpisResponse,
    LogisticsDeliveriesResponse,
    LogisticsOverviewResponse,
)
from app.services.delivery_service import DeliveryService

router = APIRouter(prefix="/logistics", tags=["logistics"])


@router.get("/overview", response_model=LogisticsOverviewResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def logistics_overview(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    origin_source: str | None = Query(
        default=None,
        description="ifood, accon (canal Accon), goomer ou none (sem origem)",
    ),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> LogisticsOverviewResponse:
    service = DeliveryService(session)
    payload = await service.get_logistics_overview(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        origin_source=origin_source,
    )
    return LogisticsOverviewResponse(**payload)


@router.get("/dashboard-kpis", response_model=LogisticsDashboardKpisResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def logistics_dashboard_kpis(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> LogisticsDashboardKpisResponse:
    service = DeliveryService(session)
    payload = await service.get_logistics_dashboard_kpis(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
    )
    return LogisticsDashboardKpisResponse(**payload)


@router.get("/delivery-performance", response_model=DeliveryPerformanceResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def logistics_delivery_performance(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    origin_source: str | None = Query(
        default=None,
        description="ifood, accon (canal Accon), goomer ou none (sem origem)",
    ),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> DeliveryPerformanceResponse:
    service = DeliveryService(session)
    payload = await service.get_delivery_performance(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        origin_source=origin_source,
    )
    return DeliveryPerformanceResponse(**payload)


@router.get("/couriers", response_model=CourierRankingResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def logistics_couriers(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    origin_source: str | None = Query(
        default=None,
        description="ifood, accon (canal Accon), goomer ou none (sem origem)",
    ),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> CourierRankingResponse:
    service = DeliveryService(session)
    payload = await service.get_courier_ranking(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        origin_source=origin_source,
    )
    return CourierRankingResponse(**payload)


@router.get("/deliveries", response_model=LogisticsDeliveriesResponse)
@limiter.limit("60/minute", key_func=token_or_ip_key)
async def logistics_deliveries(
    request: Request,
    response: Response,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    status: str | None = Query(default=None),
    courier_name: str | None = Query(default=None),
    origin_source: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> LogisticsDeliveriesResponse:
    service = DeliveryService(session)
    payload = await service.list_deliveries(
        tenant_id=user.tenant_id,
        start_date=start_date,
        end_date=end_date,
        status=status,
        courier_name=courier_name,
        origin_source=origin_source,
        page=page,
        page_size=page_size,
    )
    return LogisticsDeliveriesResponse(**payload)
