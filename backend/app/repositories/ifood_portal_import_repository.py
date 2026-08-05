"""Repositório de importações iFood Portal (Story 3.1)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_enums import HASH_DEDUPE_STATUSES, IfoodPortalStoreMappingStatus
from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM
from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import StoreExternalIdentifierORM


class IfoodPortalImportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_imports(
        self,
        tenant_id: str,
        *,
        import_type: str | None = None,
        status: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[IfoodPortalImportORM]:
        stmt = select(IfoodPortalImportORM).where(IfoodPortalImportORM.tenant_id == tenant_id)
        if import_type is not None:
            stmt = stmt.where(IfoodPortalImportORM.import_type == import_type)
        if status is not None:
            stmt = stmt.where(IfoodPortalImportORM.status == status)
        if created_from is not None:
            stmt = stmt.where(IfoodPortalImportORM.created_at >= created_from)
        if created_to is not None:
            stmt = stmt.where(IfoodPortalImportORM.created_at <= created_to)
        stmt = (
            stmt.order_by(IfoodPortalImportORM.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_imports(
        self,
        tenant_id: str,
        *,
        import_type: str | None = None,
        status: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(IfoodPortalImportORM)
            .where(IfoodPortalImportORM.tenant_id == tenant_id)
        )
        if import_type is not None:
            stmt = stmt.where(IfoodPortalImportORM.import_type == import_type)
        if status is not None:
            stmt = stmt.where(IfoodPortalImportORM.status == status)
        if created_from is not None:
            stmt = stmt.where(IfoodPortalImportORM.created_at >= created_from)
        if created_to is not None:
            stmt = stmt.where(IfoodPortalImportORM.created_at <= created_to)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def get_by_id_and_tenant(
        self, import_id: str, tenant_id: str
    ) -> IfoodPortalImportORM | None:
        result = await self.session.execute(
            select(IfoodPortalImportORM).where(
                IfoodPortalImportORM.id == import_id,
                IfoodPortalImportORM.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_errors(
        self,
        *,
        tenant_id: str,
        import_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> list[IfoodPortalImportErrorORM]:
        stmt = (
            select(IfoodPortalImportErrorORM)
            .where(
                IfoodPortalImportErrorORM.tenant_id == tenant_id,
                IfoodPortalImportErrorORM.import_id == import_id,
            )
            .order_by(
                IfoodPortalImportErrorORM.source_row_number.nulls_last(),
                IfoodPortalImportErrorORM.created_at,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_errors(self, *, tenant_id: str, import_id: str) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(IfoodPortalImportErrorORM)
            .where(
                IfoodPortalImportErrorORM.tenant_id == tenant_id,
                IfoodPortalImportErrorORM.import_id == import_id,
            )
        )
        return int(result.scalar_one())

    async def count_by_status(self, tenant_id: str) -> dict[str, int]:
        result = await self.session.execute(
            select(IfoodPortalImportORM.status, func.count())
            .where(IfoodPortalImportORM.tenant_id == tenant_id)
            .group_by(IfoodPortalImportORM.status)
        )
        return {status: int(count) for status, count in result.all()}

    async def find_hash_conflict(
        self,
        *,
        tenant_id: str,
        import_type: str,
        file_sha256: str,
        exclude_id: str | None = None,
    ) -> IfoodPortalImportORM | None:
        """Mesmo hash + tipo + tenant em status ativo/sucesso (dedupe service — Story 3.2+)."""
        statuses = [s.value for s in HASH_DEDUPE_STATUSES]
        stmt = select(IfoodPortalImportORM).where(
            IfoodPortalImportORM.tenant_id == tenant_id,
            IfoodPortalImportORM.import_type == import_type,
            IfoodPortalImportORM.file_sha256 == file_sha256,
            IfoodPortalImportORM.status.in_(statuses),
        )
        if exclude_id is not None:
            stmt = stmt.where(IfoodPortalImportORM.id != exclude_id)
        result = await self.session.execute(stmt.limit(1))
        return result.scalar_one_or_none()

    async def create_pending(
        self,
        *,
        tenant_id: str,
        import_type: str,
        uploaded_by_user_id: str | None = None,
    ) -> IfoodPortalImportORM:
        row = IfoodPortalImportORM(
            tenant_id=tenant_id,
            import_type=import_type,
            uploaded_by_user_id=uploaded_by_user_id,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def save(self, row: IfoodPortalImportORM) -> IfoodPortalImportORM:
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def try_acquire_orchestration_lock(
        self,
        *,
        import_id: str,
        tenant_id: str,
        run_id: str,
        eligible_statuses: tuple[str, ...],
    ) -> IfoodPortalImportORM | None:
        """
        Lock lógico: UPDATE condicional onde locked_at IS NULL.
        Retorna a linha se adquiriu; None se conflito.
        """
        from datetime import UTC, datetime

        from sqlalchemy import update

        now = datetime.now(UTC)
        stmt = (
            update(IfoodPortalImportORM)
            .where(
                IfoodPortalImportORM.id == import_id,
                IfoodPortalImportORM.tenant_id == tenant_id,
                IfoodPortalImportORM.locked_at.is_(None),
                IfoodPortalImportORM.status.in_(eligible_statuses),
            )
            .values(
                run_id=run_id,
                locked_at=now,
                last_attempt_at=now,
                attempt_count=IfoodPortalImportORM.attempt_count + 1,
            )
        )
        result = await self.session.execute(stmt)
        if result.rowcount != 1:
            return None
        await self.session.flush()
        return await self.get_by_id_and_tenant(import_id, tenant_id)

    async def release_orchestration_lock(
        self,
        *,
        import_id: str,
        tenant_id: str,
        run_id: str | None = None,
    ) -> None:
        """Libera lock. Se run_id informado, só libera se coincidir."""
        from sqlalchemy import update

        conditions = [
            IfoodPortalImportORM.id == import_id,
            IfoodPortalImportORM.tenant_id == tenant_id,
        ]
        if run_id is not None:
            conditions.append(IfoodPortalImportORM.run_id == run_id)
        stmt = (
            update(IfoodPortalImportORM)
            .where(*conditions)
            .values(locked_at=None)
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def add_error(self, error: IfoodPortalImportErrorORM) -> IfoodPortalImportErrorORM:
        self.session.add(error)
        await self.session.flush()
        await self.session.refresh(error)
        return error

    async def delete_detected_stores(self, *, tenant_id: str, import_id: str) -> int:
        rows = await self.list_detected_stores(tenant_id=tenant_id, import_id=import_id)
        for row in rows:
            await self.session.delete(row)
        await self.session.flush()
        return len(rows)

    async def list_detected_stores(
        self,
        *,
        tenant_id: str,
        import_id: str,
    ) -> list[IfoodPortalImportStoreORM]:
        result = await self.session.execute(
            select(IfoodPortalImportStoreORM)
            .where(
                IfoodPortalImportStoreORM.tenant_id == tenant_id,
                IfoodPortalImportStoreORM.import_id == import_id,
            )
            .order_by(IfoodPortalImportStoreORM.external_store_id)
        )
        return list(result.scalars().all())

    async def get_detected_store(
        self,
        *,
        tenant_id: str,
        import_id: str,
        detected_store_id: str,
    ) -> IfoodPortalImportStoreORM | None:
        result = await self.session.execute(
            select(IfoodPortalImportStoreORM).where(
                IfoodPortalImportStoreORM.id == detected_store_id,
                IfoodPortalImportStoreORM.tenant_id == tenant_id,
                IfoodPortalImportStoreORM.import_id == import_id,
            )
        )
        return result.scalar_one_or_none()

    async def add_detected_store(
        self, row: IfoodPortalImportStoreORM
    ) -> IfoodPortalImportStoreORM:
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def save_detected_store(
        self, row: IfoodPortalImportStoreORM
    ) -> IfoodPortalImportStoreORM:
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def count_pending_mappings(self, *, tenant_id: str, import_id: str) -> int:
        pending = [
            IfoodPortalStoreMappingStatus.UNMAPPED.value,
            IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value,
            IfoodPortalStoreMappingStatus.AMBIGUOUS.value,
        ]
        result = await self.session.execute(
            select(func.count())
            .select_from(IfoodPortalImportStoreORM)
            .where(
                IfoodPortalImportStoreORM.tenant_id == tenant_id,
                IfoodPortalImportStoreORM.import_id == import_id,
                IfoodPortalImportStoreORM.mapping_status.in_(pending),
            )
        )
        return int(result.scalar_one())

    async def find_ifood_external_identifier(
        self,
        *,
        tenant_id: str,
        external_id: str,
    ) -> StoreExternalIdentifierORM | None:
        result = await self.session.execute(
            select(StoreExternalIdentifierORM).where(
                StoreExternalIdentifierORM.tenant_id == tenant_id,
                StoreExternalIdentifierORM.provider == StoreExternalProvider.IFOOD.value,
                StoreExternalIdentifierORM.external_id == external_id,
            )
        )
        return result.scalar_one_or_none()
