"""create stores table (Story 1.1 — modelo central de unidades)

Revision ID: 20260802_01
Revises: 20260524_03
Create Date: 2026-08-02
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_01"
down_revision = "20260524_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stores",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=True),
        sa.Column("document_number", sa.String(length=32), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default=sa.text("'America/Sao_Paulo'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_stores_tenant_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "slug", name="ux_stores_tenant_slug"),
    )
    op.create_index("ix_stores_tenant_id", "stores", ["tenant_id"], unique=False)
    op.create_index("ix_stores_is_active", "stores", ["is_active"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_stores_is_active", table_name="stores")
    op.drop_index("ix_stores_tenant_id", table_name="stores")
    op.drop_table("stores")
