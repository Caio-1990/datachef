"""Orquestrador unificado de importações iFood Portal (Story 3.5).

Composição: validation → mapping/continue → parser por tipo.
BackgroundTasks in-process — sem Redis/Celery.
Limitação: job pode ser perdido em restart; 1 réplica; volume persistente.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from fastapi import HTTPException, status

from app.core.settings import Settings, get_settings
from app.integrations.ifood_portal.error_codes import IfoodPortalOrchestrationErrorCode
from app.models.ifood_portal_enums import (
    TERMINAL_STATUSES,
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStoreMappingStatus,
)
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.audit_service import AuditService
from app.services.ifood_portal_cancellations_process_service import (
    IfoodPortalCancellationsProcessService,
)
from app.services.ifood_portal_financial_process_service import (
    IfoodPortalFinancialProcessService,
)
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_orders_process_service import IfoodPortalOrdersProcessService
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

logger = logging.getLogger(__name__)

_ELIGIBLE_FOR_LOCK = (
    IfoodPortalImportStatus.UPLOADED.value,
    IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value,
    IfoodPortalImportStatus.PROCESSING.value,
)


def _conflict(code: IfoodPortalOrchestrationErrorCode, message: str, **extra: Any) -> HTTPException:
    detail: dict[str, Any] = {"message": message, "error_code": code.value}
    detail.update(extra)
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importacao nao encontrada.")


class IfoodPortalImportOrchestrator:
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

    async def prepare_start(self, actor: User, import_id: str) -> dict[str, Any]:
        """
        Valida elegibilidade, adquire lock e devolve run_id para BackgroundTasks.
        Não executa validação/parser aqui.
        """
        row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if row is None:
            raise _not_found()

        if row.status in {s.value for s in TERMINAL_STATUSES}:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.IMPORT_NOT_ELIGIBLE,
                "Importacao finalizada; reprocessamento nao suportado nesta story.",
                current_status=row.status,
            )

        if row.locked_at is not None:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.JOB_ALREADY_ACTIVE,
                "Ja existe job ativo para esta importacao.",
                current_status=row.status,
                run_id=row.run_id,
            )

        if row.status == IfoodPortalImportStatus.VALIDATING.value:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.JOB_ALREADY_ACTIVE,
                "Importacao em validating.",
                current_status=row.status,
            )

        if row.status not in _ELIGIBLE_FOR_LOCK:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.IMPORT_NOT_ELIGIBLE,
                "Status nao elegivel para orquestracao.",
                current_status=row.status,
            )

        if row.status == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
            pending = await self._pending_mapping_ids(actor.tenant_id, import_id)
            if pending:
                raise _conflict(
                    IfoodPortalOrchestrationErrorCode.MAPPING_STILL_PENDING,
                    "Ainda ha lojas pendentes de mapeamento.",
                    pending_detected_store_ids=pending,
                )

        run_id = str(uuid.uuid4())
        locked = await self.repository.try_acquire_orchestration_lock(
            import_id=import_id,
            tenant_id=actor.tenant_id,
            run_id=run_id,
            eligible_statuses=_ELIGIBLE_FOR_LOCK,
        )
        if locked is None:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.LOCK_NOT_ACQUIRED,
                "Nao foi possivel adquirir lock; outra execucao pode estar ativa.",
            )
        await self.session.commit()

        return {
            "id": locked.id,
            "status": locked.status,
            "run_id": run_id,
            "import_type": locked.import_type,
            "attempt_count": locked.attempt_count,
            "job_active": True,
            "message": "Importacao agendada para processamento em segundo plano.",
        }

    async def run(
        self,
        *,
        tenant_id: str,
        import_id: str,
        user_id: str,
        run_id: str,
    ) -> dict[str, Any]:
        """Executa o ciclo completo sob lock já adquirido."""
        started = time.monotonic()
        actor = await self._load_actor(user_id=user_id, tenant_id=tenant_id)
        row = await self.repository.get_by_id_and_tenant(import_id, tenant_id)
        if row is None or row.run_id != run_id:
            logger.warning(
                "orchestration_skip correlation_id=%s import_id=%s reason=lock_mismatch",
                run_id,
                import_id,
            )
            return {"skipped": True}

        initial_status = row.status
        import_type = row.import_type
        final_status = initial_status
        parser_result: dict[str, Any] | None = None

        try:
            if row.status == IfoodPortalImportStatus.UPLOADED.value:
                await IfoodPortalValidationService(
                    self.import_service, settings=self.settings
                ).validate(actor, import_id)
                row = await self.repository.get_by_id_and_tenant(import_id, tenant_id)
                assert row is not None

            if row.status == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
                # Retomada após mapping: avançar para processing e parsear.
                pending = await self._pending_mapping_ids(tenant_id, import_id)
                if pending:
                    final_status = row.status
                    logger.info(
                        "orchestration_awaiting_mapping correlation_id=%s "
                        "import_id=%s pending=%s",
                        run_id,
                        import_id,
                        len(pending),
                    )
                else:
                    mapping = IfoodPortalMappingService(self.import_service)
                    await mapping.continue_import(actor, import_id)
                    row = await self.repository.get_by_id_and_tenant(import_id, tenant_id)
                    assert row is not None

            if row.status == IfoodPortalImportStatus.PROCESSING.value:
                parser_result = await self._dispatch_parser(
                    actor, import_id, row.import_type
                )
                row = await self.repository.get_by_id_and_tenant(import_id, tenant_id)
                assert row is not None
                final_status = row.status
            elif row.status == IfoodPortalImportStatus.FAILED.value:
                final_status = row.status
            elif row.status == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
                final_status = row.status
            else:
                final_status = row.status

            duration_ms = int((time.monotonic() - started) * 1000)
            await AuditService(self.session).log_event(
                tenant_id=tenant_id,
                user_id=user_id,
                action="ifood_portal.import.orchestrate",
                resource="ifood_portal_import",
                resource_id=import_id,
                ip_address=None,
                user_agent=None,
                result="success",
                detail={
                    "run_id": run_id,
                    "import_type": import_type,
                    "initial_status": initial_status,
                    "final_status": final_status,
                    "duration_ms": duration_ms,
                    "total_rows": row.total_rows if row else None,
                    "valid_rows": row.valid_rows if row else None,
                    "rejected_rows": row.rejected_rows if row else None,
                    "duplicate_rows": row.duplicate_rows if row else None,
                },
            )
            await self.session.commit()
            return {
                "id": import_id,
                "status": final_status,
                "run_id": run_id,
                "parser_result": parser_result,
            }
        except HTTPException as exc:
            # Erros de negócio dos services — status já atualizado; liberar lock.
            logger.info(
                "orchestration_business_error correlation_id=%s import_id=%s detail=%s",
                run_id,
                import_id,
                exc.detail if isinstance(exc.detail, str) else "controlled",
            )
            await self.session.commit()
            return {"id": import_id, "status": "business_error", "run_id": run_id}
        except Exception:  # noqa: BLE001
            logger.exception(
                "orchestration_unexpected correlation_id=%s import_id=%s tenant_id=%s",
                run_id,
                import_id,
                tenant_id,
            )
            await self.session.rollback()
            try:
                row = await self.repository.get_by_id_and_tenant(import_id, tenant_id)
                if row is not None and row.status not in {s.value for s in TERMINAL_STATUSES}:
                    await self.import_service.register_error(
                        tenant_id=tenant_id,
                        import_id=import_id,
                        error_code=IfoodPortalOrchestrationErrorCode.UNEXPECTED_ORCHESTRATION_ERROR.value,
                        message="Falha inesperada na orquestracao.",
                        severity=IfoodPortalImportErrorSeverity.ERROR,
                    )
                    # Transição para failed conforme status atual
                    try:
                        if row.status == IfoodPortalImportStatus.UPLOADED.value:
                            await self.import_service.transition_status(
                                row, IfoodPortalImportStatus.VALIDATING
                            )
                            row = await self.repository.get_by_id_and_tenant(
                                import_id, tenant_id
                            )
                        if row and row.status in (
                            IfoodPortalImportStatus.VALIDATING.value,
                            IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value,
                            IfoodPortalImportStatus.PROCESSING.value,
                        ):
                            await self.import_service.transition_status(
                                row,
                                IfoodPortalImportStatus.FAILED,
                                error_code=IfoodPortalOrchestrationErrorCode.UNEXPECTED_ORCHESTRATION_ERROR.value,
                                error_message="Falha inesperada na orquestracao.",
                            )
                    except Exception:  # noqa: BLE001
                        pass
                    await self.session.commit()
            except Exception:  # noqa: BLE001
                await self.session.rollback()
            return {"id": import_id, "failed": True, "run_id": run_id}
        finally:
            try:
                await self.repository.release_orchestration_lock(
                    import_id=import_id, tenant_id=tenant_id, run_id=run_id
                )
                await self.session.commit()
            except Exception:  # noqa: BLE001
                await self.session.rollback()

    async def resume_from_awaiting(self, actor: User, import_id: str) -> dict[str, Any]:
        """
        Usado por /continue: exige awaiting + mappings OK, transiciona para processing,
        adquire lock e devolve dados para agendar BackgroundTasks (somente parser).
        """
        row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if row is None:
            raise _not_found()

        if row.locked_at is not None:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.JOB_ALREADY_ACTIVE,
                "Ja existe job ativo para esta importacao.",
                run_id=row.run_id,
            )

        # Reutiliza regras do mapping service (transição awaiting → processing).
        mapping = IfoodPortalMappingService(self.import_service)
        cont = await mapping.continue_import(actor, import_id)
        # continue_import já commitou; recarregar
        row = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        assert row is not None

        if row.status != IfoodPortalImportStatus.PROCESSING.value:
            return {
                **cont,
                "orchestration_scheduled": False,
                "message": cont.get("notes"),
            }

        run_id = str(uuid.uuid4())
        locked = await self.repository.try_acquire_orchestration_lock(
            import_id=import_id,
            tenant_id=actor.tenant_id,
            run_id=run_id,
            eligible_statuses=(IfoodPortalImportStatus.PROCESSING.value,),
        )
        if locked is None:
            raise _conflict(
                IfoodPortalOrchestrationErrorCode.LOCK_NOT_ACQUIRED,
                "Nao foi possivel adquirir lock apos continue.",
            )
        await self.session.commit()
        return {
            "id": locked.id,
            "status": locked.status,
            "run_id": run_id,
            "import_type": locked.import_type,
            "detected_store_count": locked.detected_store_count,
            "layout_version": locked.layout_version,
            "period_start": locked.period_start,
            "period_end": locked.period_end,
            "pending_detected_store_ids": [],
            "orchestration_scheduled": True,
            "notes": (
                "Mappings OK; importacao em processing; "
                "parser agendado em segundo plano via orquestrador."
            ),
        }

    async def _dispatch_parser(
        self, actor: User, import_id: str, import_type: str
    ) -> dict[str, Any]:
        if import_type == IfoodPortalImportType.ORDERS.value:
            return await IfoodPortalOrdersProcessService(
                self.import_service, settings=self.settings
            ).process_orders(actor, import_id)
        if import_type == IfoodPortalImportType.FINANCIAL_RECONCILIATION.value:
            return await IfoodPortalFinancialProcessService(
                self.import_service, settings=self.settings
            ).process_financial_reconciliation(actor, import_id)
        if import_type == IfoodPortalImportType.CANCELLATIONS.value:
            return await IfoodPortalCancellationsProcessService(
                self.import_service, settings=self.settings
            ).process_cancellations(actor, import_id)
        raise _conflict(
            IfoodPortalOrchestrationErrorCode.IMPORT_TYPE_UNSUPPORTED,
            "Tipo de importacao nao suportado pelo orquestrador.",
            import_type=import_type,
        )

    async def _pending_mapping_ids(self, tenant_id: str, import_id: str) -> list[str]:
        rows = await self.repository.list_detected_stores(
            tenant_id=tenant_id, import_id=import_id
        )
        return [
            row.id
            for row in rows
            if row.mapping_status != IfoodPortalStoreMappingStatus.MAPPED.value
            or not row.store_id
            or not row.matched_external_identifier_id
        ]

    async def _load_actor(self, *, user_id: str, tenant_id: str) -> User:
        account = await self.session.get(UserAccountORM, user_id)
        if account is None or account.tenant_id != tenant_id:
            # Fallback mínimo para jobs — role Admin Tenant
            return User(
                id=user_id,
                email="orchestration@internal",
                full_name="Orchestration",
                tenant_id=tenant_id,
                role=UserRole.ADMIN_TENANT,
                role_id=2,
                is_active=True,
            )
        role_orm = await self.session.get(UserRoleORM, account.role_id)
        role = UserRole.ADMIN_TENANT
        if role_orm is not None:
            try:
                role = UserRole(role_orm.code)
            except ValueError:
                role = UserRole.ADMIN_TENANT
        return User(
            id=account.id,
            email=account.email,
            full_name=account.full_name,
            tenant_id=account.tenant_id,
            role=role,
            role_id=account.role_id,
            is_active=account.is_active,
        )


async def run_orchestration_job(
    *,
    tenant_id: str,
    import_id: str,
    user_id: str,
    run_id: str,
) -> None:
    """Entry-point para FastAPI BackgroundTasks — sessão própria."""
    from app.db.session import SessionLocal

    async with SessionLocal() as session:
        service = IfoodPortalImportService(session)
        orch = IfoodPortalImportOrchestrator(service)
        await orch.run(
            tenant_id=tenant_id,
            import_id=import_id,
            user_id=user_id,
            run_id=run_id,
        )
