from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.tenant import (
    TenantCreateRequest,
    TenantListResponse,
    TenantProvisionResponse,
    TenantResponse,
)
from app.services.audit_service import AuditService
from app.services.tenant_service import TenantService

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("", response_model=TenantListResponse)
async def list_tenants(
    session: AsyncSession = Depends(get_db_session),
    _: User = Depends(require_permission(Permission.TENANT_CREATE)),
) -> TenantListResponse:
    service = TenantService(session)
    tenants = await service.list_tenants()
    return TenantListResponse(
        tenants=[TenantResponse.model_validate(t, from_attributes=True) for t in tenants]
    )


@router.post("", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.TENANT_CREATE)),
) -> TenantResponse:
    service = TenantService(session)
    tenant, admin_user = await service.create_tenant(payload)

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
        detail={"slug": tenant.slug, "admin_email": payload.admin_email},
    )
    await audit_service.log_event(
        tenant_id=tenant.id,
        user_id=current_user.id,
        action="user.create",
        resource="user",
        resource_id=admin_user.id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"email": payload.admin_email, "role_id": admin_user.role_id},
    )
    await session.commit()
    return TenantResponse.model_validate(tenant, from_attributes=True)


@router.post("/provision", response_model=TenantProvisionResponse, status_code=status.HTTP_201_CREATED)
async def provision_tenant(
    payload: TenantCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.TENANT_CREATE)),
) -> TenantProvisionResponse:
    """Legado (Fase 1): mesmo fluxo de POST /tenants, com resposta estendida. Preferir POST /tenants na UI."""
    service = TenantService(session)
    tenant, admin_user = await service.create_tenant(payload)

    audit_service = AuditService(session)
    await audit_service.log_event(
        tenant_id=tenant.id,
        user_id=current_user.id,
        action="tenant.provision",
        resource="tenant",
        resource_id=tenant.id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"slug": tenant.slug, "admin_email": payload.admin_email},
    )
    await audit_service.log_event(
        tenant_id=tenant.id,
        user_id=current_user.id,
        action="user.create",
        resource="user",
        resource_id=admin_user.id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"email": payload.admin_email, "role_id": admin_user.role_id},
    )
    await session.commit()
    return TenantProvisionResponse(
        tenant=TenantResponse.model_validate(tenant, from_attributes=True),
        admin_user_id=admin_user.id,
        admin_email=payload.admin_email,
    )


@router.delete("/{tenant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tenant(
    tenant_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.TENANT_CREATE)),
) -> None:
    service = TenantService(session)
    await service.delete_tenant(tenant_id)

    audit_service = AuditService(session)
    await audit_service.log_event(
        tenant_id=None,
        user_id=current_user.id,
        action="tenant.delete",
        resource="tenant",
        resource_id=tenant_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={},
    )
    await session.commit()
