"""Add delivery_due_at (Foody deliveryDueDate only).

Revision ID: 20260524_02
Revises: 20260524_01
Create Date: 2026-05-24
"""

from alembic import op
import sqlalchemy as sa

revision = "20260524_02"
down_revision = "20260524_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("deliveries", sa.Column("delivery_due_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(
        """
        UPDATE deliveries
        SET delivery_due_at = COALESCE(
          NULLIF(TRIM(raw_payload->>'deliveryDueDate'), '')::timestamptz,
          NULLIF(TRIM(raw_payload->>'deliveryDate'), '')::timestamptz
        )
        WHERE COALESCE(
          NULLIF(TRIM(raw_payload->>'deliveryDueDate'), ''),
          NULLIF(TRIM(raw_payload->>'deliveryDate'), '')
        ) IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_column("deliveries", "delivery_due_at")
