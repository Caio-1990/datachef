"""Consultas auxiliares de qualidade — Visão Geral (Story 4.3).

KPIs principais vêm dos services especializados; aqui só disponibilidade de imports.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_enums import IfoodPortalImportStatus, IfoodPortalImportType
from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
from app.models.ifood_portal_import import IfoodPortalImportORM


class IfoodPortalOverviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def last_completed_import_at(
        self, *, tenant_id: str, import_type: str
    ) -> datetime | None:
        stmt = (
            select(func.max(IfoodPortalImportORM.completed_at))
            .where(
                and_(
                    IfoodPortalImportORM.tenant_id == tenant_id,
                    IfoodPortalImportORM.import_type == import_type,
                    IfoodPortalImportORM.status.in_(
                        [
                            IfoodPortalImportStatus.COMPLETED.value,
                            IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value,
                        ]
                    ),
                )
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def count_completed_with_errors(self, *, tenant_id: str) -> int:
        stmt = select(func.count()).select_from(IfoodPortalImportORM).where(
            and_(
                IfoodPortalImportORM.tenant_id == tenant_id,
                IfoodPortalImportORM.status
                == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value,
            )
        )
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def financial_store_ids(
        self,
        *,
        tenant_id: str,
        competence_from: Any,
        competence_to: Any,
        store_ids: list[str] | None,
    ) -> set[str]:
        clauses = [IfoodPortalFinancialEntryORM.tenant_id == tenant_id]
        if competence_from is not None:
            clauses.append(IfoodPortalFinancialEntryORM.competence >= competence_from)
        if competence_to is not None:
            clauses.append(IfoodPortalFinancialEntryORM.competence <= competence_to)
        if store_ids is not None:
            if not store_ids:
                return set()
            clauses.append(IfoodPortalFinancialEntryORM.store_id.in_(store_ids))
        stmt = (
            select(IfoodPortalFinancialEntryORM.store_id)
            .where(and_(*clauses))
            .group_by(IfoodPortalFinancialEntryORM.store_id)
        )
        return {str(r) for (r,) in (await self.session.execute(stmt)).all()}

    async def last_imports_bundle(self, *, tenant_id: str) -> dict[str, datetime | None]:
        return {
            "orders": await self.last_completed_import_at(
                tenant_id=tenant_id, import_type=IfoodPortalImportType.ORDERS.value
            ),
            "financial": await self.last_completed_import_at(
                tenant_id=tenant_id,
                import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION.value,
            ),
            "cancellations": await self.last_completed_import_at(
                tenant_id=tenant_id, import_type=IfoodPortalImportType.CANCELLATIONS.value
            ),
        }
