from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.tenant_repository import TenantRepository
from app.schemas.tenant import TenantCreateRequest


class TenantService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = TenantRepository(session)

    async def create_tenant(self, payload: TenantCreateRequest):
        existing = await self.repository.get_by_slug(payload.slug)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slug de tenant ja existe.",
            )

        tenant = await self.repository.create(name=payload.name, slug=payload.slug)
        await self.session.commit()
        return tenant
