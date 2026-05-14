"""orders: table_number e table_notes (Saipos / mapa de mesas)."""

import sqlalchemy as sa
from alembic import op

revision = "20260514_01"
down_revision = "20260513_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("table_number", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("table_notes", sa.Text(), nullable=True))
    op.create_index(
        "idx_orders_table_number",
        "orders",
        ["table_number"],
        unique=False,
        postgresql_where=sa.text("table_number IS NOT NULL"),
    )
    op.create_index(
        "idx_orders_table_analytics",
        "orders",
        ["tenant_id", "table_number", "created_at"],
        unique=False,
        postgresql_where=sa.text("table_number IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_orders_table_analytics", table_name="orders")
    op.drop_index("idx_orders_table_number", table_name="orders")
    op.drop_column("orders", "table_notes")
    op.drop_column("orders", "table_number")
