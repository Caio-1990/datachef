"""integration credentials unique by label; ACCON connector name

Revision ID: 20260430_01
Revises: 20260429_03
Create Date: 2026-04-30 18:45:00
"""

import sqlalchemy as sa
from alembic import op

revision = "20260430_01"
down_revision = "20260429_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ux_integration_credentials_tenant_connector_type",
        "integration_credentials",
        type_="unique",
    )
    op.create_unique_constraint(
        "ux_integration_credentials_tenant_connector_label",
        "integration_credentials",
        ["tenant_id", "connector_id", "label"],
    )
    op.execute(
        sa.text(
            "UPDATE connectors SET name = 'ACCON', description = 'Conector Open Delivery (ACCON) para pedidos e operacao.' "
            "WHERE slug = 'acco'"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE connectors SET name = 'ACCO', description = 'Conector para pedidos e operacao do ACCO.' "
            "WHERE slug = 'acco'"
        )
    )
    op.drop_constraint(
        "ux_integration_credentials_tenant_connector_label",
        "integration_credentials",
        type_="unique",
    )
    op.create_unique_constraint(
        "ux_integration_credentials_tenant_connector_type",
        "integration_credentials",
        ["tenant_id", "connector_id", "credential_type"],
    )
