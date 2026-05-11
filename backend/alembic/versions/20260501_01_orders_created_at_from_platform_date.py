"""orders created_at from platform date

Revision ID: 20260501_01
Revises: 20260430_01
Create Date: 2026-05-01 11:55:00
"""

import sqlalchemy as sa
from alembic import op

revision = "20260501_01"
down_revision = "20260430_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "orders",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        server_default=None,
    )

    op.execute(
        sa.text(
            """
            UPDATE orders
            SET created_at = updated_at
            WHERE source = 'food_delivery'
            """
        )
    )


def downgrade() -> None:
    op.alter_column(
        "orders",
        "created_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("CURRENT_TIMESTAMP"),
    )
