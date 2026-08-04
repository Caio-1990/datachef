"""Lançamento financeiro iFood Portal (Story 5.1) — não escreve na tabela canônica orders."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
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

# Competência: date = primeiro dia do mês (YYYY-MM-01).
COMPETENCE_SEMANTICS = "first_day_of_month"

CLASSIFIER_VERSION = "financial_classifier_v1"


class IfoodPortalOrderLinkStatus:
    LINKED = "linked"
    NO_ORDER_REFERENCE = "no_order_reference"
    ORDER_NOT_FOUND = "order_not_found"


class IfoodPortalFinancialCategory:
    FINANCIAL_INFLOW = "financial_inflow"
    IFOOD_SUBSIDY = "ifood_subsidy"
    STORE_PROMOTION = "store_promotion"
    IFOOD_FEE = "ifood_fee"
    TRANSACTION_FEE = "transaction_fee"
    SERVICE_FEE = "service_fee"
    LOGISTICS = "logistics"
    ADVERTISING = "advertising"
    RETENTION = "retention"
    REFUND = "refund"
    REIMBURSEMENT = "reimbursement"
    ADJUSTMENT = "adjustment"
    CANCELLATION = "cancellation"
    OTHER = "other"
    UNCLASSIFIED = "unclassified"


class IfoodPortalFinancialEntryORM(Base):
    """Um lançamento por linha da conciliação financeira."""

    __tablename__ = "ifood_portal_financial_entries"
    __table_args__ = (
        UniqueConstraint(
            "import_id",
            "source_row_number",
            name="ux_ifood_portal_fin_entries_import_row",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tenants.id", name="fk_ifood_portal_fin_entries_tenant_id"),
        nullable=False,
        index=True,
    )
    store_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("stores.id", name="fk_ifood_portal_fin_entries_store_id"),
        nullable=False,
        index=True,
    )
    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_imports.id", name="fk_ifood_portal_fin_entries_import_id"),
        nullable=False,
        index=True,
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    layout_version: Mapped[str] = mapped_column(String(64), nullable=False)
    financial_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    competence: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    accrual_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    accrual_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Não inferido de competência; só se coluna explícita existir no futuro.
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_payout_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    billing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    ifood_order_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ifood_order_short_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ifood_portal_order_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("ifood_portal_orders.id", name="fk_ifood_portal_fin_entries_order_id"),
        nullable=True,
        index=True,
    )
    order_link_status: Mapped[str] = mapped_column(String(40), nullable=False)
    external_store_id: Mapped[str] = mapped_column(String(120), nullable=False)
    external_store_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True)

    trigger_event: Mapped[str] = mapped_column(String(200), nullable=False)
    entry_type: Mapped[str] = mapped_column(String(200), nullable=False)
    entry_description: Mapped[str] = mapped_column(String(500), nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    calculation_base: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    fee_percent: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    transaction_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    basket_final_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)

    normalized_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification_rule_version: Mapped[str] = mapped_column(String(64), nullable=False)

    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    occurrence_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    transaction_owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sales_channel: Mapped[str | None] = mapped_column(String(80), nullable=True)
    impacts_payout: Mapped[str | None] = mapped_column(String(20), nullable=True)
    balance_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payment_brand: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # CNPJ mascarado (nunca completo) — ver dicionário.
    store_cnpj_masked: Mapped[str | None] = mapped_column(String(32), nullable=True)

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
