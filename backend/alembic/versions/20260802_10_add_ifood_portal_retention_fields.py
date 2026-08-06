"""add retention and storage status fields to ifood_portal_imports (Story 3.7)

Revision ID: 20260802_10
Revises: 20260802_09
Create Date: 2026-08-05
"""

import sqlalchemy as sa

from alembic import op

revision = "20260802_10"
down_revision = "20260802_09"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ifood_portal_imports",
        sa.Column("storage_status", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("file_deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("file_delete_reason", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "ifood_portal_imports",
        sa.Column("cleanup_last_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_ifood_portal_imports_storage_status",
        "ifood_portal_imports",
        ["storage_status"],
    )
    op.create_index(
        "ix_ifood_portal_imports_retention_until",
        "ifood_portal_imports",
        ["retention_until"],
    )
    # Fallback seguro (PostgreSQL): nao apaga arquivos; so define prazo futuro.
    op.execute(
        sa.text(
            """
            UPDATE ifood_portal_imports
            SET retention_until = COALESCE(completed_at, updated_at, created_at)
                + INTERVAL '30 days',
                storage_status = CASE
                    WHEN storage_key IS NOT NULL AND file_deleted_at IS NULL
                        THEN 'available'
                    ELSE storage_status
                END
            WHERE status IN (
                'completed', 'completed_with_errors', 'failed', 'cancelled'
            )
              AND retention_until IS NULL
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_ifood_portal_imports_retention_until", table_name="ifood_portal_imports")
    op.drop_index("ix_ifood_portal_imports_storage_status", table_name="ifood_portal_imports")
    op.drop_column("ifood_portal_imports", "cleanup_last_checked_at")
    op.drop_column("ifood_portal_imports", "file_delete_reason")
    op.drop_column("ifood_portal_imports", "file_deleted_at")
    op.drop_column("ifood_portal_imports", "retention_until")
    op.drop_column("ifood_portal_imports", "storage_status")
