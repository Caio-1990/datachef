from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import TenantORM


class TenantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_slug(self, slug: str) -> TenantORM | None:
        result = await self.session.execute(select(TenantORM).where(TenantORM.slug == slug))
        return result.scalar_one_or_none()

    async def list_all(self) -> list[TenantORM]:
        result = await self.session.execute(select(TenantORM).order_by(TenantORM.name.asc()))
        return list(result.scalars().all())

    async def create(self, *, name: str, slug: str) -> TenantORM:
        tenant = TenantORM(name=name, slug=slug)
        self.session.add(tenant)
        await self.session.flush()
        await self.session.refresh(tenant)
        return tenant
