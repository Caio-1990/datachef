"""create store_external_identifiers table (Story 1.2)

Revision ID: 20260802_02
Revises: 20260802_01
Create Date: 2026-08-02
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20260802_02"
down_revision = "20260802_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "store_external_identifiers",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("store_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("external_id", sa.String(length=120), nullable=False),
        sa.Column("external_name", sa.String(length=200), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], name="fk_store_ext_ids_tenant_id"),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], name="fk_store_ext_ids_store_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "provider",
            "external_id",
            name="ux_store_ext_ids_tenant_provider_external",
        ),
    )
    op.create_index(
        "ix_store_external_identifiers_tenant_id",
        "store_external_identifiers",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_store_external_identifiers_store_id",
        "store_external_identifiers",
        ["store_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_store_external_identifiers_store_id",
        table_name="store_external_identifiers",
    )
    op.drop_index(
        "ix_store_external_identifiers_tenant_id",
        table_name="store_external_identifiers",
    )
    op.drop_table("store_external_identifiers")
