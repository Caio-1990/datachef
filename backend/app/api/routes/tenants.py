from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.tenant import TenantCreateRequest, TenantResponse
from app.services.audit_service import AuditService
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.TENANT_CREATE)),
) -> TenantResponse:
    service = TenantService(session)
    tenant = await service.create_tenant(payload)
    audit_service = AuditService(session)
    await audit_service.log_event(
        tenant_id=tenant.id,
        user_id=current_user.id,
        action="tenant.create",
        resource="tenant",
        resource_id=tenant.id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"slug": tenant.slug},
    )
    await session.commit()
    return TenantResponse.model_validate(tenant, from_attributes=True)
