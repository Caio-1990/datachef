"""Repositório de pedidos iFood Portal (Story 4.1)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_order import IfoodPortalOrderORM


class IfoodPortalOrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_natural_key(
        self,
        *,
        tenant_id: str,
        store_id: str,
        ifood_order_uuid: str,
    ) -> IfoodPortalOrderORM | None:
        result = await self.session.execute(
            select(IfoodPortalOrderORM).where(
                IfoodPortalOrderORM.tenant_id == tenant_id,
                IfoodPortalOrderORM.store_id == store_id,
                IfoodPortalOrderORM.ifood_order_uuid == ifood_order_uuid,
            )
        )
        return result.scalar_one_or_none()

    async def upsert_order(
        self,
        *,
        tenant_id: str,
        store_id: str,
        import_id: str,
        layout_version: str,
        source_row_number: int,
        fields: dict[str, Any],
    ) -> tuple[IfoodPortalOrderORM, bool]:
        """
        Upsert por (tenant_id, store_id, ifood_order_uuid).
        Retorna (row, created).
        None em fields não sobrescreve valores existentes no update.
        """
        uuid_val = fields["ifood_order_uuid"]
        existing = await self.get_by_natural_key(
            tenant_id=tenant_id,
            store_id=store_id,
            ifood_order_uuid=uuid_val,
        )
        if existing is None:
            row = IfoodPortalOrderORM(
                tenant_id=tenant_id,
                store_id=store_id,
                import_id=import_id,
                first_import_id=import_id,
                last_import_id=import_id,
                source_row_number=source_row_number,
                layout_version=layout_version,
                **fields,
            )
            self.session.add(row)
            await self.session.flush()
            await self.session.refresh(row)
            return row, True

        # update: não apagar com None
        for key, value in fields.items():
            if key == "ifood_order_uuid":
                continue
            if value is None:
                continue
            setattr(existing, key, value)
        existing.import_id = import_id
        existing.last_import_id = import_id
        existing.source_row_number = source_row_number
        existing.layout_version = layout_version
        existing.updated_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(existing)
        return existing, False
