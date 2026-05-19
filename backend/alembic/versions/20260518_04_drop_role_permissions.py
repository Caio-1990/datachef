"""drop role_permissions and pages tables

Revision ID: 20260518_04
Revises: 20260518_03
Create Date: 2026-05-18
"""

from alembic import op

revision = "20260518_04"
down_revision = "20260518_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS role_permissions CASCADE")
    op.execute("DROP TABLE IF EXISTS pages CASCADE")


def downgrade() -> None:
    # Permissoes dinamicas foram removidas do produto; downgrade nao recria as tabelas.
    pass
