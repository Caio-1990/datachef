"""create deliveries table

Revision ID: 20260501_02
Revises: 20260501_01
Create Date: 2026-05-01 13:40:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260501_02"
down_revision = "20260501_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deliveries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("foody_uid", sa.String(length=120), nullable=False),
        sa.Column("foody_id", sa.String(length=120), nullable=False),
        sa.Column("origin_source", sa.String(length=50), nullable=True),
        sa.Column("origin_external_id", sa.String(length=120), nullable=True),
        sa.Column("origin_order_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=60), nullable=False),
        sa.Column("courier_name", sa.String(length=150), nullable=True),
        sa.Column("courier_phone", sa.String(length=60), nullable=True),
        sa.Column("courier_type", sa.String(length=60), nullable=True),
        sa.Column("delivery_fee", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("courier_fee", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("payment_method", sa.String(length=80), nullable=True),
        sa.Column("customer_name", sa.String(length=150), nullable=True),
        sa.Column("customer_phone", sa.String(length=60), nullable=True),
        sa.Column("delivery_address", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("collection_point", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["origin_order_id"], ["orders.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "foody_uid", name="ux_deliveries_tenant_foody_uid"),
    )

    op.create_index(
        "ix_deliveries_tenant_origin_source_external",
        "deliveries",
        ["tenant_id", "origin_source", "origin_external_id"],
        unique=False,
    )
    op.create_index("ix_deliveries_tenant_status", "deliveries", ["tenant_id", "status"], unique=False)
    op.create_index("ix_deliveries_tenant_created_at", "deliveries", ["tenant_id", "created_at"], unique=False)
    op.create_index("ix_deliveries_tenant_courier_name", "deliveries", ["tenant_id", "courier_name"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_deliveries_tenant_courier_name", table_name="deliveries")
    op.drop_index("ix_deliveries_tenant_created_at", table_name="deliveries")
    op.drop_index("ix_deliveries_tenant_status", table_name="deliveries")
    op.drop_index("ix_deliveries_tenant_origin_source_external", table_name="deliveries")
    op.drop_table("deliveries")
