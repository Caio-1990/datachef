from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.correlation import get_correlation_id
from app.repositories.audit_repository import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = AuditRepository(session)

    async def log_event(
        self,
        *,
        tenant_id: str | None,
        user_id: str | None,
        action: str,
        resource: str,
        resource_id: str | None,
        ip_address: str | None,
        user_agent: str | None,
        result: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        await self.repository.create_event(
            correlation_id=get_correlation_id(),
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            resource=resource,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=user_agent,
            result=result,
            detail=detail,
        )
