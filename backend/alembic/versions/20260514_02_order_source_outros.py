"""order_source_enum: valor outros (Saipos / ERP sem marketplace)."""

import sqlalchemy as sa
from alembic import op

revision = "20260514_02"
down_revision = "20260514_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(sa.text("ALTER TYPE order_source_enum ADD VALUE IF NOT EXISTS 'outros'"))


def downgrade() -> None:
    # Valores de enum em PostgreSQL nao sao removidos com seguranca sem recriar o tipo.
    pass
