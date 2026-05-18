import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user_account import UserAccountORM
from app.repositories.tenant_repository import TenantRepository
from app.schemas.tenant import TenantCreateRequest

ADMIN_TENANT_ROLE_ID = 2


class TenantService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = TenantRepository(session)

    async def list_tenants(self):
        return await self.repository.list_all()

    async def create_tenant(self, payload: TenantCreateRequest):
        existing = await self.repository.get_by_slug(payload.slug)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slug de tenant ja existe.",
            )

        email_lower = payload.admin_email.lower()
        global_email = await self.session.execute(
            select(UserAccountORM).where(UserAccountORM.email == email_lower)
        )
        if global_email.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="E-mail do administrador ja cadastrado.",
            )

        tenant = await self.repository.create(name=payload.name, slug=payload.slug)
        await self.session.flush()

        admin_user = UserAccountORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant.id,
            role_id=ADMIN_TENANT_ROLE_ID,
            email=email_lower,
            full_name=payload.admin_name.strip(),
            password_hash=hash_password(payload.admin_password),
            is_active=True,
        )
        self.session.add(admin_user)
        await self.session.flush()
        await self.session.refresh(admin_user)
        return tenant, admin_user

    async def delete_tenant(self, tenant_id: str) -> None:
        deleted = await self.repository.delete(tenant_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant nao encontrado.",
            )
