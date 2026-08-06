"""Testes Story 3.7 — retenção, limpeza segura e locks stale."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.core.settings import Settings
from app.db.base import Base
from app.main import create_app
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStorageStatus,
)
from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_path_security import (
    UnsafeStoragePathError,
    resolve_upload_root,
    safe_resolve_under_root,
)
from app.services.ifood_portal_retention_service import (
    IfoodPortalRetentionService,
    apply_terminal_retention,
    compute_retention_until,
    retention_days_for_status,
)
from app.services.ifood_portal_upload_service import build_storage_key


@pytest.fixture()
def mock_audit():
    with patch("app.services.ifood_portal_retention_service.AuditService") as audit_cls:
        audit_cls.return_value.log_event = AsyncMock()
        yield audit_cls


@pytest.fixture()
async def db_session(
    tmp_path: Path,
) -> AsyncGenerator[tuple[AsyncSession, Settings], None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    TenantORM.__table__,
                    UserRoleORM.__table__,
                    UserAccountORM.__table__,
                    IfoodPortalImportORM.__table__,
                    IfoodPortalImportErrorORM.__table__,
                ],
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    session = factory()
    settings = Settings(
        ifood_portal_upload_root=str(tmp_path / "uploads"),
        ifood_portal_max_upload_bytes=50 * 1024 * 1024,
        ifood_portal_retention_completed_days=30,
        ifood_portal_retention_completed_with_errors_days=30,
        ifood_portal_retention_failed_days=30,
        ifood_portal_retention_cancelled_days=7,
        ifood_portal_orphan_file_retention_hours=24,
        ifood_portal_stale_lock_minutes=60,
    )
    Path(settings.ifood_portal_upload_root).mkdir(parents=True, exist_ok=True)
    try:
        yield session, settings
    finally:
        await session.close()
        await engine.dispose()


async def _seed(session: AsyncSession, *, slug: str, role: UserRole = UserRole.DEV_ADMIN_GLOBAL):
    tenant = TenantORM(id=str(uuid.uuid4()), name=f"T-{slug}", slug=slug, is_active=True)
    session.add(tenant)
    await session.flush()
    role_id = {
        UserRole.DEV_ADMIN_GLOBAL: 1,
        UserRole.ADMIN_TENANT: 2,
        UserRole.DIRETORIA: 3,
        UserRole.GERENCIA: 4,
        UserRole.OPERACIONAL: 5,
    }[role]
    if await session.get(UserRoleORM, role_id) is None:
        session.add(UserRoleORM(id=role_id, code=role.value, name=role.value))
        await session.flush()
    uid = str(uuid.uuid4())
    session.add(
        UserAccountORM(
            id=uid,
            tenant_id=tenant.id,
            email=f"{slug}@example.com",
            full_name="Tester",
            password_hash="x",
            role_id=role_id,
            is_active=True,
        )
    )
    await session.commit()
    actor = User(
        id=uid,
        tenant_id=tenant.id,
        email=f"{slug}@example.com",
        full_name="Tester",
        role=role,
        role_id=role_id,
        is_active=True,
        must_change_password=False,
    )
    return tenant, actor


async def _make_import(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: str,
    status: IfoodPortalImportStatus,
    settings: Settings,
    write_file: bool = True,
    retention_past: bool = True,
    days_ago_completed: int = 40,
) -> IfoodPortalImportORM:
    import_id = str(uuid.uuid4())
    key = build_storage_key(tenant_id=tenant_id, import_id=import_id)
    completed = datetime.now(UTC) - timedelta(days=days_ago_completed)
    row = IfoodPortalImportORM(
        id=import_id,
        tenant_id=tenant_id,
        uploaded_by_user_id=user_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        status=status.value,
        storage_key=key,
        storage_status=IfoodPortalStorageStatus.AVAILABLE.value,
        original_filename="sample.xlsx",
        completed_at=completed,
        created_at=completed,
        updated_at=completed,
    )
    apply_terminal_retention(row, settings)
    if retention_past:
        row.retention_until = datetime.now(UTC) - timedelta(hours=1)
    session.add(row)
    await session.flush()
    if write_file:
        path = safe_resolve_under_root(resolve_upload_root(settings.ifood_portal_upload_root), key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"PK\x03\x04fake")
    # Erro + contadores — devem permanecer após limpeza do arquivo (sem apagar fatos).
    session.add(
        IfoodPortalImportErrorORM(
            tenant_id=tenant_id,
            import_id=import_id,
            severity="error",
            error_code="TEST",
            message="erro sanitizado",
        )
    )
    row.total_rows = 10
    row.valid_rows = 8
    await session.commit()
    await session.refresh(row)
    return row


def test_retention_days_by_status_and_config() -> None:
    settings = Settings(
        ifood_portal_retention_completed_days=10,
        ifood_portal_retention_completed_with_errors_days=11,
        ifood_portal_retention_failed_days=12,
        ifood_portal_retention_cancelled_days=3,
    )
    assert retention_days_for_status(settings, "completed") == 10
    assert retention_days_for_status(settings, "completed_with_errors") == 11
    assert retention_days_for_status(settings, "failed") == 12
    assert retention_days_for_status(settings, "cancelled") == 3
    with pytest.raises(ValueError):
        retention_days_for_status(settings, "processing")


def test_compute_retention_until_from_reference() -> None:
    settings = Settings(ifood_portal_retention_completed_days=30)
    ref = datetime(2026, 1, 1, tzinfo=UTC)
    until = compute_retention_until(settings, status_value="completed", reference=ref)
    assert until == datetime(2026, 1, 31, tzinfo=UTC)


@pytest.mark.asyncio
async def test_terminal_transition_sets_retention(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret1")
    svc = IfoodPortalImportService(session)
    row = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status=IfoodPortalImportStatus.PROCESSING.value,
        storage_key="t/i/source.xlsx",
        storage_status="available",
    )
    session.add(row)
    await session.commit()
    row = await svc.transition_status(row, IfoodPortalImportStatus.COMPLETED_WITH_ERRORS)
    assert row.retention_until is not None
    days = settings.ifood_portal_retention_completed_with_errors_days
    assert abs((row.retention_until - row.completed_at).total_seconds() - days * 86400) < 2


@pytest.mark.asyncio
async def test_apply_retention_on_finalize(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret2")
    svc = IfoodPortalImportService(session)
    row = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status=IfoodPortalImportStatus.PROCESSING.value,
        storage_key="t/i/source.xlsx",
        storage_status="available",
    )
    session.add(row)
    await session.commit()
    row = await svc.finalize_import(row, with_errors=False)
    assert row.status == "completed"
    assert row.retention_until is not None
    assert row.completed_at is not None
    completed = row.completed_at
    if completed.tzinfo is None:
        completed = completed.replace(tzinfo=UTC)
    expected = compute_retention_until(
        settings, status_value="completed", reference=completed
    )
    until = row.retention_until
    if until.tzinfo is None:
        until = until.replace(tzinfo=UTC)
    assert abs((until - expected).total_seconds()) < 2


@pytest.mark.asyncio
async def test_failed_and_cancelled_retention(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret3")
    for status, days in (
        (IfoodPortalImportStatus.FAILED, settings.ifood_portal_retention_failed_days),
        (IfoodPortalImportStatus.CANCELLED, settings.ifood_portal_retention_cancelled_days),
    ):
        row = IfoodPortalImportORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant.id,
            uploaded_by_user_id=actor.id,
            import_type="orders",
            status=status.value,
            completed_at=datetime.now(UTC),
            storage_key="a/b/source.xlsx",
        )
        apply_terminal_retention(row, settings)
        assert row.retention_until is not None
        delta = row.retention_until - row.completed_at
        assert abs(delta.total_seconds() - days * 86400) < 2


@pytest.mark.asyncio
async def test_active_status_not_eligible(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret4")
    row = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status=IfoodPortalImportStatus.PROCESSING.value,
        storage_key=build_storage_key(tenant_id=tenant.id, import_id=str(uuid.uuid4())),
        retention_until=datetime.now(UTC) - timedelta(days=1),
        storage_status="available",
    )
    session.add(row)
    await session.commit()
    svc = IfoodPortalRetentionService(session, settings=settings)
    eligible = await svc._list_eligible_for_file_delete(now=datetime.now(UTC), limit=50)
    assert all(r.id != row.id for r in eligible)


@pytest.mark.asyncio
async def test_cleanup_deletes_file_keeps_facts(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret5")
    row = await _make_import(
        session,
        tenant_id=tenant.id,
        user_id=actor.id,
        status=IfoodPortalImportStatus.COMPLETED,
        settings=settings,
    )
    path = safe_resolve_under_root(
        resolve_upload_root(settings.ifood_portal_upload_root), row.storage_key
    )
    assert path.exists()
    svc = IfoodPortalRetentionService(session, settings=settings)
    summary = await svc.run_cleanup(actor, dry_run=False, limit=50)
    assert summary["files_deleted"] == 1
    assert not path.exists()
    await session.refresh(row)
    assert row.storage_status == "deleted"
    assert row.file_deleted_at is not None
    assert row.file_delete_reason == "retention_policy"
    assert row.status == "completed"
    assert row.total_rows == 10
    assert row.valid_rows == 8
    errors = (
        await session.execute(
            select(func.count()).select_from(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == row.id
            )
        )
    ).scalar_one()
    assert errors == 1
    still = await session.get(IfoodPortalImportORM, row.id)
    assert still is not None


@pytest.mark.asyncio
async def test_dry_run_no_delete(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret6")
    row = await _make_import(
        session,
        tenant_id=tenant.id,
        user_id=actor.id,
        status=IfoodPortalImportStatus.COMPLETED_WITH_ERRORS,
        settings=settings,
    )
    path = safe_resolve_under_root(
        resolve_upload_root(settings.ifood_portal_upload_root), row.storage_key
    )
    svc = IfoodPortalRetentionService(session, settings=settings)
    summary = await svc.run_cleanup(actor, dry_run=True, limit=50)
    assert summary["dry_run"] is True
    assert summary["files_eligible"] >= 1
    assert summary["files_deleted"] == 0
    assert path.exists()
    await session.refresh(row)
    assert row.storage_status == "available"
    assert row.file_deleted_at is None


@pytest.mark.asyncio
async def test_missing_file_marks_missing(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret7")
    row = await _make_import(
        session,
        tenant_id=tenant.id,
        user_id=actor.id,
        status=IfoodPortalImportStatus.FAILED,
        settings=settings,
        write_file=False,
    )
    svc = IfoodPortalRetentionService(session, settings=settings)
    summary = await svc.run_cleanup(actor, dry_run=False, limit=50)
    assert summary["files_already_missing"] == 1
    await session.refresh(row)
    assert row.storage_status == "missing"
    assert row.status == "failed"
    assert row.file_deleted_at is None


def test_path_security_blocks_traversal_and_absolute(tmp_path: Path) -> None:
    root = resolve_upload_root(tmp_path / "uploads")
    root.mkdir(parents=True, exist_ok=True)
    with pytest.raises(UnsafeStoragePathError):
        safe_resolve_under_root(root, "../etc/passwd")
    with pytest.raises(UnsafeStoragePathError):
        safe_resolve_under_root(root, "/etc/passwd")
    with pytest.raises(UnsafeStoragePathError):
        safe_resolve_under_root(root, "C:/Windows/system32")
    # root itself must not be treated as deletable target via empty key
    with pytest.raises(UnsafeStoragePathError):
        safe_resolve_under_root(root, "")


def test_path_security_blocks_external_symlink(tmp_path: Path) -> None:
    root = resolve_upload_root(tmp_path / "uploads")
    root.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    link = root / "tenant" / "imp" / "source.xlsx"
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not available")
    with pytest.raises(UnsafeStoragePathError):
        safe_resolve_under_root(root, "tenant/imp/source.xlsx")


@pytest.mark.asyncio
async def test_delete_failure_continues_batch(db_session, mock_audit, monkeypatch) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret8")
    row_ok = await _make_import(
        session,
        tenant_id=tenant.id,
        user_id=actor.id,
        status=IfoodPortalImportStatus.COMPLETED,
        settings=settings,
    )
    row_bad = await _make_import(
        session,
        tenant_id=tenant.id,
        user_id=actor.id,
        status=IfoodPortalImportStatus.COMPLETED,
        settings=settings,
    )
    # força storage_key inválida no segundo
    row_bad.storage_key = "../escape.xlsx"
    await session.commit()

    svc = IfoodPortalRetentionService(session, settings=settings)
    summary = await svc.run_cleanup(actor, dry_run=False, limit=50)
    assert summary["delete_failures"] >= 1
    assert summary["files_deleted"] >= 1
    await session.refresh(row_ok)
    assert row_ok.storage_status == "deleted"


@pytest.mark.asyncio
async def test_orphan_old_removed_recent_kept(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret9")
    root = Path(settings.ifood_portal_upload_root)
    old_id = str(uuid.uuid4())
    new_id = str(uuid.uuid4())
    old_dir = root / tenant.id / old_id
    new_dir = root / tenant.id / new_id
    old_dir.mkdir(parents=True)
    new_dir.mkdir(parents=True)
    (old_dir / "source.xlsx").write_bytes(b"old")
    (new_dir / "source.xlsx").write_bytes(b"new")
    old_mtime = (datetime.now(UTC) - timedelta(hours=48)).timestamp()
    os.utime(old_dir, (old_mtime, old_mtime))
    svc = IfoodPortalRetentionService(session, settings=settings)
    summary = await svc.run_cleanup(actor, dry_run=False, limit=50)
    assert summary["orphan_dirs_removed"] >= 1
    assert not old_dir.exists()
    assert new_dir.exists()


@pytest.mark.asyncio
async def test_stale_lock_release(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret10")
    row = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status=IfoodPortalImportStatus.PROCESSING.value,
        locked_at=datetime.now(UTC) - timedelta(hours=3),
        run_id=str(uuid.uuid4()),
    )
    session.add(row)
    await session.commit()
    svc = IfoodPortalRetentionService(session, settings=settings)
    # ativo recente não libera
    fresh = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status=IfoodPortalImportStatus.PROCESSING.value,
        locked_at=datetime.now(UTC) - timedelta(minutes=5),
        run_id=str(uuid.uuid4()),
    )
    session.add(fresh)
    await session.commit()
    with pytest.raises(HTTPException) as exc:
        await svc.release_stale_lock(actor, fresh.id)
    assert exc.value.status_code == 409

    result = await svc.release_stale_lock(actor, row.id)
    assert result["lock_released"] is True
    await session.refresh(row)
    assert row.locked_at is None
    assert row.run_id is None
    assert row.status == "processing"  # não inicia parser / não muda status


def test_permissions_cleanup_dev_only() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.SYSTEM_ADMIN)
    assert not has_permission(UserRole.ADMIN_TENANT, Permission.SYSTEM_ADMIN)
    assert not has_permission(UserRole.DIRETORIA, Permission.SYSTEM_ADMIN)
    assert not has_permission(UserRole.GERENCIA, Permission.SYSTEM_ADMIN)
    assert not has_permission(UserRole.OPERACIONAL, Permission.SYSTEM_ADMIN)


def test_routes_registered() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/ifood-portal/maintenance/cleanup" in paths
    assert "/api/ifood-portal/maintenance/imports/{import_id}/release-stale-lock" in paths


def test_migration_revision() -> None:
    import importlib.util
    from pathlib import Path as P

    path = (
        P(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20260802_10_add_ifood_portal_retention_fields.py"
    )
    spec = importlib.util.spec_from_file_location("m10", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    assert module.revision == "20260802_10"
    assert module.down_revision == "20260802_09"


@pytest.mark.asyncio
async def test_legacy_fallback_retention_not_immediate(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="ret11")
    # Import antigo sem retention_until — apply usa completed_at
    row = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=actor.id,
        import_type="orders",
        status="completed",
        completed_at=datetime.now(UTC) - timedelta(days=5),
        storage_key=build_storage_key(tenant_id=tenant.id, import_id=str(uuid.uuid4())),
        storage_status="available",
        retention_until=None,
    )
    apply_terminal_retention(row, settings)
    assert row.retention_until is not None
    assert row.retention_until > datetime.now(UTC)
    # sem arquivo e retention futuro → não elegível
    session.add(row)
    await session.commit()
    svc = IfoodPortalRetentionService(session, settings=settings)
    eligible = await svc._list_eligible_for_file_delete(now=datetime.now(UTC), limit=50)
    assert all(r.id != row.id for r in eligible)
