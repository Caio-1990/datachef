"""create ifood_portal_orders (Story 4.1)

Revision ID: 20260802_06
Revises: 20260802_05
Create Date: 2026-08-04
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_06"
down_revision = "20260802_05"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ifood_portal_orders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("store_id", sa.String(length=36), nullable=False),
        sa.Column("import_id", sa.String(length=36), nullable=False),
        sa.Column("first_import_id", sa.String(length=36), nullable=False),
        sa.Column("last_import_id", sa.String(length=36), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("ifood_order_uuid", sa.String(length=64), nullable=False),
        sa.Column("ifood_order_short_id", sa.String(length=40), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=80), nullable=False),
        sa.Column("layout_version", sa.String(length=64), nullable=False),
        sa.Column("external_store_id", sa.String(length=120), nullable=False),
        sa.Column("external_store_name", sa.String(length=200), nullable=True),
        sa.Column("items_value", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("customer_paid_total", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("delivery_fee", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("service_fee", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("fees_and_commissions", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("net_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("ifood_promotion_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("store_promotion_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("network_promotion_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("cancellation_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("payment_method", sa.String(length=120), nullable=True),
        sa.Column("delivery_type", sa.String(length=120), nullable=True),
        sa.Column("logistics_product", sa.String(length=120), nullable=True),
        sa.Column("sales_channel", sa.String(length=80), nullable=True),
        sa.Column("shift", sa.String(length=40), nullable=True),
        sa.Column("is_scheduled", sa.String(length=20), nullable=True),
        sa.Column("cancellation_type", sa.String(length=120), nullable=True),
        sa.Column("cancellation_reason", sa.String(length=255), nullable=True),
        sa.Column("cancellation_origin", sa.String(length=120), nullable=True),
        sa.Column("prep_time_seconds", sa.Integer(), nullable=True),
        sa.Column("promised_delivery_seconds", sa.Integer(), nullable=True),
        sa.Column("actual_delivery_seconds", sa.Integer(), nullable=True),
        sa.Column("delivery_delay_seconds", sa.Integer(), nullable=True),
        sa.Column("distance_km", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("canonical_order_id", sa.String(length=36), nullable=True),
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
            ["tenant_id"], ["tenants.id"], name="fk_ifood_portal_orders_tenant_id"
        ),
        sa.ForeignKeyConstraint(
            ["store_id"], ["stores.id"], name="fk_ifood_portal_orders_store_id"
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_orders_import_id",
        ),
        sa.ForeignKeyConstraint(
            ["first_import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_orders_first_import_id",
        ),
        sa.ForeignKeyConstraint(
            ["last_import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_orders_last_import_id",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "store_id",
            "ifood_order_uuid",
            name="ux_ifood_portal_orders_tenant_store_uuid",
        ),
    )
    op.create_index(
        "ix_ifood_portal_orders_tenant_id", "ifood_portal_orders", ["tenant_id"]
    )
    op.create_index(
        "ix_ifood_portal_orders_store_id", "ifood_portal_orders", ["store_id"]
    )
    op.create_index(
        "ix_ifood_portal_orders_import_id", "ifood_portal_orders", ["import_id"]
    )
    op.create_index(
        "ix_ifood_portal_orders_ordered_at", "ifood_portal_orders", ["ordered_at"]
    )
    op.create_index(
        "ix_ifood_portal_orders_status", "ifood_portal_orders", ["status"]
    )
    op.create_index(
        "ix_ifood_portal_orders_short_id",
        "ifood_portal_orders",
        ["ifood_order_short_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ifood_portal_orders_short_id", table_name="ifood_portal_orders")
    op.drop_index("ix_ifood_portal_orders_status", table_name="ifood_portal_orders")
    op.drop_index("ix_ifood_portal_orders_ordered_at", table_name="ifood_portal_orders")
    op.drop_index("ix_ifood_portal_orders_import_id", table_name="ifood_portal_orders")
    op.drop_index("ix_ifood_portal_orders_store_id", table_name="ifood_portal_orders")
    op.drop_index("ix_ifood_portal_orders_tenant_id", table_name="ifood_portal_orders")
    op.drop_table("ifood_portal_orders")
