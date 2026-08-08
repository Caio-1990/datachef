"""Validação local controlada das amostras iFood Portal (Story 9.1).

NÃO versiona planilhas. Imprime apenas agregados (sem UUIDs, PII ou células).
Uso:
  py -3 scripts/validate_ifood_portal_local_samples.py
"""

from __future__ import annotations

import asyncio
import shutil
import sys
import time
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SAMPLES = ROOT.parent / "local-samples" / "ifood"


async def main() -> int:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from app.core.settings import Settings
    from app.db.base import Base
    from app.models.ifood_portal_cancellation import IfoodPortalCancellationORM
    from app.models.ifood_portal_enums import (
        IfoodPortalImportStatus,
        IfoodPortalImportType,
    )
    from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
    from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM
    from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
    from app.models.ifood_portal_order import IfoodPortalOrderORM
    from app.models.store import StoreORM
    from app.models.store_enums import StoreExternalProvider
    from app.models.store_external_identifier import StoreExternalIdentifierORM
    from app.models.tenant import TenantORM
    from app.models.user import User, UserRole
    from app.models.user_account import UserAccountORM
    from app.models.user_role import UserRoleORM
    from app.services.ifood_portal_import_orchestrator import IfoodPortalImportOrchestrator
    from app.services.ifood_portal_import_service import IfoodPortalImportService
    from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
    from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
    from sqlalchemy import func, select

    files = {
        "orders": SAMPLES / "pedidos.xlsx",
        "financial": SAMPLES / "consiliacao.xlsx",
        "cancellations": SAMPLES / "cancelamento.xlsx",
    }
    for label, path in files.items():
        if not path.is_file():
            print(f"MISSING {label}: {path.name}")
            return 2

    # Sanity: dimensões sem logar conteúdo
    from app.integrations.ifood_portal.store_detector import scan_workbook

    type_map = {
        "orders": IfoodPortalImportType.ORDERS,
        "financial": IfoodPortalImportType.FINANCIAL_RECONCILIATION,
        "cancellations": IfoodPortalImportType.CANCELLATIONS,
    }
    for label, path in files.items():
        scan = scan_workbook(path, declared_type=type_map[label])
        print(
            f"FILE {label}: rows={scan.total_rows} stores={len(scan.stores)} "
            f"period={scan.period_start}:{scan.period_end} size_bytes={path.stat().st_size} "
            f"scan_err={scan.error_code}"
        )

    upload_root = ROOT / "tmp_api_responses" / "local_sample_uploads"
    upload_root.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        ifood_portal_upload_root=str(upload_root),
        ifood_portal_max_upload_bytes=100 * 1024 * 1024,
    )

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    TenantORM.__table__,
                    UserRoleORM.__table__,
                    UserAccountORM.__table__,
                    StoreORM.__table__,
                    StoreExternalIdentifierORM.__table__,
                    IfoodPortalImportORM.__table__,
                    IfoodPortalImportErrorORM.__table__,
                    IfoodPortalImportStoreORM.__table__,
                    IfoodPortalOrderORM.__table__,
                    IfoodPortalFinancialEntryORM.__table__,
                    IfoodPortalCancellationORM.__table__,
                ],
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    session = factory()

    patches = [
        patch("app.services.ifood_portal_mapping_service.AuditService"),
        patch("app.services.ifood_portal_orders_process_service.AuditService"),
        patch("app.services.ifood_portal_financial_process_service.AuditService"),
        patch("app.services.ifood_portal_cancellations_process_service.AuditService"),
        patch("app.services.ifood_portal_import_orchestrator.AuditService"),
    ]
    for p in patches:
        m = p.start()
        m.return_value.log_event = AsyncMock()

    try:
        tenant = TenantORM(
            id=str(uuid.uuid4()), name="local-samples", slug="local-samples", is_active=True
        )
        session.add(tenant)
        session.add(UserRoleORM(id=2, code=UserRole.ADMIN_TENANT.value, name="Admin"))
        uid = str(uuid.uuid4())
        session.add(
            UserAccountORM(
                id=uid,
                tenant_id=tenant.id,
                role_id=2,
                email="local@example.com",
                full_name="Local",
                password_hash="x",
                is_active=True,
            )
        )
        await session.commit()
        actor = User(
            id=uid,
            email="local@example.com",
            full_name="Local",
            tenant_id=tenant.id,
            role=UserRole.ADMIN_TENANT,
            role_id=2,
            is_active=True,
        )

        async def run_type(import_type: str, src: Path) -> IfoodPortalImportORM:
            svc = IfoodPortalImportService(session)
            row = await svc.create_pending_import(
                tenant_id=actor.tenant_id,
                import_type=import_type,
                uploaded_by_user_id=actor.id,
            )
            key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
            dest = resolve_storage_path(settings, key)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            row.storage_key = key
            row.original_filename = src.name
            row.file_sha256 = uuid.uuid4().hex
            row.file_size_bytes = dest.stat().st_size
            await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
            await session.commit()

            orch = IfoodPortalImportOrchestrator(svc, settings=settings)
            t0 = time.perf_counter()
            prepared = await orch.prepare_start(actor, row.id)
            result = await orch.run(
                tenant_id=actor.tenant_id,
                import_id=row.id,
                user_id=actor.id,
                run_id=prepared["run_id"],
            )
            elapsed = time.perf_counter() - t0

            # mapping resume se necessário
            if result.get("status") == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
                mapping = IfoodPortalMappingService(svc)
                listed = await mapping.list_stores(actor, row.id)
                for item in listed.get("stores", []):
                    store = StoreORM(
                        id=str(uuid.uuid4()),
                        tenant_id=tenant.id,
                        name=f"S-{item['external_store_id'][:12]}",
                        slug=f"s-{uuid.uuid4().hex[:8]}",
                        is_active=True,
                    )
                    session.add(store)
                    await session.flush()
                    session.add(
                        StoreExternalIdentifierORM(
                            tenant_id=tenant.id,
                            store_id=store.id,
                            provider=StoreExternalProvider.IFOOD.value,
                            external_id=item["external_store_id"],
                            is_active=True,
                        )
                    )
                    await session.commit()
                    await mapping.map_store(
                        actor, row.id, item["id"], store_id=store.id
                    )
                resumed = await orch.resume_from_awaiting(actor, row.id)
                t1 = time.perf_counter()
                await orch.run(
                    tenant_id=actor.tenant_id,
                    import_id=row.id,
                    user_id=actor.id,
                    run_id=resumed["run_id"],
                )
                elapsed += time.perf_counter() - t1

            refreshed = await svc.repository.get_by_id_and_tenant(row.id, actor.tenant_id)
            assert refreshed is not None
            print(
                f"IMPORT {import_type}: status={refreshed.status} "
                f"total={refreshed.total_rows} valid={refreshed.valid_rows} "
                f"rejected={refreshed.rejected_rows} duplicate={refreshed.duplicate_rows} "
                f"elapsed_s={elapsed:.1f}"
            )
            return refreshed

        await run_type(IfoodPortalImportType.ORDERS.value, files["orders"])
        orders_n = int(
            (
                await session.execute(
                    select(func.count()).select_from(IfoodPortalOrderORM).where(
                        IfoodPortalOrderORM.tenant_id == tenant.id
                    )
                )
            ).scalar_one()
            or 0
        )
        promo_n = int(
            (
                await session.execute(
                    select(func.count())
                    .select_from(IfoodPortalOrderORM)
                    .where(
                        IfoodPortalOrderORM.tenant_id == tenant.id,
                        (
                            (IfoodPortalOrderORM.store_promotion_value > 0)
                            | (IfoodPortalOrderORM.ifood_promotion_value > 0)
                            | (IfoodPortalOrderORM.network_promotion_value > 0)
                        ),
                    )
                )
            ).scalar_one()
            or 0
        )
        print(f"ORDERS_PERSISTED={orders_n} PROMOTED~={promo_n}")

        await run_type(
            IfoodPortalImportType.FINANCIAL_RECONCILIATION.value, files["financial"]
        )
        fin_rows = (
            await session.execute(
                select(
                    IfoodPortalFinancialEntryORM.normalized_category,
                    func.count(),
                    func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0),
                )
                .where(IfoodPortalFinancialEntryORM.tenant_id == tenant.id)
                .group_by(IfoodPortalFinancialEntryORM.normalized_category)
            )
        ).all()
        link_rows = (
            await session.execute(
                select(
                    IfoodPortalFinancialEntryORM.order_link_status,
                    func.count(),
                )
                .where(IfoodPortalFinancialEntryORM.tenant_id == tenant.id)
                .group_by(IfoodPortalFinancialEntryORM.order_link_status)
            )
        ).all()
        print("FIN_CATEGORIES_COUNT=" + ",".join(f"{c}:{n}" for c, n, _ in fin_rows))
        print("FIN_LINK_STATUS=" + ",".join(f"{s}:{n}" for s, n in link_rows))
        net = sum((amt for _, _, amt in fin_rows), start=0)
        print(f"FIN_NET_AGGREGATE={net}")

        await run_type(IfoodPortalImportType.CANCELLATIONS.value, files["cancellations"])
        match_rows = (
            await session.execute(
                select(
                    IfoodPortalCancellationORM.match_method,
                    func.count(),
                )
                .where(IfoodPortalCancellationORM.tenant_id == tenant.id)
                .group_by(IfoodPortalCancellationORM.match_method)
            )
        ).all()
        print("CANC_MATCH=" + ",".join(f"{m}:{n}" for m, n in match_rows))
        canc_n = int(
            (
                await session.execute(
                    select(func.count()).select_from(IfoodPortalCancellationORM).where(
                        IfoodPortalCancellationORM.tenant_id == tenant.id
                    )
                )
            ).scalar_one()
            or 0
        )
        print(f"CANCELLATIONS_PERSISTED={canc_n}")
        print("OK_NO_PII_LOGGED")
        return 0
    finally:
        for p in patches:
            p.stop()
        await session.close()
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
