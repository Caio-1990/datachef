"""Repositório de lançamentos financeiros iFood Portal (Story 5.1)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
from app.models.ifood_portal_order import IfoodPortalOrderORM


class IfoodPortalFinancialEntryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_portal_order_id(
        self,
        *,
        tenant_id: str,
        store_id: str,
        ifood_order_uuid: str,
    ) -> str | None:
        result = await self.session.execute(
            select(IfoodPortalOrderORM.id).where(
                IfoodPortalOrderORM.tenant_id == tenant_id,
                IfoodPortalOrderORM.store_id == store_id,
                IfoodPortalOrderORM.ifood_order_uuid == ifood_order_uuid,
            )
        )
        return result.scalar_one_or_none()

    async def insert_entry(
        self,
        *,
        tenant_id: str,
        store_id: str,
        import_id: str,
        layout_version: str,
        source_row_number: int,
        fields: dict[str, Any],
    ) -> IfoodPortalFinancialEntryORM:
        row = IfoodPortalFinancialEntryORM(
            tenant_id=tenant_id,
            store_id=store_id,
            import_id=import_id,
            layout_version=layout_version,
            source_row_number=source_row_number,
            **fields,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def insert_batch(
        self,
        *,
        tenant_id: str,
        import_id: str,
        layout_version: str,
        items: list[tuple[str, int, dict[str, Any]]],
    ) -> int:
        """items: list of (store_id, source_row_number, fields). Returns count inserted."""
        for store_id, source_row_number, fields in items:
            self.session.add(
                IfoodPortalFinancialEntryORM(
                    tenant_id=tenant_id,
                    store_id=store_id,
                    import_id=import_id,
                    layout_version=layout_version,
                    source_row_number=source_row_number,
                    **fields,
                )
            )
        await self.session.flush()
        return len(items)
