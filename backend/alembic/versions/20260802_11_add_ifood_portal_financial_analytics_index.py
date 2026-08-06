"""composite index for financial analytics filters (Story 5.2)

Revision ID: 20260802_11
Revises: 20260802_10
Create Date: 2026-08-05
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_11"
down_revision = "20260802_10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_ifood_portal_fin_entries_tenant_competence_store",
        "ifood_portal_financial_entries",
        ["tenant_id", "competence", "store_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_fin_entries_tenant_competence_store",
        table_name="ifood_portal_financial_entries",
    )
