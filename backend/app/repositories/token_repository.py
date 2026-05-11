import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.revoked_token import RevokedTokenORM


class TokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def is_token_revoked(self, token_jti: str) -> bool:
        result = await self.session.execute(
            select(RevokedTokenORM.id).where(RevokedTokenORM.token_jti == token_jti)
        )
        return result.scalar_one_or_none() is not None

    async def revoke_refresh_token(
        self,
        *,
        token_jti: str,
        tenant_id: str,
        revoked_by: str | None,
    ) -> None:
        token = RevokedTokenORM(
            id=str(uuid.uuid4()),
            token_jti=token_jti,
            tenant_id=tenant_id,
            revoked_by=revoked_by,
        )
        self.session.add(token)
