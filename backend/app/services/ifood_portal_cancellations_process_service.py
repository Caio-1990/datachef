"""Processamento de cancelamentos — Story 6.1 (endpoint explícito)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status

from app.core.settings import Settings, get_settings
from app.integrations.ifood_portal.cancellations_mapper import props_to_insert_dict
from app.integrations.ifood_portal.cancellations_parser import parse_cancellations_workbook
from app.integrations.ifood_portal.error_codes import IfoodPortalCancellationsErrorCode
from app.models.ifood_portal_cancellation import IfoodPortalCancellationMatchMethod
from app.models.ifood_portal_enums import (
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStoreMappingStatus,
)
from app.models.user import User
from app.repositories.ifood_portal_cancellation_repository import (
    IfoodPortalCancellationRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.audit_service import AuditService
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_upload_service import resolve_storage_path

BATCH_SIZE = 200
PARSER_VERSION = "cancellations_parser_v1"


def _conflict(
    code: IfoodPortalCancellationsErrorCode, message: str, **extra: Any
) -> HTTPException:
    detail: dict[str, Any] = {"message": message, "error_code": code.value}
    detail.update(extra)
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(message: str = "Importacao nao encontrada.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)


class IfoodPortalCancellationsProcessService:
    def __init__(
        self,
        import_service: IfoodPortalImportService,
        *,
        settings: Settings | None = None,
    ) -> None:
        self.import_service = import_service
        self.session = import_service.session
        self.repository = import_service.repository
        self.cancellation_repository = IfoodPortalCancellationRepository(self.session)
        self.store_repository = StoreRepository(self.session)
        self.settings = settings or get_settings()

    async def process_cancellations(self, actor: User, import_id: str) -> dict[str, Any]:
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
                IfoodPortalCancellationsErrorCode.IMPORT_NOT_PROCESSING,
                "Importacao ja finalizada; reprocessamento nao suportado nesta story.",
                current_status=row.status,
            )

        if row.status != IfoodPortalImportStatus.PROCESSING.value:
            raise _conflict(
                IfoodPortalCancellationsErrorCode.IMPORT_NOT_PROCESSING,
                "Somente importacoes em processing podem processar cancelamentos.",
                current_status=row.status,
            )

        if row.import_type != IfoodPortalImportType.CANCELLATIONS.value:
            raise _conflict(
                IfoodPortalCancellationsErrorCode.IMPORT_TYPE_NOT_CANCELLATIONS,
                "Tipo de importacao nao e cancellations.",
                import_type=row.import_type,
            )

        if row.layout_version != "cancellations_v1":
            raise _conflict(
                IfoodPortalCancellationsErrorCode.LAYOUT_VERSION_UNSUPPORTED,
                "Layout nao suportado para parser de cancelamentos.",
                layout_version=row.layout_version,
            )

        detected = await self.repository.list_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        if not detected:
            return await self._fail_structural(
                row,
                code=IfoodPortalCancellationsErrorCode.MAPPING_INCOMPLETE,
                message="Nenhuma loja detectada para processar.",
            )

        store_by_external: dict[str, str] = {}
        store_tz: dict[str, str] = {}
        for d in detected:
            if d.mapping_status != IfoodPortalStoreMappingStatus.MAPPED.value:
                raise _conflict(
                    IfoodPortalCancellationsErrorCode.MAPPING_INCOMPLETE,
                    "Ha lojas detectadas sem mapping ativo.",
                )
            if not d.store_id or not d.matched_external_identifier_id:
                raise _conflict(
                    IfoodPortalCancellationsErrorCode.MAPPING_INCOMPLETE,
                    "Mapping incompleto em loja detectada.",
                )
            store = await self.store_repository.get_by_id_and_tenant(
                d.store_id, actor.tenant_id
            )
            if store is None or not store.is_active:
                raise _conflict(
                    IfoodPortalCancellationsErrorCode.MAPPING_INCOMPLETE,
                    "Store interna ausente ou inativa.",
                )
            ident = await self.store_repository.get_identifier_by_id_and_tenant(
                tenant_id=actor.tenant_id,
                identifier_id=d.matched_external_identifier_id,
            )
            if ident is None or not ident.is_active:
                raise _conflict(
                    IfoodPortalCancellationsErrorCode.MAPPING_INCOMPLETE,
                    "Identificador externo ausente ou inativo.",
                )
            store_by_external[d.external_store_id] = store.id
            store_tz[store.id] = store.timezone or "America/Sao_Paulo"

        if not row.storage_key:
            return await self._fail_structural(
                row,
                code=IfoodPortalCancellationsErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo nao associado.",
            )
        try:
            path = resolve_storage_path(self.settings, row.storage_key)
        except ValueError:
            return await self._fail_structural(
                row,
                code=IfoodPortalCancellationsErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Chave de armazenamento invalida.",
            )
        if not path.is_file():
            return await self._fail_structural(
                row,
                code=IfoodPortalCancellationsErrorCode.STORAGE_FILE_NOT_FOUND,
                message="Arquivo armazenado nao encontrado.",
            )

        # Limitação: sem lock distribuído — proteção single-process apenas.
        parse = parse_cancellations_workbook(
            path,
            tenant_id=actor.tenant_id,
            store_by_external_id=store_by_external,
            store_timezone_by_id=store_tz,
        )
        if parse.error_code is not None:
            return await self._fail_structural(
                row,
                code=parse.error_code,
                message=parse.error_message or "Falha ao ler cancelamentos.",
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
        matched_exact = 0
        matched_window = 0
        unresolved = 0
        try:
            batch: list = []
            for cand in parse.cancellations:
                batch.append(cand)
                if len(batch) >= BATCH_SIZE:
                    i, e, w, u = await self._flush_batch(
                        actor.tenant_id, import_id, batch
                    )
                    inserted += i
                    matched_exact += e
                    matched_window += w
                    unresolved += u
                    batch = []
            if batch:
                i, e, w, u = await self._flush_batch(actor.tenant_id, import_id, batch)
                inserted += i
                matched_exact += e
                matched_window += w
                unresolved += u
        except Exception:  # noqa: BLE001
            await self.session.rollback()
            row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
            if row is None:
                raise
            return await self._fail_structural(
                row,
                code=IfoodPortalCancellationsErrorCode.CANCELLATION_ROW_PARSE_ERROR,
                message="Falha transacional ao persistir cancelamentos.",
            )

        valid_rows = inserted
        await self.import_service.update_counters(
            row,
            total_rows=parse.data_row_count,
            valid_rows=valid_rows,
            duplicate_rows=parse.duplicate_rows,
            rejected_rows=parse.rejected_rows,
            parser_version=PARSER_VERSION,
        )

        if valid_rows == 0:
            target = IfoodPortalImportStatus.FAILED
            await self.import_service.transition_status(
                row,
                target,
                error_code=IfoodPortalCancellationsErrorCode.NO_VALID_CANCELLATIONS.value,
                error_message="Nenhum cancelamento valido foi persistido.",
            )
        elif parse.rejected_rows > 0:
            target = IfoodPortalImportStatus.COMPLETED_WITH_ERRORS
            await self.import_service.transition_status(row, target)
        else:
            target = IfoodPortalImportStatus.COMPLETED
            await self.import_service.transition_status(row, target)

        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.import.process_cancellations",
            resource="ifood_portal_import",
            resource_id=import_id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "status": target.value,
                "valid_rows": valid_rows,
                "matched_exact": matched_exact,
                "matched_time_window": matched_window,
                "unresolved": unresolved,
                "duplicate_rows": parse.duplicate_rows,
                "rejected_rows": parse.rejected_rows,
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
            "matched_exact": matched_exact,
            "matched_time_window": matched_window,
            "unresolved": unresolved,
            "error_code": refreshed.error_code,
            "error_message": refreshed.error_message,
            "notes": (
                "valid_rows = cancelamentos persistidos (com ou sem match). "
                "duplicate_rows = fingerprints repetidos (informativo). "
                "Matching: exact → time_window ±5min → unresolved. "
                "Sem tabela filha de itens (texto sanitizado). "
                "Sem inferencia de ressarcimento. Sem write em orders. "
                "Concorrencia: sem lock distribuido."
            ),
        }

    async def _flush_batch(
        self, tenant_id: str, import_id: str, batch: list
    ) -> tuple[int, int, int, int]:
        inserted = 0
        exact_n = 0
        window_n = 0
        unresolved_n = 0
        items: list[tuple[str, int, dict]] = []

        for cand in batch:
            props = cand.props
            (
                order_id,
                order_uuid,
                method,
                diff,
                warn_code,
            ) = await self.cancellation_repository.match_portal_order(
                tenant_id=tenant_id,
                store_id=cand.store_id,
                short_id=props.ifood_order_short_id,
                ordered_at=props.ordered_at,
            )
            props.ifood_portal_order_id = order_id
            props.ifood_order_uuid = order_uuid
            props.match_method = method
            props.match_time_difference_seconds = diff

            if method == IfoodPortalCancellationMatchMethod.EXACT:
                exact_n += 1
            elif method == IfoodPortalCancellationMatchMethod.TIME_WINDOW:
                window_n += 1
            else:
                unresolved_n += 1
                code = (
                    IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_MATCH_AMBIGUOUS
                    if warn_code == "CANCELLATION_ORDER_MATCH_AMBIGUOUS"
                    else IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_NOT_FOUND
                )
                await self.import_service.register_error(
                    tenant_id=tenant_id,
                    import_id=import_id,
                    error_code=code.value,
                    message=(
                        "Matching ambiguo; cancelamento persistido sem vinculo."
                        if code
                        == IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_MATCH_AMBIGUOUS
                        else "Pedido Portal nao encontrado; cancelamento persistido sem vinculo."
                    ),
                    severity=IfoodPortalImportErrorSeverity.WARNING,
                    source_row_number=cand.source_row_number,
                    field_name="ifood_order_short_id",
                    raw_value_preview=props.ifood_order_short_id[:80],
                )

            items.append(
                (cand.store_id, cand.source_row_number, props_to_insert_dict(props))
            )
            inserted += 1

        await self.cancellation_repository.insert_batch(
            tenant_id=tenant_id,
            import_id=import_id,
            layout_version="cancellations_v1",
            items=items,
        )
        return inserted, exact_n, window_n, unresolved_n

    async def _fail_structural(
        self,
        row,
        *,
        code: IfoodPortalCancellationsErrorCode,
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
            "matched_exact": 0,
            "matched_time_window": 0,
            "unresolved": 0,
            "error_code": row.error_code,
            "error_message": row.error_message,
            "notes": "Falha estrutural; arquivo mantido no storage.",
        }
