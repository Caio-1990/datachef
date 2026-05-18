from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLogORM
from app.models.delivery import DeliveryORM
from app.models.integration_sync_log import IntegrationSyncLogORM
from app.models.order import OrderORM
from app.models.order_item import OrderItemORM
from app.models.order_status_history import OrderStatusHistoryORM
from app.models.revoked_token import RevokedTokenORM
from app.models.tenant import TenantORM
from app.models.user_account import UserAccountORM


class TenantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, tenant_id: str) -> TenantORM | None:
        result = await self.session.execute(select(TenantORM).where(TenantORM.id == tenant_id))
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> TenantORM | None:
        result = await self.session.execute(select(TenantORM).where(TenantORM.slug == slug))
        return result.scalar_one_or_none()

    async def list_all(self) -> list[TenantORM]:
        result = await self.session.execute(select(TenantORM).order_by(TenantORM.name))
        return list(result.scalars().all())

    async def create(self, *, name: str, slug: str) -> TenantORM:
        tenant = TenantORM(name=name, slug=slug)
        self.session.add(tenant)
        await self.session.flush()
        await self.session.refresh(tenant)
        return tenant

    async def delete(self, tenant_id: str) -> bool:
        tenant = await self.get_by_id(tenant_id)
        if tenant is None:
            return False

        order_ids = select(OrderORM.id).where(OrderORM.tenant_id == tenant_id)

        await self.session.execute(
            delete(OrderItemORM).where(OrderItemORM.order_id.in_(order_ids))
        )
        await self.session.execute(
            delete(OrderStatusHistoryORM).where(OrderStatusHistoryORM.order_id.in_(order_ids))
        )
        await self.session.execute(delete(DeliveryORM).where(DeliveryORM.tenant_id == tenant_id))
        await self.session.execute(delete(OrderORM).where(OrderORM.tenant_id == tenant_id))
        await self.session.execute(
            delete(IntegrationSyncLogORM).where(IntegrationSyncLogORM.tenant_id == tenant_id)
        )
        await self.session.execute(delete(RevokedTokenORM).where(RevokedTokenORM.tenant_id == tenant_id))
        await self.session.execute(delete(AuditLogORM).where(AuditLogORM.tenant_id == tenant_id))
        await self.session.execute(delete(UserAccountORM).where(UserAccountORM.tenant_id == tenant_id))
        await self.session.delete(tenant)
        await self.session.flush()
        return True
