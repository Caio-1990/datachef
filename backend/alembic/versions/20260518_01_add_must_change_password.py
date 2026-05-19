"""add must_change_password to users

Revision ID: 20260518_01
Revises: 20260514_02
Create Date: 2026-05-18
"""

import sqlalchemy as sa
from alembic import op

revision = "20260518_01"
down_revision = "20260514_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.execute(
        sa.text(
            "COMMENT ON COLUMN users.must_change_password IS "
            "'Flag que indica se o usuário deve trocar a senha no próximo login'"
        )
    )
    op.execute(sa.text("UPDATE users SET must_change_password = false"))
    op.create_index(
        "idx_users_must_change_password",
        "users",
        ["must_change_password"],
        unique=False,
        postgresql_where=sa.text("must_change_password = true"),
    )


def downgrade() -> None:
    op.drop_index("idx_users_must_change_password", table_name="users")
    op.drop_column("users", "must_change_password")
