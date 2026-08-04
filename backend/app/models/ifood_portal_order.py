"""Pedido analítico iFood Portal (Story 4.1) — não escreve na tabela canônica orders."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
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

# Durações: planilha em minutos → persistidas em segundos (inteiro).
DURATION_UNIT = "seconds"


class IfoodPortalOrderORM(Base):
    """Pedido do Portal iFood (domínio analítico)."""

    __tablename__ = "ifood_portal_orders"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "store_id",
            "ifood_order_uuid",
            name="ux_ifood_portal_orders_tenant_store_uuid",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_orders_tenant_id"),
        nullable=False,
        index=True,
    )
    store_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("stores.id", name="fk_ifood_portal_orders_store_id"),
        nullable=False,
        index=True,
    )
    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_orders_import_id"),
        nullable=False,
        index=True,
    )
    first_import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_orders_first_import_id"),
        nullable=False,
    )
    last_import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_orders_last_import_id"),
        nullable=False,
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    ifood_order_uuid: Mapped[str] = mapped_column(String(64), nullable=False)
    ifood_order_short_id: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )
    ordered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    layout_version: Mapped[str] = mapped_column(String(64), nullable=False)

    external_store_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_store_name: Mapped[str | None] = mapped_column(String(200), nullable=True)

    items_value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    customer_paid_total: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    delivery_fee: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    service_fee: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    fees_and_commissions: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    net_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    ifood_promotion_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    store_promotion_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    network_promotion_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    cancellation_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    payment_method: Mapped[str | None] = mapped_column(String(120), nullable=True)
    delivery_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    logistics_product: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sales_channel: Mapped[str | None] = mapped_column(String(80), nullable=True)
    shift: Mapped[str | None] = mapped_column(String(40), nullable=True)
    is_scheduled: Mapped[str | None] = mapped_column(String(20), nullable=True)

    cancellation_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cancellation_origin: Mapped[str | None] = mapped_column(String(120), nullable=True)

    # Durações em segundos (origem: minutos na planilha).
    prep_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    promised_delivery_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_delivery_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delivery_delay_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)

    # Sempre null no MVP — não vincula ao canônico.
    canonical_order_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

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
