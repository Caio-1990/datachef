"""create integration sync log table

Revision ID: 20260429_02
Revises: 20260429_01
Create Date: 2026-04-29 16:35:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260429_02"
down_revision = "20260429_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sync_status_enum = postgresql.ENUM(
        "success",
        "error",
        "rate_limit",
        "auth_error",
        name="integration_sync_status_enum",
        create_type=True,
    )
    source_enum_ref = postgresql.ENUM(name="order_source_enum", create_type=False)
    sync_status_enum_ref = postgresql.ENUM(name="integration_sync_status_enum", create_type=False)

    bind = op.get_bind()
    sync_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "integration_sync_log",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("source", source_enum_ref, nullable=False),
        sa.Column("status", sync_status_enum_ref, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("orders_processed", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_integration_sync_log_tenant_synced_at", "integration_sync_log", ["tenant_id", "synced_at"], unique=False)
    op.create_index("ix_integration_sync_log_status", "integration_sync_log", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_integration_sync_log_status", table_name="integration_sync_log")
    op.drop_index("ix_integration_sync_log_tenant_synced_at", table_name="integration_sync_log")
    op.drop_table("integration_sync_log")

    bind = op.get_bind()
    sync_status_enum = postgresql.ENUM(name="integration_sync_status_enum")
    sync_status_enum.drop(bind, checkfirst=True)
