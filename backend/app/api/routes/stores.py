"""Rotas administrativas de stores (Story 1.3) — prefixo /api/stores."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.store import (
    StoreCreateRequest,
    StoreExternalIdentifierCreateRequest,
    StoreExternalIdentifierListResponse,
    StoreExternalIdentifierResponse,
    StoreExternalIdentifierUpdateRequest,
    StoreListItem,
    StoreListResponse,
    StoreResponse,
    StoreUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.store_service import StoreService

router = APIRouter(prefix="/stores", tags=["stores"])


@router.get("", response_model=StoreListResponse)
async def list_stores(
    is_active: bool | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_READ)),
) -> StoreListResponse:
    service = StoreService(session)
    stores = await service.list_stores(current_user, is_active=is_active)
    return StoreListResponse(stores=[StoreListItem(**s) for s in stores])


@router.post("", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
async def create_store(
    payload: StoreCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_WRITE)),
) -> StoreResponse:
    service = StoreService(session)
    store = await service.create_store(current_user, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.create",
        resource="store",
        resource_id=store["id"],
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"name": store["name"], "slug": store["slug"]},
    )
    await session.commit()
    return StoreResponse(**store)


@router.get("/{store_id}", response_model=StoreResponse)
async def get_store(
    store_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_READ)),
) -> StoreResponse:
    service = StoreService(session)
    store = await service.get_store(current_user, store_id)
    return StoreResponse(**store)


@router.patch("/{store_id}", response_model=StoreResponse)
async def update_store(
    store_id: str,
    payload: StoreUpdateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_WRITE)),
) -> StoreResponse:
    service = StoreService(session)
    store = await service.update_store(current_user, store_id, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.update",
        resource="store",
        resource_id=store_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail=payload.model_dump(exclude_unset=True),
    )
    await session.commit()
    return StoreResponse(**store)


@router.post("/{store_id}/activate", response_model=StoreResponse)
async def activate_store(
    store_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_WRITE)),
) -> StoreResponse:
    service = StoreService(session)
    store = await service.set_store_active(current_user, store_id, is_active=True)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.activate",
        resource="store",
        resource_id=store_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail=None,
    )
    await session.commit()
    return StoreResponse(**store)


@router.post("/{store_id}/deactivate", response_model=StoreResponse)
async def deactivate_store(
    store_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_WRITE)),
) -> StoreResponse:
    service = StoreService(session)
    store = await service.set_store_active(current_user, store_id, is_active=False)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.deactivate",
        resource="store",
        resource_id=store_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail=None,
    )
    await session.commit()
    return StoreResponse(**store)


@router.get(
    "/{store_id}/external-identifiers",
    response_model=StoreExternalIdentifierListResponse,
)
async def list_external_identifiers(
    store_id: str,
    is_active: bool | None = Query(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.STORE_READ)),
) -> StoreExternalIdentifierListResponse:
    service = StoreService(session)
    rows = await service.list_identifiers(current_user, store_id, is_active=is_active)
    return StoreExternalIdentifierListResponse(
        identifiers=[StoreExternalIdentifierResponse(**r) for r in rows]
    )


@router.post(
    "/{store_id}/external-identifiers",
    response_model=StoreExternalIdentifierResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_external_identifier(
    store_id: str,
    payload: StoreExternalIdentifierCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(
        require_permission(Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS)
    ),
) -> StoreExternalIdentifierResponse:
    service = StoreService(session)
    row = await service.create_identifier(current_user, store_id, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.external_identifier.create",
        resource="store_external_identifier",
        resource_id=row["id"],
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"store_id": store_id, "provider": row["provider"]},
    )
    await session.commit()
    return StoreExternalIdentifierResponse(**row)


@router.patch(
    "/{store_id}/external-identifiers/{identifier_id}",
    response_model=StoreExternalIdentifierResponse,
)
async def update_external_identifier(
    store_id: str,
    identifier_id: str,
    payload: StoreExternalIdentifierUpdateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(
        require_permission(Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS)
    ),
) -> StoreExternalIdentifierResponse:
    service = StoreService(session)
    row = await service.update_identifier(current_user, store_id, identifier_id, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.external_identifier.update",
        resource="store_external_identifier",
        resource_id=identifier_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"store_id": store_id},
    )
    await session.commit()
    return StoreExternalIdentifierResponse(**row)


@router.post(
    "/{store_id}/external-identifiers/{identifier_id}/activate",
    response_model=StoreExternalIdentifierResponse,
)
async def activate_external_identifier(
    store_id: str,
    identifier_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(
        require_permission(Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS)
    ),
) -> StoreExternalIdentifierResponse:
    service = StoreService(session)
    row = await service.set_identifier_active(
        current_user, store_id, identifier_id, is_active=True
    )
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.external_identifier.activate",
        resource="store_external_identifier",
        resource_id=identifier_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"store_id": store_id},
    )
    await session.commit()
    return StoreExternalIdentifierResponse(**row)


@router.post(
    "/{store_id}/external-identifiers/{identifier_id}/deactivate",
    response_model=StoreExternalIdentifierResponse,
)
async def deactivate_external_identifier(
    store_id: str,
    identifier_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(
        require_permission(Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS)
    ),
) -> StoreExternalIdentifierResponse:
    service = StoreService(session)
    row = await service.set_identifier_active(
        current_user, store_id, identifier_id, is_active=False
    )
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="store.external_identifier.deactivate",
        resource="store_external_identifier",
        resource_id=identifier_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"store_id": store_id},
    )
    await session.commit()
    return StoreExternalIdentifierResponse(**row)
