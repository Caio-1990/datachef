"""Modelos de controle de importação iFood Portal (Story 3.1)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.ifood_portal_enums import (
    IfoodPortalImportErrorSeverity,
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)

RAW_VALUE_PREVIEW_MAX_LEN = 200
ERROR_MESSAGE_MAX_LEN = 1000


def sanitize_raw_value_preview(value: str | None, *, max_len: int = RAW_VALUE_PREVIEW_MAX_LEN) -> str | None:
    """Limita e remove controles; não armazena linha completa."""
    if value is None:
        return None
    cleaned = "".join(ch for ch in value if ch.isprintable() or ch in "\t ")
    cleaned = cleaned.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1] + "…"
    return cleaned


class IfoodPortalImportORM(Base):
    """Uma tentativa de importação de planilha do Portal (sem blob do arquivo)."""

    __tablename__ = "ifood_portal_imports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_imports_tenant_id"),
        nullable=False,
        index=True,
    )
    uploaded_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", name="fk_ifood_portal_imports_uploaded_by"),
        nullable=True,
    )
    import_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        server_default=text(f"'{IfoodPortalImportStatus.PENDING.value}'"),
        default=IfoodPortalImportStatus.PENDING.value,
        index=True,
    )
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Chave relativa sob IFOOD_PORTAL_UPLOAD_ROOT — nunca retornar path absoluto na API.
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    layout_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"), default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"), default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"), default=0)
    rejected_rows: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"), default=0)
    detected_store_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), default=0
    )
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(ERROR_MESSAGE_MAX_LEN), nullable=True)
    parser_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Story 3.5 — lock lógico in-process (sem Redis). locked_at != null ⇒ job ativo.
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), default=0
    )
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Story 3.7 — retenção / storage (sem path absoluto na API).
    storage_status: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    retention_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    file_deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    file_delete_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cleanup_last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    errors = relationship(
        "IfoodPortalImportErrorORM",
        back_populates="import_row",
        cascade="all, delete-orphan",
    )
    detected_stores = relationship(
        "IfoodPortalImportStoreORM",
        back_populates="import_row",
        cascade="all, delete-orphan",
    )

    @staticmethod
    def default_type_value(import_type: IfoodPortalImportType | str) -> str:
        if isinstance(import_type, IfoodPortalImportType):
            return import_type.value
        return str(import_type)


class IfoodPortalImportErrorORM(Base):
    """Erro ou alerta de uma importação (sem linha completa da planilha)."""

    __tablename__ = "ifood_portal_import_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_import_errors_tenant_id"),
        nullable=False,
        index=True,
    )
    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_import_errors_import_id"),
        nullable=False,
        index=True,
    )
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text(f"'{IfoodPortalImportErrorSeverity.ERROR.value}'"),
        default=IfoodPortalImportErrorSeverity.ERROR.value,
    )
    error_code: Mapped[str] = mapped_column(String(80), nullable=False)
    field_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(String(ERROR_MESSAGE_MAX_LEN), nullable=False)
    raw_value_preview: Mapped[str | None] = mapped_column(String(RAW_VALUE_PREVIEW_MAX_LEN), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        default=lambda: datetime.now(UTC),
    )

    import_row = relationship("IfoodPortalImportORM", back_populates="errors")
