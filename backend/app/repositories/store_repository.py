"""Persistência de stores e identificadores externos (Story 1.3)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.store import StoreORM
from app.models.store_external_identifier import StoreExternalIdentifierORM


class StoreRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_tenant(
        self,
        tenant_id: str,
        *,
        is_active: bool | None = None,
    ) -> list[StoreORM]:
        stmt = select(StoreORM).where(StoreORM.tenant_id == tenant_id)
        if is_active is not None:
            stmt = stmt.where(StoreORM.is_active.is_(is_active))
        stmt = stmt.order_by(StoreORM.name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id_and_tenant(self, store_id: str, tenant_id: str) -> StoreORM | None:
        result = await self.session.execute(
            select(StoreORM).where(
                StoreORM.id == store_id,
                StoreORM.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_slug_and_tenant(self, slug: str, tenant_id: str) -> StoreORM | None:
        result = await self.session.execute(
            select(StoreORM).where(
                StoreORM.slug == slug,
                StoreORM.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        tenant_id: str,
        name: str,
        slug: str,
        legal_name: str | None,
        document_number: str | None,
        timezone: str,
        is_active: bool,
    ) -> StoreORM:
        store = StoreORM(
            tenant_id=tenant_id,
            name=name,
            slug=slug,
            legal_name=legal_name,
            document_number=document_number,
            timezone=timezone,
            is_active=is_active,
        )
        self.session.add(store)
        await self.session.flush()
        await self.session.refresh(store)
        return store

    async def save(self, store: StoreORM) -> StoreORM:
        await self.session.flush()
        await self.session.refresh(store)
        return store

    async def list_identifiers(
        self,
        *,
        tenant_id: str,
        store_id: str,
        is_active: bool | None = None,
    ) -> list[StoreExternalIdentifierORM]:
        stmt = select(StoreExternalIdentifierORM).where(
            StoreExternalIdentifierORM.tenant_id == tenant_id,
            StoreExternalIdentifierORM.store_id == store_id,
        )
        if is_active is not None:
            stmt = stmt.where(StoreExternalIdentifierORM.is_active.is_(is_active))
        stmt = stmt.order_by(
            StoreExternalIdentifierORM.provider,
            StoreExternalIdentifierORM.external_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_identifier_by_id(
        self,
        *,
        tenant_id: str,
        store_id: str,
        identifier_id: str,
    ) -> StoreExternalIdentifierORM | None:
        result = await self.session.execute(
            select(StoreExternalIdentifierORM).where(
                StoreExternalIdentifierORM.id == identifier_id,
                StoreExternalIdentifierORM.tenant_id == tenant_id,
                StoreExternalIdentifierORM.store_id == store_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_identifier_by_id_and_tenant(
        self,
        *,
        tenant_id: str,
        identifier_id: str,
    ) -> StoreExternalIdentifierORM | None:
        result = await self.session.execute(
            select(StoreExternalIdentifierORM).where(
                StoreExternalIdentifierORM.id == identifier_id,
                StoreExternalIdentifierORM.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def find_identifier_conflict(
        self,
        *,
        tenant_id: str,
        provider: str,
        external_id: str,
        exclude_id: str | None = None,
    ) -> StoreExternalIdentifierORM | None:
        stmt = select(StoreExternalIdentifierORM).where(
            StoreExternalIdentifierORM.tenant_id == tenant_id,
            StoreExternalIdentifierORM.provider == provider,
            StoreExternalIdentifierORM.external_id == external_id,
        )
        if exclude_id is not None:
            stmt = stmt.where(StoreExternalIdentifierORM.id != exclude_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_identifier(
        self,
        *,
        tenant_id: str,
        store_id: str,
        provider: str,
        external_id: str,
        external_name: str | None,
        is_active: bool,
        metadata: dict[str, Any] | None,
    ) -> StoreExternalIdentifierORM:
        row = StoreExternalIdentifierORM(
            tenant_id=tenant_id,
            store_id=store_id,
            provider=provider,
            external_id=external_id,
            external_name=external_name,
            is_active=is_active,
            extra_metadata=metadata,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def save_identifier(
        self,
        row: StoreExternalIdentifierORM,
    ) -> StoreExternalIdentifierORM:
        await self.session.flush()
        await self.session.refresh(row)
        return row
