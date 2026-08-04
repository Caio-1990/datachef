"""create ifood_portal_import_stores (Story 3.3)

Revision ID: 20260802_05
Revises: 20260802_04
Create Date: 2026-08-02
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_05"
down_revision = "20260802_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ifood_portal_import_stores",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("import_id", sa.String(length=36), nullable=False),
        sa.Column("external_store_id", sa.String(length=120), nullable=False),
        sa.Column("external_store_name", sa.String(length=200), nullable=True),
        sa.Column("store_id", sa.String(length=36), nullable=True),
        sa.Column(
            "mapping_status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'unmapped'"),
        ),
        sa.Column("matched_external_identifier_id", sa.String(length=36), nullable=True),
        sa.Column(
            "source_row_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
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
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_ifood_portal_import_stores_tenant_id",
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_import_stores_import_id",
        ),
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            name="fk_ifood_portal_import_stores_store_id",
        ),
        sa.ForeignKeyConstraint(
            ["matched_external_identifier_id"],
            ["store_external_identifiers.id"],
            name="fk_ifood_portal_import_stores_matched_ext_id",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "import_id",
            "external_store_id",
            name="ux_ifood_portal_import_stores_import_external",
        ),
    )
    op.create_index(
        "ix_ifood_portal_import_stores_tenant_id",
        "ifood_portal_import_stores",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_import_stores_import_id",
        "ifood_portal_import_stores",
        ["import_id"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_import_stores_store_id",
        "ifood_portal_import_stores",
        ["store_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_import_stores_store_id",
        table_name="ifood_portal_import_stores",
    )
    op.drop_index(
        "ix_ifood_portal_import_stores_import_id",
        table_name="ifood_portal_import_stores",
    )
    op.drop_index(
        "ix_ifood_portal_import_stores_tenant_id",
        table_name="ifood_portal_import_stores",
    )
    op.drop_table("ifood_portal_import_stores")
