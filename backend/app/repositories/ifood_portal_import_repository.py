"""Repositório de importações iFood Portal (Story 3.1)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_enums import ACTIVE_OR_SUCCESS_STATUSES_FOR_HASH
from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM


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
        statuses = [s.value for s in ACTIVE_OR_SUCCESS_STATUSES_FOR_HASH]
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

    async def add_error(self, error: IfoodPortalImportErrorORM) -> IfoodPortalImportErrorORM:
        self.session.add(error)
        await self.session.flush()
        await self.session.refresh(error)
        return error
