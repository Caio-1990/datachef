"""Cancelamento iFood Portal (Story 6.1) — não escreve na tabela canônica orders."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Janela de matching temporal (±5 minutos).
MATCH_TIME_WINDOW_SECONDS = 300

# Itens cancelados: texto livre inconsistente — sem tabela filha nesta story.
CANCELLED_ITEMS_STRATEGY = "sanitized_text_only"


class IfoodPortalCancellationMatchMethod:
    EXACT = "exact"
    TIME_WINDOW = "time_window"
    UNRESOLVED = "unresolved"


class IfoodPortalCancellationType:
    TOTAL = "total"
    PARTIAL = "partial"
    # Status textual presente mas sem mapeamento total/parcial conhecido.
    UNKNOWN = "unknown"


class IfoodPortalCancellationORM(Base):
    """Ocorrência de cancelamento total ou parcial do Portal."""

    __tablename__ = "ifood_portal_cancellations"
    __table_args__ = (
        UniqueConstraint(
            "import_id",
            "source_row_number",
            name="ux_ifood_portal_cancellations_import_row",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_cancellations_tenant_id"),
        nullable=False,
        index=True,
    )
    store_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("stores.id", name="fk_ifood_portal_cancellations_store_id"),
        nullable=False,
        index=True,
    )
    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_cancellations_import_id"),
        nullable=False,
        index=True,
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    layout_version: Mapped[str] = mapped_column(String(64), nullable=False)
    cancellation_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    external_store_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_store_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    brand_name: Mapped[str | None] = mapped_column(String(200), nullable=True)

    ifood_order_short_id: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )
    ordered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    ifood_portal_order_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_orders.id", name="fk_ifood_portal_cancellations_order_id"),
        nullable=True,
        index=True,
    )
    ifood_order_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True)
    match_method: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    match_time_difference_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Status original da planilha (TOTAL / PARCIAL); tipo normalizado separado.
    order_status: Mapped[str] = mapped_column(String(80), nullable=False)
    cancellation_type: Mapped[str] = mapped_column(String(40), nullable=False)
    is_total_cancellation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_partial_cancellation: Mapped[bool] = mapped_column(Boolean, nullable=False)
    cancellation_reason: Mapped[str] = mapped_column(String(500), nullable=False)
    cancellation_origin: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Valor obrigatório do layout = total com entrega (único valor monetário obrigatório).
    cancellation_value_with_delivery: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False
    )
    # Sem coluna separada de "valor sem entrega" na amostra — permanece null.
    cancellation_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    order_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    cancelled_items_text: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    shift: Mapped[str | None] = mapped_column(String(40), nullable=True)
    hour_group: Mapped[str | None] = mapped_column(String(80), nullable=True)
    impacted_super: Mapped[str | None] = mapped_column(String(40), nullable=True)

    is_contestable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    contest_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    contest_status: Mapped[str | None] = mapped_column(String(120), nullable=True)
    contest_block_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    negotiation_attempted: Mapped[str | None] = mapped_column(String(40), nullable=True)
    store_requested_contest: Mapped[str | None] = mapped_column(String(40), nullable=True)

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
