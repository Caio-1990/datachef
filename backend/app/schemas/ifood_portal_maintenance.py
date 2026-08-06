"""Schemas de manutenção / retenção iFood Portal (Story 3.7)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class IfoodPortalCleanupRequest(BaseModel):
    dry_run: bool = False
    limit: int = Field(default=100, ge=1, le=500)


class IfoodPortalCleanupResponse(BaseModel):
    imports_analyzed: int = 0
    files_eligible: int = 0
    files_deleted: int = 0
    files_already_missing: int = 0
    delete_failures: int = 0
    orphan_dirs_removed: int = 0
    stale_locks_detected: int = 0
    eligible_import_ids: list[str] = Field(default_factory=list)
    missing_import_ids: list[str] = Field(default_factory=list)
    failed_import_ids: list[str] = Field(default_factory=list)
    stale_lock_import_ids: list[str] = Field(default_factory=list)
    dry_run: bool = False
    duration_ms: int = 0
    correlation_id: str | None = None
    notes: str | None = (
        "Nao retorna storage_key nem caminhos. "
        "Agendamento diario futuro: worker/scheduler chamando este service."
    )


class IfoodPortalReleaseLockResponse(BaseModel):
    id: str
    status: str
    lock_released: bool
    message: str | None = None
