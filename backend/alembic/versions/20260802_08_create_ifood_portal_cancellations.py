"""create ifood_portal_cancellations (Story 6.1)

Revision ID: 20260802_08
Revises: 20260802_07
Create Date: 2026-08-04
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_08"
down_revision = "20260802_07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ifood_portal_cancellations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("store_id", sa.String(length=36), nullable=False),
        sa.Column("import_id", sa.String(length=36), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("layout_version", sa.String(length=64), nullable=False),
        sa.Column("cancellation_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("external_store_id", sa.String(length=120), nullable=False),
        sa.Column("external_store_name", sa.String(length=200), nullable=True),
        sa.Column("brand_name", sa.String(length=200), nullable=True),
        sa.Column("ifood_order_short_id", sa.String(length=40), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ifood_portal_order_id", sa.String(length=36), nullable=True),
        sa.Column("ifood_order_uuid", sa.String(length=64), nullable=True),
        sa.Column("match_method", sa.String(length=40), nullable=False),
        sa.Column("match_time_difference_seconds", sa.Integer(), nullable=True),
        sa.Column("order_status", sa.String(length=80), nullable=False),
        sa.Column("cancellation_type", sa.String(length=40), nullable=False),
        sa.Column("is_total_cancellation", sa.Boolean(), nullable=False),
        sa.Column("is_partial_cancellation", sa.Boolean(), nullable=False),
        sa.Column("cancellation_reason", sa.String(length=500), nullable=False),
        sa.Column("cancellation_origin", sa.String(length=120), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "cancellation_value_with_delivery",
            sa.Numeric(precision=14, scale=4),
            nullable=False,
        ),
        sa.Column("cancellation_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("order_value", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("cancelled_items_text", sa.String(length=1000), nullable=True),
        sa.Column("shift", sa.String(length=40), nullable=True),
        sa.Column("hour_group", sa.String(length=80), nullable=True),
        sa.Column("impacted_super", sa.String(length=40), nullable=True),
        sa.Column("is_contestable", sa.Boolean(), nullable=True),
        sa.Column("contest_deadline", sa.Date(), nullable=True),
        sa.Column("contest_status", sa.String(length=120), nullable=True),
        sa.Column("contest_block_reason", sa.String(length=255), nullable=True),
        sa.Column("negotiation_attempted", sa.String(length=40), nullable=True),
        sa.Column("store_requested_contest", sa.String(length=40), nullable=True),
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
            name="fk_ifood_portal_cancellations_tenant_id",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name="fk_ifood_portal_cancellations_store_id",
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_cancellations_import_id",
        ),
        sa.ForeignKeyConstraint(
            ["ifood_portal_order_id"],
            ["ifood_portal_orders.id"],
            name="fk_ifood_portal_cancellations_order_id",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "import_id",
            "source_row_number",
            name="ux_ifood_portal_cancellations_import_row",
        ),
    )
    op.create_index(
        "ix_ifood_portal_cancellations_tenant_id",
        "ifood_portal_cancellations",
        ["tenant_id"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_store_id",
        "ifood_portal_cancellations",
        ["store_id"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_import_id",
        "ifood_portal_cancellations",
        ["import_id"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_short_id",
        "ifood_portal_cancellations",
        ["ifood_order_short_id"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_ordered_at",
        "ifood_portal_cancellations",
        ["ordered_at"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_match_method",
        "ifood_portal_cancellations",
        ["match_method"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_fingerprint",
        "ifood_portal_cancellations",
        ["cancellation_fingerprint"],
    )
    op.create_index(
        "ix_ifood_portal_cancellations_order_id",
        "ifood_portal_cancellations",
        ["ifood_portal_order_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_cancellations_order_id",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_fingerprint",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_match_method",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_ordered_at",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_short_id",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_import_id",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_store_id",
        table_name="ifood_portal_cancellations",
    )
    op.drop_index(
        "ix_ifood_portal_cancellations_tenant_id",
        table_name="ifood_portal_cancellations",
    )
    op.drop_table("ifood_portal_cancellations")
