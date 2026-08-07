"""composite index for operations analytics filters (Story 4.2)

Revision ID: 20260802_13
Revises: 20260802_12
Create Date: 2026-08-06
"""

from __future__ import annotations

from alembic import op

revision = "20260802_13"
down_revision = "20260802_12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_ifood_portal_orders_tenant_ordered_store",
        "ifood_portal_orders",
        ["tenant_id", "ordered_at", "store_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_orders_tenant_ordered_store",
        table_name="ifood_portal_orders",
    )
