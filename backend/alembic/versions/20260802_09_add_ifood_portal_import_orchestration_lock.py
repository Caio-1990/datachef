"""add orchestration lock fields to ifood_portal_imports (Story 3.5)

Revision ID: 20260802_09
Revises: 20260802_08
Create Date: 2026-08-04
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_09"
down_revision = "20260802_08"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ifood_portal_imports",
        sa.Column("run_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_ifood_portal_imports_run_id",
        "ifood_portal_imports",
        ["run_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ifood_portal_imports_run_id", table_name="ifood_portal_imports")
    op.drop_column("ifood_portal_imports", "last_attempt_at")
    op.drop_column("ifood_portal_imports", "attempt_count")
    op.drop_column("ifood_portal_imports", "locked_at")
    op.drop_column("ifood_portal_imports", "run_id")
