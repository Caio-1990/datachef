"""delivery time ranges + expected delivery columns

Revision ID: 20260524_01
Revises: 20260518_04
Create Date: 2026-05-24
"""

import sqlalchemy as sa
from alembic import op

revision = "20260524_01"
down_revision = "20260518_04"
branch_labels = None
depends_on = None

_DISTANCE_MAX_KM = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 7.0, 10.0, 20.0]

_CLASS_TIMES: dict[int, list[int]] = {
    1: [30, 39, 39, 39, 45, 45, 50, 50, 55, 60, 65, 70, 75],
    2: [49, 49, 49, 49, 55, 55, 60, 60, 65, 70, 75, 80, 85],
    3: [59, 59, 59, 59, 65, 65, 70, 70, 75, 80, 85, 90, 95],
    4: [69, 69, 69, 69, 75, 75, 80, 80, 85, 90, 95, 100, 105],
    5: [79, 79, 79, 79, 85, 85, 90, 90, 95, 100, 105, 110, 115],
}


def _seed_rows() -> list[dict[str, float | int]]:
    rows: list[dict[str, float | int]] = []
    mins = [0.0, *_DISTANCE_MAX_KM[:-1]]
    for delivery_class, times in _CLASS_TIMES.items():
        for min_km, max_km, minutes in zip(mins, _DISTANCE_MAX_KM, times, strict=True):
            rows.append(
                {
                    "min_distance_km": min_km,
                    "max_distance_km": max_km,
                    "delivery_class": delivery_class,
                    "time_minutes": minutes,
                }
            )
    return rows


def upgrade() -> None:
    op.create_table(
        "delivery_time_ranges",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("min_distance_km", sa.Float(), nullable=False),
        sa.Column("max_distance_km", sa.Float(), nullable=False),
        sa.Column("delivery_class", sa.Integer(), nullable=False),
        sa.Column("time_minutes", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_delivery_time_ranges_class_distance",
        "delivery_time_ranges",
        ["delivery_class", "min_distance_km", "max_distance_km"],
        unique=False,
    )

    table = sa.table(
        "delivery_time_ranges",
        sa.column("min_distance_km", sa.Float()),
        sa.column("max_distance_km", sa.Float()),
        sa.column("delivery_class", sa.Integer()),
        sa.column("time_minutes", sa.Integer()),
    )
    op.bulk_insert(table, _seed_rows())

    op.add_column("deliveries", sa.Column("expected_delivery_time", sa.DateTime(timezone=True), nullable=True))
    op.add_column("deliveries", sa.Column("on_time", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("deliveries", "on_time")
    op.drop_column("deliveries", "expected_delivery_time")
    op.drop_index("ix_delivery_time_ranges_class_distance", table_name="delivery_time_ranges")
    op.drop_table("delivery_time_ranges")
