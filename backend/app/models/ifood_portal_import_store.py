"""Lojas detectadas em uma importação iFood Portal (Story 3.3)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.ifood_portal_enums import IfoodPortalStoreMappingStatus


class IfoodPortalImportStoreORM(Base):
    """Uma linha por identificador externo de loja encontrado na importação."""

    __tablename__ = "ifood_portal_import_stores"
    __table_args__ = (
        UniqueConstraint(
            "import_id",
            "external_store_id",
            name="ux_ifood_portal_import_stores_import_external",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_import_stores_tenant_id"),
        nullable=False,
        index=True,
    )
    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_import_stores_import_id"),
        nullable=False,
        index=True,
    )
    external_store_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_store_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    store_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("stores.id", name="fk_ifood_portal_import_stores_store_id"),
        nullable=True,
        index=True,
    )
    mapping_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        server_default=text(f"'{IfoodPortalStoreMappingStatus.UNMAPPED.value}'"),
        default=IfoodPortalStoreMappingStatus.UNMAPPED.value,
    )
    matched_external_identifier_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "store_external_identifiers.id",
            name="fk_ifood_portal_import_stores_matched_ext_id",
        ),
        nullable=True,
    )
    source_row_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), default=0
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

    import_row = relationship("IfoodPortalImportORM", back_populates="detected_stores")
