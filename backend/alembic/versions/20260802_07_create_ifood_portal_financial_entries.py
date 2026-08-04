"""create ifood_portal_financial_entries (Story 5.1)

Revision ID: 20260802_07
Revises: 20260802_06
Create Date: 2026-08-04
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_07"
down_revision = "20260802_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ifood_portal_financial_entries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("store_id", sa.String(length=36), nullable=False),
        sa.Column("import_id", sa.String(length=36), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("layout_version", sa.String(length=64), nullable=False),
        sa.Column("financial_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("competence", sa.Date(), nullable=False),
        sa.Column("accrual_period_start", sa.Date(), nullable=True),
        sa.Column("accrual_period_end", sa.Date(), nullable=True),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("payment_date", sa.Date(), nullable=True),
        sa.Column("expected_payout_date", sa.Date(), nullable=True),
        sa.Column("billing_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ifood_order_uuid", sa.String(length=64), nullable=True),
        sa.Column("ifood_order_short_id", sa.String(length=40), nullable=True),
        sa.Column("ifood_portal_order_id", sa.String(length=36), nullable=True),
        sa.Column("order_link_status", sa.String(length=40), nullable=False),
        sa.Column("external_store_id", sa.String(length=120), nullable=False),
        sa.Column("external_store_uuid", sa.String(length=64), nullable=True),
        sa.Column("trigger_event", sa.String(length=200), nullable=False),
        sa.Column("entry_type", sa.String(length=200), nullable=False),
        sa.Column("entry_description", sa.String(length=500), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=True),
        sa.Column("calculation_base", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("fee_percent", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("transaction_amount", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("basket_final_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("normalized_category", sa.String(length=64), nullable=False),
        sa.Column("classification_rule_version", sa.String(length=64), nullable=False),
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
        sa.Column("occurrence_description", sa.String(length=500), nullable=True),
        sa.Column("transaction_owner", sa.String(length=120), nullable=True),
        sa.Column("sales_channel", sa.String(length=80), nullable=True),
        sa.Column("impacts_payout", sa.String(length=20), nullable=True),
        sa.Column("balance_id", sa.String(length=120), nullable=True),
        sa.Column("payment_method", sa.String(length=120), nullable=True),
        sa.Column("payment_brand", sa.String(length=80), nullable=True),
        sa.Column("store_cnpj_masked", sa.String(length=32), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_ifood_portal_fin_entries_tenant_id",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name="fk_ifood_portal_fin_entries_store_id",
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_fin_entries_import_id",
        ),
        sa.ForeignKeyConstraint(
            ["ifood_portal_order_id"],
            ["ifood_portal_orders.id"],
            name="fk_ifood_portal_fin_entries_order_id",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "import_id",
            "source_row_number",
            name="ux_ifood_portal_fin_entries_import_row",
        ),
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_tenant_id",
        "ifood_portal_financial_entries",
        ["tenant_id"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_store_id",
        "ifood_portal_financial_entries",
        ["store_id"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_import_id",
        "ifood_portal_financial_entries",
        ["import_id"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_competence",
        "ifood_portal_financial_entries",
        ["competence"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_fingerprint",
        "ifood_portal_financial_entries",
        ["financial_fingerprint"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_order_uuid",
        "ifood_portal_financial_entries",
        ["ifood_order_uuid"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_order_id",
        "ifood_portal_financial_entries",
        ["ifood_portal_order_id"],
    )
    op.create_index(
        "ix_ifood_portal_fin_entries_category",
        "ifood_portal_financial_entries",
        ["normalized_category"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_fin_entries_category",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_order_id",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_order_uuid",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_fingerprint",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_competence",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_import_id",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_store_id",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_index(
        "ix_ifood_portal_fin_entries_tenant_id",
        table_name="ifood_portal_financial_entries",
    )
    op.drop_table("ifood_portal_financial_entries")
