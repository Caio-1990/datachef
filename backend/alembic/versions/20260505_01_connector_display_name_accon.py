"""connector display name Accon (slug continua acco)

Revision ID: 20260505_01
Revises: 20260501_02
Create Date: 2026-05-05
"""

import sqlalchemy as sa
from alembic import op

revision = "20260505_01"
down_revision = "20260501_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE connectors SET name = 'Accon', "
            "description = 'Conector Open Delivery (Accon) para pedidos e operacao.' "
            "WHERE slug = 'acco'"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE connectors SET name = 'ACCON', "
            "description = 'Conector Open Delivery (ACCON) para pedidos e operacao.' "
            "WHERE slug = 'acco'"
        )
    )
