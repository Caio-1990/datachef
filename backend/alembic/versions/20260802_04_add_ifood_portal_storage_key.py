"""add storage_key to ifood_portal_imports (Story 3.2)

Revision ID: 20260802_04
Revises: 20260802_03
Create Date: 2026-08-02
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_04"
down_revision = "20260802_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ifood_portal_imports",
        sa.Column("storage_key", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ifood_portal_imports", "storage_key")
