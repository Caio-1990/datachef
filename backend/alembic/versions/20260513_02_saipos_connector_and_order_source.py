"""Saipos: order_source saipos + conector."""

import sqlalchemy as sa
from alembic import op

revision = "20260513_02"
down_revision = "20260511_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    with op.get_context().autocommit_block():
        op.execute(sa.text("ALTER TYPE order_source_enum ADD VALUE IF NOT EXISTS 'saipos'"))

    bind.execute(
        sa.text(
            """
            INSERT INTO connectors (id, name, slug, description, is_active)
            SELECT 'c-conn-saipos-001', 'Saipos', 'saipos',
                   'Conector POS Saipos (vendas e itens).', true
            WHERE NOT EXISTS (SELECT 1 FROM connectors WHERE slug = 'saipos')
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM integration_credentials WHERE connector_id = (SELECT id FROM connectors WHERE slug = 'saipos')"))
    op.execute(sa.text("DELETE FROM tenant_connectors WHERE connector_id = (SELECT id FROM connectors WHERE slug = 'saipos')"))
    op.execute(sa.text("DELETE FROM connectors WHERE slug = 'saipos'"))
    # Nao remove valor do enum PostgreSQL (irreversivel sem recriar tipo).
