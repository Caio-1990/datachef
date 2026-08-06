"""add ifood portal cancellations analytics index (Story 6.2)

Revision ID: 20260802_12
Revises: 20260802_11
Create Date: 2026-08-05

Indice composto (tenant_id, ordered_at, store_id) para filtros analiticos.
"""

from __future__ import annotations

from alembic import op

revision = "20260802_12"
down_revision = "20260802_11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_ifood_portal_cancellations_tenant_ordered_store",
        "ifood_portal_cancellations",
        ["tenant_id", "ordered_at", "store_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_cancellations_tenant_ordered_store",
        table_name="ifood_portal_cancellations",
    )
