import uuid

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration_sync_log import IntegrationSyncLogORM, IntegrationSyncStatus
from app.models.order_enums import OrderSource


class IntegrationSyncLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        tenant_id: str,
        source: OrderSource,
        status: IntegrationSyncStatus,
        error_message: str | None,
        orders_processed: int,
    ) -> None:
        self.session.add(
            IntegrationSyncLogORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                source=source,
                status=status,
                error_message=error_message,
                orders_processed=orders_processed,
            )
        )
        await self.session.flush()

    async def sum_orders_processed_since(
        self,
        *,
        tenant_id: str,
        source: OrderSource,
        since: datetime,
    ) -> int:
        stmt = select(func.coalesce(func.sum(IntegrationSyncLogORM.orders_processed), 0)).where(
            IntegrationSyncLogORM.tenant_id == tenant_id,
            IntegrationSyncLogORM.source == source,
            IntegrationSyncLogORM.synced_at >= since,
            IntegrationSyncLogORM.status == IntegrationSyncStatus.SUCCESS,
        )
        total = (await self.session.execute(stmt)).scalar_one()
        return int(total or 0)
