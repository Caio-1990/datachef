from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_by_email(self, email: str) -> tuple[UserAccountORM, UserRoleORM] | None:
        result = await self.session.execute(
            select(UserAccountORM, UserRoleORM)
            .join(UserRoleORM, UserRoleORM.id == UserAccountORM.role_id)
            .where(UserAccountORM.email == email)
            .where(UserAccountORM.is_active.is_(True))
        )
        row = result.one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    async def get_user_by_id(self, user_id: str) -> tuple[UserAccountORM, UserRoleORM] | None:
        result = await self.session.execute(
            select(UserAccountORM, UserRoleORM)
            .join(UserRoleORM, UserRoleORM.id == UserAccountORM.role_id)
            .where(UserAccountORM.id == user_id)
            .where(UserAccountORM.is_active.is_(True))
        )
        row = result.one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    async def get_user_by_id_with_email(self, user_id: str) -> UserAccountORM | None:
        result = await self.session.execute(select(UserAccountORM).where(UserAccountORM.id == user_id))
        return result.scalar_one_or_none()
