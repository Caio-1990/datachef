"""Manutenção administrativa — retenção e locks (Story 3.7). Somente Dev Global."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_maintenance import (
    IfoodPortalCleanupRequest,
    IfoodPortalCleanupResponse,
    IfoodPortalReleaseLockResponse,
)
from app.services.ifood_portal_retention_service import IfoodPortalRetentionService

router = APIRouter(tags=["ifood-portal-maintenance"])


@router.post(
    "/maintenance/cleanup",
    response_model=IfoodPortalCleanupResponse,
)
async def run_cleanup(
    body: IfoodPortalCleanupRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.SYSTEM_ADMIN)),
) -> IfoodPortalCleanupResponse:
    """Executa limpeza de arquivos elegíveis (ou dry_run). Sem BackgroundTasks."""
    payload = body or IfoodPortalCleanupRequest()
    service = IfoodPortalRetentionService(session)
    data = await service.run_cleanup(
        current_user,
        dry_run=payload.dry_run,
        limit=payload.limit,
    )
    return IfoodPortalCleanupResponse(**data)


@router.post(
    "/maintenance/imports/{import_id}/release-stale-lock",
    response_model=IfoodPortalReleaseLockResponse,
)
async def release_stale_lock(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.SYSTEM_ADMIN)),
) -> IfoodPortalReleaseLockResponse:
    """Libera lock stale. Não inicia parser."""
    service = IfoodPortalRetentionService(session)
    data = await service.release_stale_lock(current_user, import_id)
    return IfoodPortalReleaseLockResponse(**data)
