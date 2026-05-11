"""create canonical order tables

Revision ID: 20260429_01
Revises: 20260428_06
Create Date: 2026-04-29 15:55:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260429_01"
down_revision = "20260428_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    source_enum = postgresql.ENUM(
        "ifood",
        "goomer",
        "food_delivery",
        "acco",
        "pdv",
        name="order_source_enum",
        create_type=True,
    )
    status_enum = postgresql.ENUM(
        "pending",
        "confirmed",
        "preparing",
        "dispatched",
        "delivered",
        "cancelled",
        name="canonical_order_status_enum",
        create_type=True,
    )
    source_enum_ref = postgresql.ENUM(name="order_source_enum", create_type=False)
    status_enum_ref = postgresql.ENUM(name="canonical_order_status_enum", create_type=False)
    bind = op.get_bind()
    source_enum.create(bind, checkfirst=True)
    status_enum.create(bind, checkfirst=True)

    op.create_table(
        "orders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("external_id", sa.String(length=100), nullable=False),
        sa.Column("source", source_enum_ref, nullable=False),
        sa.Column("status", status_enum_ref, nullable=False),
        sa.Column("gross_value", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("commission_value", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("net_value", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("platform_discount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("store_discount", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("items", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "source", "external_id", name="ux_orders_tenant_source_external"),
    )
    op.create_index("ix_orders_tenant_id_created_at", "orders", ["tenant_id", "created_at"], unique=False)
    op.create_index("ix_orders_tenant_id_source", "orders", ["tenant_id", "source"], unique=False)
    op.create_index("ix_orders_tenant_id_status", "orders", ["tenant_id", "status"], unique=False)

    op.create_table(
        "order_items",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=False),
        sa.Column("item_external_id", sa.String(length=100), nullable=True),
        sa.Column("item_name", sa.String(length=255), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False, server_default=sa.text("0")),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("total_price", sa.Numeric(12, 2), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"], unique=False)
    op.create_index("ix_order_items_item_name", "order_items", ["item_name"], unique=False)

    op.create_table(
        "order_status_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=False),
        sa.Column("from_status", status_enum_ref, nullable=True),
        sa.Column("to_status", status_enum_ref, nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_event", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_order_status_history_order_id_changed_at",
        "order_status_history",
        ["order_id", "changed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_order_status_history_order_id_changed_at", table_name="order_status_history")
    op.drop_table("order_status_history")

    op.drop_index("ix_order_items_item_name", table_name="order_items")
    op.drop_index("ix_order_items_order_id", table_name="order_items")
    op.drop_table("order_items")

    op.drop_index("ix_orders_tenant_id_status", table_name="orders")
    op.drop_index("ix_orders_tenant_id_source", table_name="orders")
    op.drop_index("ix_orders_tenant_id_created_at", table_name="orders")
    op.drop_table("orders")

    bind = op.get_bind()
    status_enum = postgresql.ENUM(name="canonical_order_status_enum")
    source_enum = postgresql.ENUM(name="order_source_enum")
    status_enum.drop(bind, checkfirst=True)
    source_enum.drop(bind, checkfirst=True)
