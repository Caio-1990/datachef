import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# JSON em SQLite (testes); JSONB no PostgreSQL (padrão do projeto).
_MetadataJSON = JSON().with_variant(JSONB(astext_type=None), "postgresql")


class TenantStoreMismatchError(ValueError):
    """tenant_id do vínculo diferente do tenant_id da store."""


class StoreExternalIdentifierORM(Base):
    """ID externo de loja/unidade por provider (Épico 1 / Story 1.2).

    Não armazena IDs de pedido, entrega ou lançamento financeiro.
    Consistência ``tenant_id`` ↔ ``store.tenant_id`` é responsabilidade da
    camada de aplicação (Story 1.3); o banco não tem CHECK cross-table.
    """

    __tablename__ = "store_external_identifiers"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "provider",
            "external_id",
            name="ux_store_ext_ids_tenant_provider_external",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_store_ext_ids_tenant_id"),
        nullable=False,
        index=True,
    )
    store_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("stores.id", name="fk_store_ext_ids_store_id"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
        default=True,
    )
    # Coluna SQL ``metadata``; só dados complementares não sensíveis (sem tokens/secrets).
    extra_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata",
        _MetadataJSON,
        nullable=True,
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

    store = relationship("StoreORM", back_populates="external_identifiers")

    @staticmethod
    def ensure_tenant_matches_store(*, store_tenant_id: str, tenant_id: str) -> None:
        """Proteção de aplicação até endpoints da Story 1.3."""
        if store_tenant_id != tenant_id:
            raise TenantStoreMismatchError(
                "tenant_id do identificador externo deve coincidir com o tenant_id da store."
            )
