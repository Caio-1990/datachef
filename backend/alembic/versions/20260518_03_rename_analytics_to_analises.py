"""rename analytics page_key to analises

Revision ID: 20260518_03
Revises: 20260518_02
Create Date: 2026-05-18
"""

from alembic import op

revision = "20260518_03"
down_revision = "20260518_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE pages
        SET page_key = 'analises',
            page_name = 'Análises',
            page_description = 'Vendas, cancelamentos e performance'
        WHERE page_key = 'analytics'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE pages
        SET page_key = 'analytics',
            page_name = 'Analises',
            page_description = 'Vendas, cancelamentos e performance'
        WHERE page_key = 'analises'
        """
    )
