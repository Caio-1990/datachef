"""Repositório de cancelamentos iFood Portal + matching (Story 6.1)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_cancellation import (
    MATCH_TIME_WINDOW_SECONDS,
    IfoodPortalCancellationMatchMethod,
    IfoodPortalCancellationORM,
)
from app.models.ifood_portal_order import IfoodPortalOrderORM


def _as_utc(dt: datetime) -> datetime:
    """Normaliza para UTC aware (SQLite pode devolver naive)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class IfoodPortalCancellationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def match_portal_order(
        self,
        *,
        tenant_id: str,
        store_id: str,
        short_id: str,
        ordered_at: datetime,
    ) -> tuple[str | None, str | None, str, int | None, str | None]:
        """
        Retorna:
        (order_id, order_uuid, match_method, diff_seconds, warning_code)
        Comparação temporal em Python (compatível SQLite/Postgres).
        """
        cancel_at = _as_utc(ordered_at)

        result = await self.session.execute(
            select(IfoodPortalOrderORM).where(
                IfoodPortalOrderORM.tenant_id == tenant_id,
                IfoodPortalOrderORM.store_id == store_id,
                IfoodPortalOrderORM.ifood_order_short_id == short_id,
            )
        )
        candidates = list(result.scalars().all())
        if not candidates:
            return (
                None,
                None,
                IfoodPortalCancellationMatchMethod.UNRESOLVED,
                None,
                "CANCELLATION_ORDER_NOT_FOUND",
            )

        # Etapa 1 — exact
        exact = [c for c in candidates if _as_utc(c.ordered_at) == cancel_at]
        if len(exact) == 1:
            row = exact[0]
            return (
                row.id,
                row.ifood_order_uuid,
                IfoodPortalCancellationMatchMethod.EXACT,
                0,
                None,
            )
        if len(exact) > 1:
            return (
                None,
                None,
                IfoodPortalCancellationMatchMethod.UNRESOLVED,
                None,
                "CANCELLATION_ORDER_MATCH_AMBIGUOUS",
            )

        # Etapa 2 — janela ±5 min (somente se exatamente 1 candidato)
        window = [
            c
            for c in candidates
            if abs((_as_utc(c.ordered_at) - cancel_at).total_seconds())
            <= MATCH_TIME_WINDOW_SECONDS
        ]
        if len(window) == 1:
            row = window[0]
            diff = abs(int((_as_utc(row.ordered_at) - cancel_at).total_seconds()))
            return (
                row.id,
                row.ifood_order_uuid,
                IfoodPortalCancellationMatchMethod.TIME_WINDOW,
                diff,
                None,
            )
        if len(window) > 1:
            return (
                None,
                None,
                IfoodPortalCancellationMatchMethod.UNRESOLVED,
                None,
                "CANCELLATION_ORDER_MATCH_AMBIGUOUS",
            )

        return (
            None,
            None,
            IfoodPortalCancellationMatchMethod.UNRESOLVED,
            None,
            "CANCELLATION_ORDER_NOT_FOUND",
        )

    async def insert_batch(
        self,
        *,
        tenant_id: str,
        import_id: str,
        layout_version: str,
        items: list[tuple[str, int, dict[str, Any]]],
    ) -> int:
        for store_id, source_row_number, fields in items:
            self.session.add(
                IfoodPortalCancellationORM(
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
