"""create ifood_portal_imports and ifood_portal_import_errors (Story 3.1)

Revision ID: 20260802_03
Revises: 20260802_02
Create Date: 2026-08-02
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_03"
down_revision = "20260802_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ifood_portal_imports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("uploaded_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("import_type", sa.String(length=50), nullable=False),
        sa.Column(
            "status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("layout_version", sa.String(length=64), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("valid_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rejected_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "detected_store_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.String(length=1000), nullable=True),
        sa.Column("parser_version", sa.String(length=64), nullable=True),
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
            ["tenant_id"], ["tenants.id"], name="fk_ifood_portal_imports_tenant_id"
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_user_id"],
            ["users.id"],
            name="fk_ifood_portal_imports_uploaded_by",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ifood_portal_imports_tenant_id",
        "ifood_portal_imports",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_imports_status",
        "ifood_portal_imports",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_imports_import_type",
        "ifood_portal_imports",
        ["import_type"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_imports_created_at",
        "ifood_portal_imports",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_imports_file_sha256",
        "ifood_portal_imports",
        ["file_sha256"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_imports_tenant_type_sha",
        "ifood_portal_imports",
        ["tenant_id", "import_type", "file_sha256"],
        unique=False,
    )

    op.create_table(
        "ifood_portal_import_errors",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("import_id", sa.String(length=36), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column(
            "severity",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'error'"),
        ),
        sa.Column("error_code", sa.String(length=80), nullable=False),
        sa.Column("field_name", sa.String(length=120), nullable=True),
        sa.Column("message", sa.String(length=1000), nullable=False),
        sa.Column("raw_value_preview", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name="fk_ifood_portal_import_errors_tenant_id",
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["ifood_portal_imports.id"],
            name="fk_ifood_portal_import_errors_import_id",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ifood_portal_import_errors_tenant_id",
        "ifood_portal_import_errors",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_ifood_portal_import_errors_import_id",
        "ifood_portal_import_errors",
        ["import_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ifood_portal_import_errors_import_id",
        table_name="ifood_portal_import_errors",
    )
    op.drop_index(
        "ix_ifood_portal_import_errors_tenant_id",
        table_name="ifood_portal_import_errors",
    )
    op.drop_table("ifood_portal_import_errors")

    op.drop_index(
        "ix_ifood_portal_imports_tenant_type_sha",
        table_name="ifood_portal_imports",
    )
    op.drop_index("ix_ifood_portal_imports_file_sha256", table_name="ifood_portal_imports")
    op.drop_index("ix_ifood_portal_imports_created_at", table_name="ifood_portal_imports")
    op.drop_index("ix_ifood_portal_imports_import_type", table_name="ifood_portal_imports")
    op.drop_index("ix_ifood_portal_imports_status", table_name="ifood_portal_imports")
    op.drop_index("ix_ifood_portal_imports_tenant_id", table_name="ifood_portal_imports")
    op.drop_table("ifood_portal_imports")
