"""Rotas de leitura de importações iFood Portal (Story 3.1). Sem upload."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.ifood_portal_import import (
    IfoodPortalImportCounters,
    IfoodPortalImportDetail,
    IfoodPortalImportErrorItem,
    IfoodPortalImportErrorListResponse,
    IfoodPortalImportListItem,
    IfoodPortalImportListResponse,
    IfoodPortalImportSummaryResponse,
    IfoodPortalImportUploadResponse,
)
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_upload_service import IfoodPortalUploadService

router = APIRouter(tags=["ifood-portal-imports"])


def _to_detail(data: dict) -> IfoodPortalImportDetail:
    return IfoodPortalImportDetail(
        id=data["id"],
        tenant_id=data["tenant_id"],
        uploaded_by_user_id=data["uploaded_by_user_id"],
        import_type=data["import_type"],
        status=data["status"],
        original_filename=data["original_filename"],
        file_sha256=data["file_sha256"],
        file_size_bytes=data["file_size_bytes"],
        layout_version=data["layout_version"],
        period_start=data["period_start"],
        period_end=data["period_end"],
        started_at=data["started_at"],
        completed_at=data["completed_at"],
        counters=IfoodPortalImportCounters(
            total_rows=data["total_rows"],
            valid_rows=data["valid_rows"],
            duplicate_rows=data["duplicate_rows"],
            rejected_rows=data["rejected_rows"],
            detected_store_count=data["detected_store_count"],
        ),
        error_code=data["error_code"],
        error_message=data["error_message"],
        parser_version=data["parser_version"],
        created_at=data["created_at"],
        updated_at=data["updated_at"],
    )


@router.get("/imports/summary", response_model=IfoodPortalImportSummaryResponse)
async def imports_summary(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalImportSummaryResponse:
    service = IfoodPortalImportService(session)
    by_status = await service.summary_by_status(current_user)
    return IfoodPortalImportSummaryResponse(by_status=by_status)


@router.post(
    "/imports",
    response_model=IfoodPortalImportUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_import(
    import_type: str = Form(...),
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalImportUploadResponse:
    import_service = IfoodPortalImportService(session)
    upload_service = IfoodPortalUploadService(import_service)
    data = await upload_service.upload(
        current_user,
        import_type=import_type,
        file=file,
    )
    return IfoodPortalImportUploadResponse(**data)


@router.get("/imports", response_model=IfoodPortalImportListResponse)
async def list_imports(
    import_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    created_from: datetime | None = Query(default=None),
    created_to: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalImportListResponse:
    service = IfoodPortalImportService(session)
    rows, total = await service.list_imports(
        current_user,
        import_type=import_type,
        status_filter=status,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
        offset=offset,
    )
    return IfoodPortalImportListResponse(
        imports=[IfoodPortalImportListItem(**r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/imports/{import_id}", response_model=IfoodPortalImportDetail)
async def get_import(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalImportDetail:
    service = IfoodPortalImportService(session)
    data = await service.get_import(current_user, import_id)
    return _to_detail(data)


@router.get(
    "/imports/{import_id}/errors",
    response_model=IfoodPortalImportErrorListResponse,
)
async def list_import_errors(
    import_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalImportErrorListResponse:
    service = IfoodPortalImportService(session)
    rows, total = await service.list_errors(
        current_user, import_id, limit=limit, offset=offset
    )
    return IfoodPortalImportErrorListResponse(
        errors=[IfoodPortalImportErrorItem(**r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
