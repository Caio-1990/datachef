"""Resolução de lojas detectadas e continue — Story 3.4 (sem parsers)."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError

from app.integrations.ifood_portal.error_codes import IfoodPortalMappingErrorCode
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalStoreMappingStatus,
)
from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.user import User
from app.repositories.store_repository import StoreRepository
from app.services.audit_service import AuditService
from app.services.ifood_portal_import_service import IfoodPortalImportService

_PROVIDER = StoreExternalProvider.IFOOD.value


def _conflict(code: IfoodPortalMappingErrorCode, message: str, **extra: Any) -> HTTPException:
    detail: dict[str, Any] = {"message": message, "error_code": code.value}
    detail.update(extra)
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(message: str = "Recurso nao encontrado.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)


class IfoodPortalMappingService:
    def __init__(self, import_service: IfoodPortalImportService) -> None:
        self.import_service = import_service
        self.session = import_service.session
        self.repository = import_service.repository
        self.store_repository = StoreRepository(self.session)

    async def list_stores(self, actor: User, import_id: str) -> dict[str, Any]:
        parent = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if parent is None:
            raise _not_found("Importacao nao encontrada.")
        rows = await self.repository.list_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        awaiting = parent.status == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
        stores = []
        pending_ids: list[str] = []
        for row in rows:
            item = await self._detected_dict(row, awaiting=awaiting)
            stores.append(item)
            if row.mapping_status != IfoodPortalStoreMappingStatus.MAPPED.value:
                pending_ids.append(row.id)
        return {
            "import_id": import_id,
            "status": parent.status,
            "stores": stores,
            "total": len(stores),
            "pending_count": len(pending_ids),
            "pending_detected_store_ids": pending_ids,
            "can_continue": awaiting and len(stores) > 0 and len(pending_ids) == 0,
        }

    async def map_store(
        self,
        actor: User,
        import_id: str,
        detected_store_id: str,
        *,
        store_id: str,
        reactivate_existing: bool = False,
        external_name: str | None = None,
    ) -> dict[str, Any]:
        parent = await self._require_awaiting(actor, import_id)
        detected = await self.repository.get_detected_store(
            tenant_id=actor.tenant_id,
            import_id=import_id,
            detected_store_id=detected_store_id,
        )
        if detected is None:
            raise _not_found("Loja detectada nao encontrada.")

        store = await self.store_repository.get_by_id_and_tenant(store_id, actor.tenant_id)
        if store is None:
            # cross-tenant ou inexistente → 404
            raise _not_found("Store nao encontrada.")
        if not store.is_active:
            raise _conflict(
                IfoodPortalMappingErrorCode.STORE_INACTIVE,
                "Store interna inativa. Reative-a em /api/stores antes de mapear.",
            )

        existing = await self.repository.find_ifood_external_identifier(
            tenant_id=actor.tenant_id,
            external_id=detected.external_store_id,
        )

        action = "reused"
        identifier_id: str

        if existing is None:
            name = (external_name or detected.external_store_name or "").strip() or None
            try:
                created = await self.store_repository.create_identifier(
                    tenant_id=actor.tenant_id,
                    store_id=store.id,
                    provider=_PROVIDER,
                    external_id=detected.external_store_id,
                    external_name=name,
                    is_active=True,
                    metadata=None,
                )
            except IntegrityError as exc:
                await self.session.rollback()
                raise _conflict(
                    IfoodPortalMappingErrorCode.EXTERNAL_IDENTIFIER_CONFLICT,
                    "Conflito ao criar identificador externo (concorrencia).",
                ) from exc
            identifier_id = created.id
            action = "created"
        elif existing.store_id != store.id:
            raise _conflict(
                IfoodPortalMappingErrorCode.MAPPING_ALREADY_POINTS_TO_OTHER_STORE,
                "Este external ID ja esta vinculado a outra store do tenant.",
                existing_store_id=existing.store_id,
            )
        elif not existing.is_active:
            if not reactivate_existing:
                raise _conflict(
                    IfoodPortalMappingErrorCode.EXTERNAL_IDENTIFIER_INACTIVE,
                    "Identificador externo inativo. Envie reactivate_existing=true.",
                )
            existing.is_active = True
            if external_name is not None:
                existing.external_name = external_name.strip() or existing.external_name
            elif detected.external_store_name and not existing.external_name:
                existing.external_name = detected.external_store_name
            await self.store_repository.save_identifier(existing)
            identifier_id = existing.id
            action = "reactivated"
        else:
            # ativo + mesma store → idempotente
            if external_name is not None:
                existing.external_name = external_name.strip() or existing.external_name
                await self.store_repository.save_identifier(existing)
            identifier_id = existing.id
            action = "reused"

        detected.store_id = store.id
        detected.matched_external_identifier_id = identifier_id
        detected.mapping_status = IfoodPortalStoreMappingStatus.MAPPED.value
        if external_name is not None:
            detected.external_store_name = external_name.strip() or detected.external_store_name
        await self.repository.save_detected_store(detected)

        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.import.store.map",
            resource="ifood_portal_import_store",
            resource_id=detected.id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "import_id": import_id,
                "external_store_id": detected.external_store_id,
                "store_id": store.id,
                "identifier_id": identifier_id,
                "identifier_action": action,
                "provider": _PROVIDER,
            },
        )
        await self.session.commit()

        awaiting = True
        item = await self._detected_dict(detected, awaiting=awaiting)
        pending = await self.repository.count_pending_mappings(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        return {
            "import_id": import_id,
            "import_status": parent.status,
            "identifier_action": action,
            "store": item,
            "pending_count": pending,
            "notes": (
                "Mapping atualizado. Continue permanece explicito "
                "(POST .../continue) quando pending_count=0."
            ),
        }

    async def unmap_store(
        self,
        actor: User,
        import_id: str,
        detected_store_id: str,
    ) -> dict[str, Any]:
        """Remove vínculo só do registro da importação. Não desativa identifier global."""
        parent = await self._require_awaiting(actor, import_id)
        detected = await self.repository.get_detected_store(
            tenant_id=actor.tenant_id,
            import_id=import_id,
            detected_store_id=detected_store_id,
        )
        if detected is None:
            raise _not_found("Loja detectada nao encontrada.")

        prev_store_id = detected.store_id
        prev_ident = detected.matched_external_identifier_id
        detected.store_id = None
        detected.matched_external_identifier_id = None

        # Reavalia status local sem alterar identifier global.
        existing = await self.repository.find_ifood_external_identifier(
            tenant_id=actor.tenant_id,
            external_id=detected.external_store_id,
        )
        if existing is None:
            detected.mapping_status = IfoodPortalStoreMappingStatus.UNMAPPED.value
        elif existing.is_active:
            # Identifier global ainda ativo, mas import desvinculada → unmapped na importação
            detected.mapping_status = IfoodPortalStoreMappingStatus.UNMAPPED.value
        else:
            detected.mapping_status = IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value
            detected.matched_external_identifier_id = existing.id

        await self.repository.save_detected_store(detected)

        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.import.store.unmap",
            resource="ifood_portal_import_store",
            resource_id=detected.id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "import_id": import_id,
                "external_store_id": detected.external_store_id,
                "previous_store_id": prev_store_id,
                "previous_identifier_id": prev_ident,
                "global_identifier_unchanged": True,
            },
        )
        await self.session.commit()

        item = await self._detected_dict(detected, awaiting=True)
        pending = await self.repository.count_pending_mappings(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        return {
            "import_id": import_id,
            "import_status": parent.status,
            "store": item,
            "pending_count": pending,
            "notes": (
                "Vinculo removido apenas desta importacao. "
                "store_external_identifiers global nao foi desativado."
            ),
        }

    async def continue_import(self, actor: User, import_id: str) -> dict[str, Any]:
        parent = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if parent is None:
            raise _not_found("Importacao nao encontrada.")

        # Idempotente: já em processing → retorna estado atual.
        if parent.status == IfoodPortalImportStatus.PROCESSING.value:
            return {
                "id": parent.id,
                "status": parent.status,
                "detected_store_count": parent.detected_store_count,
                "layout_version": parent.layout_version,
                "period_start": parent.period_start,
                "period_end": parent.period_end,
                "pending_detected_store_ids": [],
                "notes": (
                    "Importacao ja em processing (idempotente). "
                    "Use POST .../start se o parser ainda nao rodou."
                ),
            }

        if parent.status != IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
            raise _conflict(
                IfoodPortalMappingErrorCode.IMPORT_NOT_AWAITING_STORE_MAPPING,
                "Somente importacoes em awaiting_store_mapping podem continuar.",
                current_status=parent.status,
            )

        rows = await self.repository.list_detected_stores(
            tenant_id=actor.tenant_id, import_id=import_id
        )
        if not rows:
            raise _conflict(
                IfoodPortalMappingErrorCode.NO_DETECTED_STORES,
                "Nenhuma loja detectada nesta importacao.",
            )

        pending_ids: list[str] = []
        for row in rows:
            ok = await self._is_ready_for_continue(actor.tenant_id, row)
            if not ok:
                pending_ids.append(row.id)

        if pending_ids:
            raise _conflict(
                IfoodPortalMappingErrorCode.MAPPING_STILL_PENDING,
                "Ainda ha lojas pendentes de mapeamento.",
                pending_detected_store_ids=pending_ids,
            )

        parent = await self.import_service.transition_status(
            parent, IfoodPortalImportStatus.PROCESSING
        )
        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.import.continue",
            resource="ifood_portal_import",
            resource_id=parent.id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "from_status": IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value,
                "to_status": IfoodPortalImportStatus.PROCESSING.value,
                "detected_store_count": parent.detected_store_count,
            },
        )
        await self.session.commit()
        return {
            "id": parent.id,
            "status": parent.status,
            "detected_store_count": parent.detected_store_count,
            "layout_version": parent.layout_version,
            "period_start": parent.period_start,
            "period_end": parent.period_end,
            "pending_detected_store_ids": [],
            "notes": (
                "Mappings OK; status processing; parser agendado via "
                "POST .../continue ou /start (Story 3.5)."
            ),
        }

    async def _require_awaiting(self, actor: User, import_id: str):
        parent = await self.repository.get_by_id_and_tenant(import_id, actor.tenant_id)
        if parent is None:
            raise _not_found("Importacao nao encontrada.")
        if parent.status != IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
            raise _conflict(
                IfoodPortalMappingErrorCode.IMPORT_NOT_AWAITING_STORE_MAPPING,
                "Mapping so e permitido em awaiting_store_mapping.",
                current_status=parent.status,
            )
        return parent

    async def _is_ready_for_continue(
        self, tenant_id: str, row: IfoodPortalImportStoreORM
    ) -> bool:
        if row.mapping_status != IfoodPortalStoreMappingStatus.MAPPED.value:
            return False
        if not row.store_id or not row.matched_external_identifier_id:
            return False
        store = await self.store_repository.get_by_id_and_tenant(row.store_id, tenant_id)
        if store is None or not store.is_active:
            return False
        ident = await self.store_repository.get_identifier_by_id_and_tenant(
            tenant_id=tenant_id,
            identifier_id=row.matched_external_identifier_id,
        )
        if ident is None:
            return False
        if ident.tenant_id != tenant_id:
            return False
        if not ident.is_active:
            return False
        if ident.provider != _PROVIDER:
            return False
        if ident.external_id != row.external_store_id:
            return False
        if ident.store_id != row.store_id:
            return False
        return True

    async def _detected_dict(
        self, row: IfoodPortalImportStoreORM, *, awaiting: bool
    ) -> dict[str, Any]:
        store_name = None
        store_active = None
        provider = _PROVIDER
        is_mapping_active = None
        if row.store_id:
            store = await self.store_repository.get_by_id_and_tenant(
                row.store_id, row.tenant_id
            )
            if store is not None:
                store_name = store.name
                store_active = store.is_active
        if row.matched_external_identifier_id:
            ident = await self.store_repository.get_identifier_by_id_and_tenant(
                tenant_id=row.tenant_id,
                identifier_id=row.matched_external_identifier_id,
            )
            if ident is not None:
                provider = ident.provider
                is_mapping_active = ident.is_active

        actions: list[str] = []
        if awaiting:
            if row.mapping_status == IfoodPortalStoreMappingStatus.MAPPED.value:
                actions.extend(["unmap", "remap"])
            else:
                actions.append("map")
                if row.mapping_status == IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value:
                    actions.append("reactivate_and_map")

        return {
            "id": row.id,
            "external_store_id": row.external_store_id,
            "external_store_name": row.external_store_name,
            "store_id": row.store_id,
            "store_name": store_name,
            "store_is_active": store_active,
            "mapping_status": row.mapping_status,
            "matched_external_identifier_id": row.matched_external_identifier_id,
            "provider": provider,
            "is_mapping_active": is_mapping_active,
            "source_row_count": row.source_row_count,
            "allowed_actions": actions,
        }
