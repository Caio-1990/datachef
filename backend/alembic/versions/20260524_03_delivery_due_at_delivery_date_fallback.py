"""Backfill delivery_due_at com fallback deliveryDate onde deliveryDueDate ausente.

Revision ID: 20260524_03
Revises: 20260524_02
Create Date: 2026-05-24
"""

from alembic import op

revision = "20260524_03"
down_revision = "20260524_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE deliveries
        SET delivery_due_at = NULLIF(TRIM(raw_payload->>'deliveryDate'), '')::timestamptz
        WHERE delivery_due_at IS NULL
          AND NULLIF(TRIM(raw_payload->>'deliveryDate'), '') IS NOT NULL
        """
    )


def downgrade() -> None:
    pass
