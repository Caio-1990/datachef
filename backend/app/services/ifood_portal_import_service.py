"""Service de importações iFood Portal (Story 3.1) — leitura + helpers internos."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_enums import (
    ALLOWED_STATUS_TRANSITIONS,
    TERMINAL_STATUSES,
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)
from app.models.ifood_portal_import import (
    ERROR_MESSAGE_MAX_LEN,
    IfoodPortalImportErrorORM,
    IfoodPortalImportORM,
    sanitize_raw_value_preview,
)
from app.models.user import User
from app.repositories.ifood_portal_import_repository import IfoodPortalImportRepository
from app.services.ifood_portal_retention_service import apply_terminal_retention
from app.core.settings import get_settings


class InvalidImportStatusTransitionError(ValueError):
    pass


def _import_dict(row: IfoodPortalImportORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "uploaded_by_user_id": row.uploaded_by_user_id,
        "import_type": row.import_type,
        "status": row.status,
        "original_filename": row.original_filename,
        "file_sha256": row.file_sha256,
        "file_size_bytes": row.file_size_bytes,
        "storage_key": row.storage_key,
        "layout_version": row.layout_version,
        "period_start": row.period_start,
        "period_end": row.period_end,
        "started_at": row.started_at,
        "completed_at": row.completed_at,
        "total_rows": row.total_rows,
        "valid_rows": row.valid_rows,
        "duplicate_rows": row.duplicate_rows,
        "rejected_rows": row.rejected_rows,
        "detected_store_count": row.detected_store_count,
        "error_code": row.error_code,
        "error_message": row.error_message,
        "parser_version": row.parser_version,
        "run_id": row.run_id,
        "locked_at": row.locked_at,
        "attempt_count": row.attempt_count,
        "last_attempt_at": row.last_attempt_at,
        "job_active": row.locked_at is not None,
        "storage_status": row.storage_status,
        "retention_until": row.retention_until,
        "file_deleted_at": row.file_deleted_at,
        "file_delete_reason": row.file_delete_reason,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _error_dict(row: IfoodPortalImportErrorORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "import_id": row.import_id,
        "source_row_number": row.source_row_number,
        "severity": row.severity,
        "error_code": row.error_code,
        "field_name": row.field_name,
        "message": row.message,
        "raw_value_preview": row.raw_value_preview,
        "created_at": row.created_at,
    }


def assert_status_transition(
    current: IfoodPortalImportStatus | str,
    new: IfoodPortalImportStatus | str,
) -> None:
    cur = IfoodPortalImportStatus(current)
    nxt = IfoodPortalImportStatus(new)
    if cur == nxt:
        return
    allowed = ALLOWED_STATUS_TRANSITIONS.get(cur, frozenset())
    if nxt not in allowed:
        raise InvalidImportStatusTransitionError(
            f"Transicao de status nao permitida: {cur.value} → {nxt.value}."
        )


class IfoodPortalImportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalImportRepository(session)

    def _tenant_id(self, actor: User) -> str:
        return actor.tenant_id

    async def list_imports(
        self,
        actor: User,
        *,
        import_type: str | None = None,
        status_filter: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        tid = self._tenant_id(actor)
        if import_type is not None:
            try:
                import_type = IfoodPortalImportType(import_type).value
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="import_type invalido.",
                ) from exc
        if status_filter is not None:
            try:
                status_filter = IfoodPortalImportStatus(status_filter).value
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="status invalido.",
                ) from exc

        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        rows = await self.repository.list_imports(
            tid,
            import_type=import_type,
            status=status_filter,
            created_from=created_from,
            created_to=created_to,
            limit=limit,
            offset=offset,
        )
        total = await self.repository.count_imports(
            tid,
            import_type=import_type,
            status=status_filter,
            created_from=created_from,
            created_to=created_to,
        )
        return [_import_dict(r) for r in rows], total

    async def get_import(self, actor: User, import_id: str) -> dict[str, Any]:
        row = await self.repository.get_by_id_and_tenant(import_id, self._tenant_id(actor))
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Importacao nao encontrada.",
            )
        return _import_dict(row)

    async def list_errors(
        self,
        actor: User,
        import_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        tid = self._tenant_id(actor)
        parent = await self.repository.get_by_id_and_tenant(import_id, tid)
        if parent is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Importacao nao encontrada.",
            )
        limit = max(1, min(limit, 500))
        offset = max(0, offset)
        rows = await self.repository.list_errors(
            tenant_id=tid, import_id=import_id, limit=limit, offset=offset
        )
        total = await self.repository.count_errors(tenant_id=tid, import_id=import_id)
        return [_error_dict(r) for r in rows], total

    async def summary_by_status(self, actor: User) -> dict[str, int]:
        return await self.repository.count_by_status(self._tenant_id(actor))

    # --- Helpers internos (próximas stories; não expostos por rotas nesta story) ---

    async def create_pending_import(
        self,
        *,
        tenant_id: str,
        import_type: IfoodPortalImportType | str,
        uploaded_by_user_id: str | None = None,
    ) -> IfoodPortalImportORM:
        type_value = (
            import_type.value
            if isinstance(import_type, IfoodPortalImportType)
            else IfoodPortalImportType(import_type).value
        )
        return await self.repository.create_pending(
            tenant_id=tenant_id,
            import_type=type_value,
            uploaded_by_user_id=uploaded_by_user_id,
        )

    async def transition_status(
        self,
        row: IfoodPortalImportORM,
        new_status: IfoodPortalImportStatus | str,
        *,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> IfoodPortalImportORM:
        try:
            assert_status_transition(row.status, new_status)
        except (InvalidImportStatusTransitionError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc

        nxt = IfoodPortalImportStatus(new_status)
        row.status = nxt.value
        if nxt in (
            IfoodPortalImportStatus.UPLOADED,
            IfoodPortalImportStatus.VALIDATING,
            IfoodPortalImportStatus.PROCESSING,
        ) and row.started_at is None:
            row.started_at = datetime.now(UTC)
        if nxt in TERMINAL_STATUSES:
            row.completed_at = datetime.now(UTC)
            apply_terminal_retention(row, get_settings())
        if error_code is not None:
            row.error_code = error_code[:80]
        if error_message is not None:
            row.error_message = error_message[:ERROR_MESSAGE_MAX_LEN]
        return await self.repository.save(row)

    async def update_counters(
        self,
        row: IfoodPortalImportORM,
        *,
        total_rows: int | None = None,
        valid_rows: int | None = None,
        duplicate_rows: int | None = None,
        rejected_rows: int | None = None,
        detected_store_count: int | None = None,
        period_start: date | None = None,
        period_end: date | None = None,
        layout_version: str | None = None,
        parser_version: str | None = None,
    ) -> IfoodPortalImportORM:
        if total_rows is not None:
            row.total_rows = total_rows
        if valid_rows is not None:
            row.valid_rows = valid_rows
        if duplicate_rows is not None:
            row.duplicate_rows = duplicate_rows
        if rejected_rows is not None:
            row.rejected_rows = rejected_rows
        if detected_store_count is not None:
            row.detected_store_count = detected_store_count
        if period_start is not None:
            row.period_start = period_start
        if period_end is not None:
            row.period_end = period_end
        if layout_version is not None:
            row.layout_version = layout_version
        if parser_version is not None:
            row.parser_version = parser_version
        return await self.repository.save(row)

    async def register_error(
        self,
        *,
        tenant_id: str,
        import_id: str,
        error_code: str,
        message: str,
        severity: IfoodPortalImportErrorSeverity | str = IfoodPortalImportErrorSeverity.ERROR,
        source_row_number: int | None = None,
        field_name: str | None = None,
        raw_value_preview: str | None = None,
    ) -> IfoodPortalImportErrorORM:
        sev = (
            severity.value
            if isinstance(severity, IfoodPortalImportErrorSeverity)
            else IfoodPortalImportErrorSeverity(severity).value
        )
        error = IfoodPortalImportErrorORM(
            tenant_id=tenant_id,
            import_id=import_id,
            source_row_number=source_row_number,
            severity=sev,
            error_code=error_code[:80],
            field_name=field_name,
            message=message[:ERROR_MESSAGE_MAX_LEN],
            raw_value_preview=sanitize_raw_value_preview(raw_value_preview),
        )
        return await self.repository.add_error(error)

    async def finalize_import(
        self,
        row: IfoodPortalImportORM,
        *,
        with_errors: bool,
    ) -> IfoodPortalImportORM:
        target = (
            IfoodPortalImportStatus.COMPLETED_WITH_ERRORS
            if with_errors
            else IfoodPortalImportStatus.COMPLETED
        )
        return await self.transition_status(row, target)
