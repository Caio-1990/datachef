"""seed gerencia user for rbac validation

Revision ID: 20260428_05
Revises: 20260428_04
Create Date: 2026-04-28 21:45:00
"""

from alembic import op
from sqlalchemy import text

from app.core.password import hash_password

# revision identifiers, used by Alembic.
revision = "20260428_05"
down_revision = "20260428_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    role_id = bind.execute(text("SELECT id FROM user_roles WHERE code = 'gerencia'")).scalar_one()
    existing_user_id = bind.execute(text("SELECT id FROM users WHERE id = 'u-ger-001'")).scalar_one_or_none()
    if existing_user_id is None:
        bind.execute(
            text(
                """
                INSERT INTO users (id, tenant_id, role_id, email, full_name, password_hash, is_active)
                VALUES (:id, :tenant_id, :role_id, :email, :full_name, :password_hash, true)
                """
            ),
            {
                "id": "u-ger-001",
                "tenant_id": "t-platform-001",
                "role_id": role_id,
                "email": "gerente@datachef.dev",
                "full_name": "Gerencia DataChef",
                "password_hash": hash_password("gerente123"),
            },
        )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("DELETE FROM users WHERE id = :id"), {"id": "u-ger-001"})
