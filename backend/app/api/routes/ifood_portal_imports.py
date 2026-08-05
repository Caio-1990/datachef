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
    IfoodPortalContinueResponse,
    IfoodPortalDetectedStoreItem,
    IfoodPortalImportCounters,
    IfoodPortalImportDetail,
    IfoodPortalImportErrorItem,
    IfoodPortalImportErrorListResponse,
    IfoodPortalImportListItem,
    IfoodPortalImportListResponse,
    IfoodPortalImportStoresResponse,
    IfoodPortalImportSummaryResponse,
    IfoodPortalImportUploadResponse,
    IfoodPortalImportValidateResponse,
    IfoodPortalMapStoreRequest,
    IfoodPortalMapStoreResponse,
    IfoodPortalProcessCancellationsResponse,
    IfoodPortalProcessFinancialResponse,
    IfoodPortalProcessOrdersResponse,
    IfoodPortalUnmapStoreResponse,
)
from app.services.ifood_portal_cancellations_process_service import (
    IfoodPortalCancellationsProcessService,
)
from app.services.ifood_portal_financial_process_service import (
    IfoodPortalFinancialProcessService,
)
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_orders_process_service import IfoodPortalOrdersProcessService
from app.services.ifood_portal_upload_service import IfoodPortalUploadService
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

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


@router.post(
    "/imports/{import_id}/validate",
    response_model=IfoodPortalImportValidateResponse,
)
async def validate_import(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalImportValidateResponse:
    """Valida layout/cabeçalhos/lojas. Somente status uploaded. Sem BackgroundTasks."""
    import_service = IfoodPortalImportService(session)
    validation = IfoodPortalValidationService(import_service)
    data = await validation.validate(current_user, import_id)
    return IfoodPortalImportValidateResponse(
        id=data["id"],
        import_type=data["import_type"],
        status=data["status"],
        layout_version=data.get("layout_version"),
        period_start=data.get("period_start"),
        period_end=data.get("period_end"),
        total_rows=data.get("total_rows", 0),
        valid_rows=data.get("valid_rows", 0),
        duplicate_rows=data.get("duplicate_rows", 0),
        rejected_rows=data.get("rejected_rows", 0),
        detected_store_count=data.get("detected_store_count", 0),
        error_code=data.get("error_code"),
        error_message=data.get("error_message"),
        matched_sheet=data.get("matched_sheet"),
        stores=[IfoodPortalDetectedStoreItem(**s) for s in data.get("stores", [])],
        notes=data.get("notes"),
    )


@router.get(
    "/imports/{import_id}/stores",
    response_model=IfoodPortalImportStoresResponse,
)
async def list_import_stores(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalImportStoresResponse:
    """Lista lojas detectadas (Story 3.3+) com ações conceituais (Story 3.4)."""
    import_service = IfoodPortalImportService(session)
    mapping = IfoodPortalMappingService(import_service)
    data = await mapping.list_stores(current_user, import_id)
    return IfoodPortalImportStoresResponse(
        import_id=data["import_id"],
        status=data["status"],
        stores=[IfoodPortalDetectedStoreItem(**s) for s in data["stores"]],
        total=data["total"],
        pending_count=data.get("pending_count", 0),
        pending_detected_store_ids=data.get("pending_detected_store_ids", []),
        can_continue=data.get("can_continue", False),
    )


@router.post(
    "/imports/{import_id}/stores/{detected_store_id}/map",
    response_model=IfoodPortalMapStoreResponse,
)
async def map_detected_store(
    import_id: str,
    detected_store_id: str,
    body: IfoodPortalMapStoreRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalMapStoreResponse:
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    data = await mapping.map_store(
        current_user,
        import_id,
        detected_store_id,
        store_id=body.store_id,
        reactivate_existing=body.reactivate_existing,
        external_name=body.external_name,
    )
    return IfoodPortalMapStoreResponse(
        import_id=data["import_id"],
        import_status=data["import_status"],
        identifier_action=data["identifier_action"],
        store=IfoodPortalDetectedStoreItem(**data["store"]),
        pending_count=data.get("pending_count", 0),
        notes=data.get("notes"),
    )


@router.post(
    "/imports/{import_id}/stores/{detected_store_id}/unmap",
    response_model=IfoodPortalUnmapStoreResponse,
)
async def unmap_detected_store(
    import_id: str,
    detected_store_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalUnmapStoreResponse:
    """Desvincula só o registro da importação; não desativa identifier global."""
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    data = await mapping.unmap_store(current_user, import_id, detected_store_id)
    return IfoodPortalUnmapStoreResponse(
        import_id=data["import_id"],
        import_status=data["import_status"],
        store=IfoodPortalDetectedStoreItem(**data["store"]),
        pending_count=data.get("pending_count", 0),
        notes=data.get("notes"),
    )


@router.post(
    "/imports/{import_id}/continue",
    response_model=IfoodPortalContinueResponse,
)
async def continue_import(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalContinueResponse:
    """Avança awaiting_store_mapping → processing. Sem parser nesta story."""
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    data = await mapping.continue_import(current_user, import_id)
    return IfoodPortalContinueResponse(**data)


@router.post(
    "/imports/{import_id}/process-orders",
    response_model=IfoodPortalProcessOrdersResponse,
)
async def process_orders(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalProcessOrdersResponse:
    """Persiste pedidos do Portal (orders_v1). Sem BackgroundTasks; sem write em orders."""
    import_service = IfoodPortalImportService(session)
    processor = IfoodPortalOrdersProcessService(import_service)
    data = await processor.process_orders(current_user, import_id)
    return IfoodPortalProcessOrdersResponse(**data)


@router.post(
    "/imports/{import_id}/process-financial-reconciliation",
    response_model=IfoodPortalProcessFinancialResponse,
)
async def process_financial_reconciliation(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalProcessFinancialResponse:
    """Persiste lancamentos financeiros (financial_reconciliation_v1). Sem DRE/repasse."""
    import_service = IfoodPortalImportService(session)
    processor = IfoodPortalFinancialProcessService(import_service)
    data = await processor.process_financial_reconciliation(current_user, import_id)
    return IfoodPortalProcessFinancialResponse(**data)


@router.post(
    "/imports/{import_id}/process-cancellations",
    response_model=IfoodPortalProcessCancellationsResponse,
)
async def process_cancellations(
    import_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_IMPORT)),
) -> IfoodPortalProcessCancellationsResponse:
    """Persiste cancelamentos (cancellations_v1) com matching em ifood_portal_orders."""
    import_service = IfoodPortalImportService(session)
    processor = IfoodPortalCancellationsProcessService(import_service)
    data = await processor.process_cancellations(current_user, import_id)
    return IfoodPortalProcessCancellationsResponse(**data)
