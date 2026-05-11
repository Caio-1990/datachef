"""fix seed admin email

Revision ID: 20260428_03
Revises: 20260428_02
Create Date: 2026-04-28 18:18:00
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "20260428_03"
down_revision = "20260428_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET email = 'admin@datachef.dev' WHERE id = 'u-admin-001'")


def downgrade() -> None:
    op.execute("UPDATE users SET email = 'admin@datachef.local' WHERE id = 'u-admin-001'")
