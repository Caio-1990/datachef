"""Política de retenção de arquivos XLSX — iFood Portal (Story 3.7).

Não apaga dados analíticos. Não apaga arquivo no parser/orchestrator —
apenas calcula `retention_until` em estado terminal.
"""

from __future__ import annotations

import shutil
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import Settings, get_settings
from app.models.ifood_portal_enums import (
    TERMINAL_STATUSES,
    IfoodPortalImportStatus,
    IfoodPortalStorageStatus,
)
from app.models.ifood_portal_import import IfoodPortalImportORM
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.ifood_portal_path_security import (
    UnsafeStoragePathError,
    is_strictly_under,
    resolve_upload_root,
    safe_resolve_under_root,
)


def retention_days_for_status(settings: Settings, status_value: str | IfoodPortalImportStatus) -> int:
    st = IfoodPortalImportStatus(status_value)
    mapping = {
        IfoodPortalImportStatus.COMPLETED: settings.ifood_portal_retention_completed_days,
        IfoodPortalImportStatus.COMPLETED_WITH_ERRORS: (
            settings.ifood_portal_retention_completed_with_errors_days
        ),
        IfoodPortalImportStatus.FAILED: settings.ifood_portal_retention_failed_days,
        IfoodPortalImportStatus.CANCELLED: settings.ifood_portal_retention_cancelled_days,
    }
    if st not in mapping:
        raise ValueError(f"Status nao terminal para retenção: {st.value}")
    return mapping[st]


def resolve_retention_reference(row: IfoodPortalImportORM) -> datetime | None:
    """Fallback seguro: completed_at → updated_at. Sem data confiável → None."""
    for value in (row.completed_at, row.updated_at):
        if value is None:
            continue
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value
    return None


def compute_retention_until(
    settings: Settings,
    *,
    status_value: str | IfoodPortalImportStatus,
    reference: datetime,
) -> datetime:
    days = retention_days_for_status(settings, status_value)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=UTC)
    return reference + timedelta(days=days)


def apply_terminal_retention(
    row: IfoodPortalImportORM,
    settings: Settings | None = None,
) -> None:
    """Persiste retention_until ao atingir terminal. Não apaga arquivo."""
    cfg = settings or get_settings()
    try:
        st = IfoodPortalImportStatus(row.status)
    except ValueError:
        return
    if st not in TERMINAL_STATUSES:
        return
    reference = resolve_retention_reference(row) or datetime.now(UTC)
    row.retention_until = compute_retention_until(cfg, status_value=st, reference=reference)
    if row.storage_key and row.storage_status is None:
        row.storage_status = IfoodPortalStorageStatus.AVAILABLE.value


@dataclass
class CleanupRunSummary:
    imports_analyzed: int = 0
    files_eligible: int = 0
    files_deleted: int = 0
    files_already_missing: int = 0
    delete_failures: int = 0
    orphan_dirs_removed: int = 0
    stale_locks_detected: int = 0
    eligible_import_ids: list[str] = field(default_factory=list)
    missing_import_ids: list[str] = field(default_factory=list)
    failed_import_ids: list[str] = field(default_factory=list)
    stale_lock_import_ids: list[str] = field(default_factory=list)
    dry_run: bool = False
    duration_ms: int = 0
    correlation_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "imports_analyzed": self.imports_analyzed,
            "files_eligible": self.files_eligible,
            "files_deleted": self.files_deleted,
            "files_already_missing": self.files_already_missing,
            "delete_failures": self.delete_failures,
            "orphan_dirs_removed": self.orphan_dirs_removed,
            "stale_locks_detected": self.stale_locks_detected,
            "eligible_import_ids": self.eligible_import_ids[:200],
            "missing_import_ids": self.missing_import_ids[:200],
            "failed_import_ids": self.failed_import_ids[:200],
            "stale_lock_import_ids": self.stale_lock_import_ids[:200],
            "dry_run": self.dry_run,
            "duration_ms": self.duration_ms,
            "correlation_id": self.correlation_id,
        }


class IfoodPortalRetentionService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.settings = settings or get_settings()

    def _root(self) -> Path:
        return resolve_upload_root(self.settings.ifood_portal_upload_root)

    async def run_cleanup(
        self,
        actor: User,
        *,
        dry_run: bool = False,
        limit: int = 100,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        limit = max(1, min(int(limit), 500))
        summary = CleanupRunSummary(dry_run=dry_run, correlation_id=str(uuid.uuid4()))
        now = datetime.now(UTC)
        root = self._root()

        eligible = await self._list_eligible_for_file_delete(now=now, limit=limit)
        summary.imports_analyzed = len(eligible)
        summary.files_eligible = len(eligible)
        summary.eligible_import_ids = [r.id for r in eligible]

        for row in eligible:
            await self._process_eligible_import(row, summary=summary, dry_run=dry_run, now=now)

        orphans = await self._cleanup_orphans(root=root, dry_run=dry_run, now=now)
        summary.orphan_dirs_removed = orphans

        stale = await self._list_stale_locks(now=now, limit=limit)
        summary.stale_locks_detected = len(stale)
        summary.stale_lock_import_ids = [r.id for r in stale]
        for row in stale:
            await AuditService(self.session).log_event(
                tenant_id=row.tenant_id,
                user_id=actor.id,
                action="ifood_portal.lock.stale_detected",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="detected",
                detail={
                    "status": row.status,
                    "dry_run": dry_run,
                    "correlation_id": summary.correlation_id,
                },
            )

        summary.duration_ms = int((time.perf_counter() - started) * 1000)
        await AuditService(self.session).log_event(
            tenant_id=actor.tenant_id,
            user_id=actor.id,
            action="ifood_portal.cleanup.executed",
            resource="ifood_portal_maintenance",
            resource_id=summary.correlation_id,
            ip_address=None,
            user_agent=None,
            result="success" if summary.delete_failures == 0 else "partial",
            detail={
                "dry_run": dry_run,
                "imports_analyzed": summary.imports_analyzed,
                "files_eligible": summary.files_eligible,
                "files_deleted": summary.files_deleted,
                "files_already_missing": summary.files_already_missing,
                "delete_failures": summary.delete_failures,
                "orphan_dirs_removed": summary.orphan_dirs_removed,
                "stale_locks_detected": summary.stale_locks_detected,
                "duration_ms": summary.duration_ms,
                "correlation_id": summary.correlation_id,
            },
        )
        await self.session.commit()
        return summary.to_dict()

    async def release_stale_lock(self, actor: User, import_id: str) -> dict[str, Any]:
        row = await self.session.get(IfoodPortalImportORM, import_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Importacao nao encontrada.",
            )
        if row.locked_at is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Importacao nao possui lock ativo.",
            )
        locked_at = row.locked_at
        if locked_at.tzinfo is None:
            locked_at = locked_at.replace(tzinfo=UTC)
        threshold = datetime.now(UTC) - timedelta(
            minutes=self.settings.ifood_portal_stale_lock_minutes
        )
        if locked_at > threshold:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lock ainda dentro do prazo; nao e stale.",
            )

        previous_run = row.run_id
        row.run_id = None
        row.locked_at = None
        await self.session.flush()
        await AuditService(self.session).log_event(
            tenant_id=row.tenant_id,
            user_id=actor.id,
            action="ifood_portal.lock.released",
            resource="ifood_portal_import",
            resource_id=row.id,
            ip_address=None,
            user_agent=None,
            result="success",
            detail={
                "status": row.status,
                "previous_run_id": previous_run,
                "reason": "stale_lock_release",
            },
        )
        await self.session.commit()
        return {
            "id": row.id,
            "status": row.status,
            "lock_released": True,
            "message": "Lock stale liberado. Processamento nao foi iniciado.",
        }

    async def _list_eligible_for_file_delete(
        self, *, now: datetime, limit: int
    ) -> list[IfoodPortalImportORM]:
        terminal = [s.value for s in TERMINAL_STATUSES]
        deletable_storage = (
            IfoodPortalStorageStatus.AVAILABLE.value,
            IfoodPortalStorageStatus.DELETE_FAILED.value,
            None,
        )
        stmt = (
            select(IfoodPortalImportORM)
            .where(IfoodPortalImportORM.status.in_(terminal))
            .where(IfoodPortalImportORM.storage_key.is_not(None))
            .where(
                or_(
                    IfoodPortalImportORM.storage_status.in_(deletable_storage),
                    IfoodPortalImportORM.storage_status.is_(None),
                )
            )
            .where(IfoodPortalImportORM.file_deleted_at.is_(None))
            .where(IfoodPortalImportORM.retention_until.is_not(None))
            .where(IfoodPortalImportORM.retention_until <= now)
            .order_by(IfoodPortalImportORM.retention_until.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _list_stale_locks(self, *, now: datetime, limit: int) -> list[IfoodPortalImportORM]:
        threshold = now - timedelta(minutes=self.settings.ifood_portal_stale_lock_minutes)
        stmt = (
            select(IfoodPortalImportORM)
            .where(IfoodPortalImportORM.locked_at.is_not(None))
            .where(IfoodPortalImportORM.locked_at <= threshold)
            .order_by(IfoodPortalImportORM.locked_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _process_eligible_import(
        self,
        row: IfoodPortalImportORM,
        *,
        summary: CleanupRunSummary,
        dry_run: bool,
        now: datetime,
    ) -> None:
        if dry_run:
            return

        row.cleanup_last_checked_at = now
        try:
            path = safe_resolve_under_root(self._root(), row.storage_key or "")
        except UnsafeStoragePathError:
            row.storage_status = IfoodPortalStorageStatus.DELETE_FAILED.value
            summary.delete_failures += 1
            summary.failed_import_ids.append(row.id)
            await AuditService(self.session).log_event(
                tenant_id=row.tenant_id,
                user_id=None,
                action="ifood_portal.file.delete_failed",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="failure",
                detail={"reason": "unsafe_storage_key", "status": row.status},
            )
            return

        if not path.exists():
            row.storage_status = IfoodPortalStorageStatus.MISSING.value
            row.cleanup_last_checked_at = now
            summary.files_already_missing += 1
            summary.missing_import_ids.append(row.id)
            await AuditService(self.session).log_event(
                tenant_id=row.tenant_id,
                user_id=None,
                action="ifood_portal.file.missing",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="missing",
                detail={"status": row.status, "reason": "file_not_found"},
            )
            return

        try:
            path.unlink()
            # Remove diretório da importação se vazio (tenant/import_id).
            import_dir = path.parent
            root = self._root()
            if is_strictly_under(root, import_dir) and import_dir.is_dir():
                try:
                    next(import_dir.iterdir())
                except StopIteration:
                    import_dir.rmdir()
                    tenant_dir = import_dir.parent
                    if is_strictly_under(root, tenant_dir) and tenant_dir.is_dir():
                        try:
                            next(tenant_dir.iterdir())
                        except StopIteration:
                            tenant_dir.rmdir()

            row.storage_status = IfoodPortalStorageStatus.DELETED.value
            row.file_deleted_at = now
            row.file_delete_reason = "retention_policy"
            summary.files_deleted += 1
            await AuditService(self.session).log_event(
                tenant_id=row.tenant_id,
                user_id=None,
                action="ifood_portal.file.deleted",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="success",
                detail={
                    "status": row.status,
                    "reason": "retention_policy",
                    "correlation_id": summary.correlation_id,
                },
            )
        except OSError:
            row.storage_status = IfoodPortalStorageStatus.DELETE_FAILED.value
            summary.delete_failures += 1
            summary.failed_import_ids.append(row.id)
            await AuditService(self.session).log_event(
                tenant_id=row.tenant_id,
                user_id=None,
                action="ifood_portal.file.delete_failed",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="failure",
                detail={"status": row.status, "reason": "os_error"},
            )

    async def _cleanup_orphans(self, *, root: Path, dry_run: bool, now: datetime) -> int:
        """Remove dirs tenant/import desconhecidos ou órfãos antigos. Não sai do root."""
        removed = 0
        if not root.exists():
            return 0
        cutoff = now - timedelta(hours=self.settings.ifood_portal_orphan_file_retention_hours)
        known_ids = set(
            (
                await self.session.execute(select(IfoodPortalImportORM.id))
            ).scalars().all()
        )

        try:
            tenant_dirs = [p for p in root.iterdir() if p.is_dir()]
        except OSError:
            return 0

        for tenant_dir in tenant_dirs:
            if not is_strictly_under(root, tenant_dir):
                continue
            # Estrutura esperada: {tenant_uuid}/{import_uuid}/...
            try:
                children = list(tenant_dir.iterdir())
            except OSError:
                continue
            for child in children:
                if not is_strictly_under(root, child):
                    continue
                # Ignorar nomes que não parecem UUID de import (estrutura desconhecida segura).
                name = child.name
                if len(name) != 36 or name.count("-") != 4:
                    continue
                if name in known_ids:
                    continue
                try:
                    mtime = datetime.fromtimestamp(child.stat().st_mtime, tz=UTC)
                except OSError:
                    continue
                if mtime > cutoff:
                    continue
                if dry_run:
                    removed += 1
                    continue
                try:
                    if child.is_dir():
                        shutil.rmtree(child)
                    else:
                        child.unlink(missing_ok=True)
                    removed += 1
                    await AuditService(self.session).log_event(
                        tenant_id=tenant_dir.name if len(tenant_dir.name) == 36 else None,
                        user_id=None,
                        action="ifood_portal.orphan.deleted",
                        resource="ifood_portal_upload_orphan",
                        resource_id=name,
                        ip_address=None,
                        user_agent=None,
                        result="success",
                        detail={"reason": "orphan_retention"},
                    )
                except OSError:
                    continue
        return removed
