import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLogORM
from app.models.revoked_token import RevokedTokenORM
from app.core.role_ids import ROLE_DEV_ADMIN_GLOBAL
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_role_by_code(self, code: str) -> UserRoleORM | None:
        result = await self.session.execute(select(UserRoleORM).where(UserRoleORM.code == code))
        return result.scalar_one_or_none()

    async def list_by_tenant(
        self,
        tenant_id: str,
        *,
        exclude_dev_admin_global: bool = False,
    ) -> list[tuple[UserAccountORM, UserRoleORM]]:
        query = (
            select(UserAccountORM, UserRoleORM)
            .join(UserRoleORM, UserRoleORM.id == UserAccountORM.role_id)
            .where(UserAccountORM.tenant_id == tenant_id)
        )
        if exclude_dev_admin_global:
            query = query.where(UserAccountORM.role_id != ROLE_DEV_ADMIN_GLOBAL)
        result = await self.session.execute(query.order_by(UserAccountORM.full_name.asc()))
        return list(result.all())

    async def get_by_id(self, user_id: str) -> tuple[UserAccountORM, UserRoleORM] | None:
        result = await self.session.execute(
            select(UserAccountORM, UserRoleORM)
            .join(UserRoleORM, UserRoleORM.id == UserAccountORM.role_id)
            .where(UserAccountORM.id == user_id)
        )
        row = result.one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    async def get_by_email_in_tenant(self, tenant_id: str, email: str) -> UserAccountORM | None:
        result = await self.session.execute(
            select(UserAccountORM).where(
                UserAccountORM.tenant_id == tenant_id,
                UserAccountORM.email == email.lower(),
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: str,
        role_id: int,
        email: str,
        full_name: str,
        password_hash: str,
    ) -> UserAccountORM:
        user = UserAccountORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            role_id=role_id,
            email=email.lower(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def delete(self, user_id: str) -> bool:
        user = await self.session.get(UserAccountORM, user_id)
        if user is None:
            return False

        await self.session.execute(delete(RevokedTokenORM).where(RevokedTokenORM.revoked_by == user_id))
        await self.session.execute(delete(AuditLogORM).where(AuditLogORM.user_id == user_id))
        await self.session.delete(user)
        await self.session.flush()
        return True
