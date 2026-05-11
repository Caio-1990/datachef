import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLogORM


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_event(
        self,
        *,
        correlation_id: str,
        tenant_id: str | None,
        user_id: str | None,
        action: str,
        resource: str,
        resource_id: str | None,
        ip_address: str | None,
        user_agent: str | None,
        result: str,
        detail: dict[str, Any] | None,
    ) -> None:
        event = AuditLogORM(
            id=str(uuid.uuid4()),
            correlation_id=correlation_id,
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
        self.session.add(event)
