"""Validação de layout / lojas — Story 3.3 (sem parsers de fatos)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from app.core.settings import Settings, get_settings
from app.integrations.ifood_portal.error_codes import IfoodPortalLayoutErrorCode
from app.integrations.ifood_portal.store_detector import scan_workbook
from app.models.ifood_portal_enums import (
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalStoreMappingStatus,
)
from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
from app.models.user import User
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_upload_service import resolve_storage_path

# Status que ainda precisam de mapeamento administrativo.
_NEEDS_MAPPING = frozenset(
    {
        IfoodPortalStoreMappingStatus.UNMAPPED.value,
        IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value,
        IfoodPortalStoreMappingStatus.AMBIGUOUS.value,
    }
)


class IfoodPortalValidationService:
    def __init__(
        self,
        import_service: IfoodPortalImportService,
        *,
        settings: Settings | None = None,
    ) -> None:
        self.import_service = import_service
        self.session = import_service.session
        self.repository = import_service.repository
        self.settings = settings or get_settings()

    async def validate(self, actor: User, import_id: str) -> dict[str, Any]:
        row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Importacao nao encontrada.",
            )

        if row.status != IfoodPortalImportStatus.UPLOADED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Somente importacoes em status uploaded podem ser validadas.",
                    "error_code": IfoodPortalLayoutErrorCode.INVALID_STATUS_FOR_VALIDATION.value,
                    "current_status": row.status,
                },
            )

        await self.import_service.transition_status(row, IfoodPortalImportStatus.VALIDATING)
        await self.session.flush()

        # Limpa tentativa parcial anterior (não esperado em uploaded, mas seguro).
        await self.repository.delete_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )

        if not row.storage_key:
            return await self._fail(
                row,
                error_code=IfoodPortalLayoutErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo nao associado a esta importacao.",
            )

        try:
            path = resolve_storage_path(self.settings, row.storage_key)
        except ValueError:
            return await self._fail(
                row,
                error_code=IfoodPortalLayoutErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Chave de armazenamento invalida.",
            )

        if not path.is_file():
            return await self._fail(
                row,
                error_code=IfoodPortalLayoutErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo armazenado nao encontrado.",
            )

        scan = scan_workbook(path, declared_type=row.import_type)
        if scan.error_code is not None:
            preview = None
            if scan.detection and scan.detection.missing_required:
                preview = ", ".join(scan.detection.missing_required[:5])
            return await self._fail(
                row,
                error_code=scan.error_code,
                message=scan.error_message or "Falha na validacao do layout.",
                field_name="layout",
                raw_value_preview=preview,
                unknown_headers=(
                    scan.detection.unknown_headers if scan.detection else None
                ),
            )

        assert scan.detection is not None and scan.detection.layout is not None
        layout = scan.detection.layout

        # Warnings para colunas desconhecidas (não falha).
        if scan.detection.unknown_headers:
            names = ", ".join(scan.detection.unknown_headers[:15])
            await self.import_service.register_error(
                tenant_id=actor.tenant_id,
                import_id=import_id,
                error_code="UNKNOWN_COLUMNS",
                message=f"Colunas desconhecidas ignoradas: {names}",
                severity=IfoodPortalImportErrorSeverity.WARNING,
                field_name="headers",
            )

        store_rows: list[IfoodPortalImportStoreORM] = []
        needs_mapping = False
        for agg in scan.stores.values():
            mapping_status, store_id, matched_id = await self._resolve_mapping(
                tenant_id=actor.tenant_id,
                external_store_id=agg.external_store_id,
            )
            if mapping_status in _NEEDS_MAPPING:
                needs_mapping = True
            store_row = IfoodPortalImportStoreORM(
                tenant_id=actor.tenant_id,
                import_id=import_id,
                external_store_id=agg.external_store_id,
                external_store_name=agg.external_store_name,
                store_id=store_id,
                mapping_status=mapping_status,
                matched_external_identifier_id=matched_id,
                source_row_count=agg.source_row_count,
            )
            await self.repository.add_detected_store(store_row)
            store_rows.append(store_row)

        target = (
            IfoodPortalImportStatus.AWAITING_STORE_MAPPING
            if needs_mapping
            else IfoodPortalImportStatus.PROCESSING
        )
        # processing = validado e pronto para parser (sem gravar fatos nesta story).

        await self.import_service.update_counters(
            row,
            total_rows=scan.total_rows,
            detected_store_count=len(store_rows),
            period_start=scan.period_start,
            period_end=scan.period_end,
            layout_version=layout.version,
        )
        # Não preencher valid_rows / duplicate_rows / rejected_rows (parsers futuros).
        row = await self.import_service.transition_status(row, target)
        await self.session.commit()

        return {
            "id": row.id,
            "import_type": row.import_type,
            "status": row.status,
            "layout_version": row.layout_version,
            "period_start": row.period_start,
            "period_end": row.period_end,
            "total_rows": row.total_rows,
            "valid_rows": row.valid_rows,
            "duplicate_rows": row.duplicate_rows,
            "rejected_rows": row.rejected_rows,
            "detected_store_count": row.detected_store_count,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "matched_sheet": scan.detection.matched_sheet,
            "stores": [_store_dict(s) for s in store_rows],
            "notes": (
                "total_rows exclui o cabecalho. "
                "valid/duplicate/rejected permanecem 0 ate o parser. "
                "processing nesta story significa validado e pronto para o parser."
            ),
        }

    async def list_stores(self, actor: User, import_id: str) -> dict[str, Any]:
        parent = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if parent is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Importacao nao encontrada.",
            )
        rows = await self.repository.list_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        return {
            "import_id": import_id,
            "status": parent.status,
            "stores": [_store_dict(r) for r in rows],
            "total": len(rows),
        }

    async def _resolve_mapping(
        self,
        *,
        tenant_id: str,
        external_store_id: str,
    ) -> tuple[str, str | None, str | None]:
        """Não cria store nem external identifier."""
        ident = await self.repository.find_ifood_external_identifier(
            tenant_id=tenant_id,
            external_id=external_store_id,
        )
        if ident is None:
            return IfoodPortalStoreMappingStatus.UNMAPPED.value, None, None
        if ident.is_active:
            return (
                IfoodPortalStoreMappingStatus.MAPPED.value,
                ident.store_id,
                ident.id,
            )
        return (
            IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value,
            None,
            ident.id,
        )

    async def _fail(
        self,
        row,
        *,
        error_code: IfoodPortalLayoutErrorCode | str,
        message: str,
        field_name: str | None = None,
        raw_value_preview: str | None = None,
        unknown_headers: list[str] | None = None,
    ) -> dict[str, Any]:
        if isinstance(error_code, IfoodPortalLayoutErrorCode):
            code = error_code.value
        else:
            code = error_code
        safe_message = message[:500]
        # Remove resíduos de tentativa parcial.
        await self.repository.delete_detected_stores(
            tenant_id=row.tenant_id, import_id=row.id
        )
        await self.import_service.register_error(
            tenant_id=row.tenant_id,
            import_id=row.id,
            error_code=code,
            message=safe_message,
            severity=IfoodPortalImportErrorSeverity.ERROR,
            field_name=field_name,
            raw_value_preview=raw_value_preview,
        )
        if unknown_headers:
            # não registra linha completa — só nomes de coluna
            pass
        row = await self.import_service.transition_status(
            row,
            IfoodPortalImportStatus.FAILED,
            error_code=code,
            error_message=safe_message,
        )
        await self.session.commit()
        return {
            "id": row.id,
            "import_type": row.import_type,
            "status": row.status,
            "layout_version": row.layout_version,
            "period_start": row.period_start,
            "period_end": row.period_end,
            "total_rows": row.total_rows,
            "valid_rows": row.valid_rows,
            "duplicate_rows": row.duplicate_rows,
            "rejected_rows": row.rejected_rows,
            "detected_store_count": row.detected_store_count,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "matched_sheet": None,
            "stores": [],
            "notes": "Arquivo mantido em storage para diagnostico. Nenhum fato analitico gravado.",
        }


def _store_dict(row: IfoodPortalImportStoreORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "external_store_id": row.external_store_id,
        "external_store_name": row.external_store_name,
        "store_id": row.store_id,
        "mapping_status": row.mapping_status,
        "matched_external_identifier_id": row.matched_external_identifier_id,
        "source_row_count": row.source_row_count,
    }
