"""create pages and role_permissions tables

Revision ID: 20260518_02
Revises: 20260518_01
Create Date: 2026-05-18
"""

import sqlalchemy as sa
from alembic import op

revision = "20260518_02"
down_revision = "20260518_01"
branch_labels = None
depends_on = None

DEFAULT_PAGES = [
    ("dashboard", "Dashboard", "Visao geral e indicadores principais", 1),
    ("pedidos", "Pedidos", "Listagem e resumo de pedidos", 2),
    ("entregas", "Entregas", "Logistica e entregas em andamento", 3),
    ("analises", "Análises", "Vendas, cancelamentos e performance", 4),
    ("configuracoes", "Configuracoes", "Usuarios e preferencias do tenant", 5),
]


def upgrade() -> None:
    op.create_table(
        "pages",
        sa.Column("id", sa.SmallInteger(), autoincrement=True, nullable=False),
        sa.Column("page_key", sa.String(length=50), nullable=False),
        sa.Column("page_name", sa.String(length=100), nullable=False),
        sa.Column("page_description", sa.String(length=255), nullable=True),
        sa.Column("display_order", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("page_key", name="ux_pages_page_key"),
    )
    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("role_id", sa.SmallInteger(), nullable=False),
        sa.Column("page_id", sa.SmallInteger(), nullable=False),
        sa.Column("can_access", sa.Boolean(), nullable=False, server_default=sa.text("false")),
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
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["user_roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["page_id"], ["pages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "role_id", "page_id", name="ux_role_permissions_tenant_role_page"
        ),
    )
    op.create_index("ix_role_permissions_tenant_id", "role_permissions", ["tenant_id"])
    op.create_index("ix_role_permissions_role_id", "role_permissions", ["role_id"])
    op.create_index("ix_role_permissions_page_id", "role_permissions", ["page_id"])
    op.create_index(
        "ix_role_permissions_tenant_can_access",
        "role_permissions",
        ["tenant_id", "can_access"],
    )

    pages_table = sa.table(
        "pages",
        sa.column("page_key", sa.String),
        sa.column("page_name", sa.String),
        sa.column("page_description", sa.String),
        sa.column("display_order", sa.SmallInteger),
    )
    op.bulk_insert(
        pages_table,
        [
            {
                "page_key": key,
                "page_name": name,
                "page_description": desc,
                "display_order": order,
            }
            for key, name, desc, order in DEFAULT_PAGES
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_role_permissions_tenant_can_access", table_name="role_permissions")
    op.drop_index("ix_role_permissions_page_id", table_name="role_permissions")
    op.drop_index("ix_role_permissions_role_id", table_name="role_permissions")
    op.drop_index("ix_role_permissions_tenant_id", table_name="role_permissions")
    op.drop_table("role_permissions")
    op.drop_table("pages")
