"""Processamento de pedidos — Story 4.1 (endpoint explícito, sem BackgroundTasks)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from app.core.settings import Settings, get_settings
from app.integrations.ifood_portal.error_codes import IfoodPortalOrdersErrorCode
from app.integrations.ifood_portal.orders_mapper import props_to_update_dict
from app.integrations.ifood_portal.orders_parser import parse_orders_workbook
from app.models.ifood_portal_enums import (
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStoreMappingStatus,
)
from app.models.user import User
from app.repositories.ifood_portal_order_repository import IfoodPortalOrderRepository
from app.repositories.store_repository import StoreRepository
from app.services.audit_service import AuditService
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_upload_service import resolve_storage_path

BATCH_SIZE = 200
PARSER_VERSION = "orders_parser_v1"


def _conflict(code: IfoodPortalOrdersErrorCode, message: str, **extra: Any) -> HTTPException:
    detail: dict[str, Any] = {"message": message, "error_code": code.value}
    detail.update(extra)
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(message: str = "Importacao nao encontrada.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)


class IfoodPortalOrdersProcessService:
    def __init__(
        self,
        import_service: IfoodPortalImportService,
        *,
        settings: Settings | None = None,
    ) -> None:
        self.import_service = import_service
        self.session = import_service.session
        self.repository = import_service.repository
        self.order_repository = IfoodPortalOrderRepository(self.session)
        self.store_repository = StoreRepository(self.session)
        self.settings = settings or get_settings()

    async def process_orders(self, actor: User, import_id: str) -> dict[str, Any]:
        row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if row is None:
            raise _not_found()

        if row.status in (
            IfoodPortalImportStatus.COMPLETED.value,
            IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value,
            IfoodPortalImportStatus.FAILED.value,
            IfoodPortalImportStatus.CANCELLED.value,
        ):
            raise _conflict(
                IfoodPortalOrdersErrorCode.IMPORT_NOT_PROCESSING,
                "Importacao ja finalizada; reprocessamento nao suportado nesta story.",
                current_status=row.status,
            )

        if row.status != IfoodPortalImportStatus.PROCESSING.value:
            raise _conflict(
                IfoodPortalOrdersErrorCode.IMPORT_NOT_PROCESSING,
                "Somente importacoes em processing podem processar pedidos.",
                current_status=row.status,
            )

        if row.import_type != IfoodPortalImportType.ORDERS.value:
            raise _conflict(
                IfoodPortalOrdersErrorCode.IMPORT_TYPE_NOT_ORDERS,
                "Tipo de importacao nao e orders.",
                import_type=row.import_type,
            )

        if row.layout_version != "orders_v1":
            raise _conflict(
                IfoodPortalOrdersErrorCode.LAYOUT_VERSION_UNSUPPORTED,
                "Layout nao suportado para parser de pedidos.",
                layout_version=row.layout_version,
            )

        detected = await self.repository.list_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        if not detected:
            return await self._fail_structural(
                row,
                code=IfoodPortalOrdersErrorCode.MAPPING_INCOMPLETE,
                message="Nenhuma loja detectada para processar.",
            )

        store_by_external: dict[str, str] = {}
        store_tz: dict[str, str] = {}
        for d in detected:
            if d.mapping_status != IfoodPortalStoreMappingStatus.MAPPED.value:
                raise _conflict(
                    IfoodPortalOrdersErrorCode.MAPPING_INCOMPLETE,
                    "Ha lojas detectadas sem mapping ativo.",
                )
            if not d.store_id or not d.matched_external_identifier_id:
                raise _conflict(
                    IfoodPortalOrdersErrorCode.MAPPING_INCOMPLETE,
                    "Mapping incompleto em loja detectada.",
                )
            store = await self.store_repository.get_by_id_and_tenant(
                d.store_id, actor.tenant_id
            )
            if store is None or not store.is_active:
                raise _conflict(
                    IfoodPortalOrdersErrorCode.MAPPING_INCOMPLETE,
                    "Store interna ausente ou inativa.",
                )
            ident = await self.store_repository.get_identifier_by_id_and_tenant(
                tenant_id=actor.tenant_id,
                identifier_id=d.matched_external_identifier_id,
            )
            if ident is None or not ident.is_active:
                raise _conflict(
                    IfoodPortalOrdersErrorCode.MAPPING_INCOMPLETE,
                    "Identificador externo ausente ou inativo.",
                )
            store_by_external[d.external_store_id] = store.id
            store_tz[store.id] = store.timezone or "America/Sao_Paulo"

        if not row.storage_key:
            return await self._fail_structural(
                row,
                code=IfoodPortalOrdersErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo nao associado.",
            )
        try:
            path = resolve_storage_path(self.settings, row.storage_key)
        except ValueError:
            return await self._fail_structural(
                row,
                code=IfoodPortalOrdersErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Chave de armazenamento invalida.",
            )
        if not path.is_file():
            return await self._fail_structural(
                row,
                code=IfoodPortalOrdersErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo armazenado nao encontrado.",
            )

        # Limitação: sem lock distribuído — proteção single-process apenas.
        parse = parse_orders_workbook(
            path,
            store_by_external_id=store_by_external,
            store_timezone_by_id=store_tz,
        )
        if parse.error_code is not None:
            return await self._fail_structural(
                row,
                code=parse.error_code,
                message=parse.error_message or "Falha ao ler pedidos.",
            )

        for issue in parse.issues:
            sev = (
                IfoodPortalImportErrorSeverity.WARNING
                if issue.severity == "warning"
                else IfoodPortalImportErrorSeverity.ERROR
            )
            await self.import_service.register_error(
                tenant_id=actor.tenant_id,
                import_id=import_id,
                error_code=issue.error.code.value,
                message=issue.error.message,
                severity=sev,
                source_row_number=issue.source_row_number,
                field_name=issue.error.field_name,
                raw_value_preview=issue.error.preview,
            )

        inserted = 0
        updated = 0
        try:
            batch: list = []
            for cand in parse.orders:
                batch.append(cand)
                if len(batch) >= BATCH_SIZE:
                    i, u = await self._flush_batch(actor.tenant_id, import_id, batch)
                    inserted += i
                    updated += u
                    batch = []
            if batch:
                i, u = await self._flush_batch(actor.tenant_id, import_id, batch)
                inserted += i
                updated += u
        except Exception:  # noqa: BLE001
            await self.session.rollback()
            # re-fetch after rollback
            row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
            if row is None:
                raise
            return await self._fail_structural(
                row,
                code=IfoodPortalOrdersErrorCode.ORDER_ROW_PARSE_ERROR,
                message="Falha transacional ao persistir pedidos.",
            )

        valid_rows = inserted + updated
        duplicate_rows = parse.duplicate_rows
        rejected_rows = parse.rejected_rows

        await self.import_service.update_counters(
            row,
            total_rows=parse.data_row_count,
            valid_rows=valid_rows,
            duplicate_rows=duplicate_rows,
            rejected_rows=rejected_rows,
            parser_version=PARSER_VERSION,
        )

        if valid_rows == 0:
            target = IfoodPortalImportStatus.FAILED
            await self.import_service.transition_status(
                row,
                target,
                error_code=IfoodPortalOrdersErrorCode.NO_VALID_ORDERS.value,
                error_message="Nenhuma linha de pedido valida foi persistida.",
            )
        elif rejected_rows > 0:
            target = IfoodPortalImportStatus.COMPLETED_WITH_ERRORS
            await self.import_service.transition_status(row, target)
        else:
            target = IfoodPortalImportStatus.COMPLETED
            await self.import_service.transition_status(row, target)

        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.import.process_orders",
            resource="ifood_portal_import",
            resource_id=import_id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "status": target.value,
                "valid_rows": valid_rows,
                "inserted": inserted,
                "updated": updated,
                "duplicate_rows": duplicate_rows,
                "rejected_rows": rejected_rows,
                "parser_version": PARSER_VERSION,
            },
        )
        await self.session.commit()

        refreshed = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        assert refreshed is not None
        return {
            "id": refreshed.id,
            "status": refreshed.status,
            "layout_version": refreshed.layout_version,
            "parser_version": refreshed.parser_version,
            "total_rows": refreshed.total_rows,
            "valid_rows": refreshed.valid_rows,
            "duplicate_rows": refreshed.duplicate_rows,
            "rejected_rows": refreshed.rejected_rows,
            "inserted": inserted,
            "updated": updated,
            "error_code": refreshed.error_code,
            "error_message": refreshed.error_message,
            "notes": (
                "valid_rows = inseridos + atualizados. "
                "duplicate_rows = ocorrencias extras no arquivo. "
                "rejected_rows = linhas invalidas. "
                "Durações em segundos. Sem write na tabela canonica orders. "
                "Concorrencia: sem lock distribuido (limitacao documentada)."
            ),
        }

    async def _flush_batch(
        self, tenant_id: str, import_id: str, batch: list
    ) -> tuple[int, int]:
        inserted = 0
        updated = 0
        for cand in batch:
            fields = props_to_update_dict(cand.props)
            fields["ifood_order_uuid"] = cand.props.ifood_order_uuid
            _row, created = await self.order_repository.upsert_order(
                tenant_id=tenant_id,
                store_id=cand.store_id,
                import_id=import_id,
                layout_version="orders_v1",
                source_row_number=cand.source_row_number,
                fields=fields,
            )
            if created:
                inserted += 1
            else:
                updated += 1
        return inserted, updated

    async def _fail_structural(
        self,
        row,
        *,
        code: IfoodPortalOrdersErrorCode,
        message: str,
    ) -> dict[str, Any]:
        await self.import_service.register_error(
            tenant_id=row.tenant_id,
            import_id=row.id,
            error_code=code.value,
            message=message,
            severity=IfoodPortalImportErrorSeverity.ERROR,
        )
        row = await self.import_service.transition_status(
            row,
            IfoodPortalImportStatus.FAILED,
            error_code=code.value,
            error_message=message[:500],
        )
        await self.session.commit()
        return {
            "id": row.id,
            "status": row.status,
            "layout_version": row.layout_version,
            "parser_version": row.parser_version,
            "total_rows": row.total_rows,
            "valid_rows": row.valid_rows,
            "duplicate_rows": row.duplicate_rows,
            "rejected_rows": row.rejected_rows,
            "inserted": 0,
            "updated": 0,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "notes": "Falha estrutural; arquivo mantido no storage.",
        }
