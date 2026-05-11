"""rehash admin password using bcrypt

Revision ID: 20260428_04
Revises: 20260428_03
Create Date: 2026-04-28 21:35:00
"""

from alembic import op
from sqlalchemy import text

from app.core.password import hash_password

# revision identifiers, used by Alembic.
revision = "20260428_04"
down_revision = "20260428_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        text("UPDATE users SET password_hash = :password_hash WHERE id = :user_id"),
        {"password_hash": hash_password("admin123"), "user_id": "u-admin-001"},
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        text("UPDATE users SET password_hash = :password_hash WHERE id = :user_id"),
        {"password_hash": hash_password("admin123"), "user_id": "u-admin-001"},
    )
