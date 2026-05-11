"""create tenant integrations platform tables

Revision ID: 20260429_03
Revises: 20260429_02
Create Date: 2026-04-29 19:35:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "20260429_03"
down_revision = "20260429_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connector_status_enum = postgresql.ENUM(
        "active",
        "pending",
        "auth_error",
        "rate_limit_error",
        "disconnected",
        name="tenant_connector_status_enum",
        create_type=True,
    )
    credential_type_enum = postgresql.ENUM(
        "api_key",
        "oauth2",
        "webhook_secret",
        name="integration_credential_type_enum",
        create_type=True,
    )
    connector_status_enum_ref = postgresql.ENUM(name="tenant_connector_status_enum", create_type=False)
    credential_type_enum_ref = postgresql.ENUM(name="integration_credential_type_enum", create_type=False)

    bind = op.get_bind()
    connector_status_enum.create(bind, checkfirst=True)
    credential_type_enum.create(bind, checkfirst=True)

    op.create_table(
        "connectors",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="ux_connectors_slug"),
    )

    op.create_table(
        "tenant_connectors",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("connector_id", sa.String(length=36), nullable=False),
        sa.Column("status", connector_status_enum_ref, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["connector_id"], ["connectors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "connector_id", name="ux_tenant_connectors_tenant_connector"),
    )
    op.create_index("ix_tenant_connectors_tenant_status", "tenant_connectors", ["tenant_id", "status"], unique=False)

    op.create_table(
        "integration_credentials",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("connector_id", sa.String(length=36), nullable=False),
        sa.Column("credential_type", credential_type_enum_ref, nullable=False),
        sa.Column("encrypted_value", sa.Text(), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["connector_id"], ["connectors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "connector_id",
            "credential_type",
            name="ux_integration_credentials_tenant_connector_type",
        ),
    )
    op.create_index(
        "ix_integration_credentials_tenant_connector",
        "integration_credentials",
        ["tenant_id", "connector_id"],
        unique=False,
    )

    op.bulk_insert(
        sa.table(
            "connectors",
            sa.column("id", sa.String),
            sa.column("name", sa.String),
            sa.column("slug", sa.String),
            sa.column("description", sa.Text),
            sa.column("is_active", sa.Boolean),
        ),
        [
            {
                "id": "c-conn-ifood-001",
                "name": "iFood",
                "slug": "ifood",
                "description": "Conector oficial para eventos e conciliacao iFood.",
                "is_active": True,
            },
            {
                "id": "c-conn-goomer-001",
                "name": "Goomer",
                "slug": "goomer",
                "description": "Conector para ingestao de pedidos da plataforma Goomer.",
                "is_active": True,
            },
            {
                "id": "c-conn-food-delivery-001",
                "name": "Food Delivery",
                "slug": "food_delivery",
                "description": "Conector para pedidos do canal Food Delivery.",
                "is_active": True,
            },
            {
                "id": "c-conn-acco-001",
                "name": "Accon",
                "slug": "acco",
                "description": "Conector Open Delivery (Accon) para pedidos e operacao.",
                "is_active": True,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_integration_credentials_tenant_connector", table_name="integration_credentials")
    op.drop_table("integration_credentials")

    op.drop_index("ix_tenant_connectors_tenant_status", table_name="tenant_connectors")
    op.drop_table("tenant_connectors")

    op.drop_table("connectors")

    bind = op.get_bind()
    credential_type_enum = postgresql.ENUM(name="integration_credential_type_enum")
    connector_status_enum = postgresql.ENUM(name="tenant_connector_status_enum")
    credential_type_enum.drop(bind, checkfirst=True)
    connector_status_enum.drop(bind, checkfirst=True)
