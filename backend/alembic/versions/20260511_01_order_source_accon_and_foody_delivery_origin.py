"""order_source_enum: acco -> accon; backfill deliveries.origin_source from Foody notes."""

import sqlalchemy as sa
from alembic import op

revision = "20260511_01"
down_revision = "20260505_01"
branch_labels = None
depends_on = None

_ORIGIN_ID_RE = r"\(Id\.\s*([0-9]+)"


def upgrade() -> None:
    bind = op.get_bind()

    # ADD VALUE precisa de commit antes de usar o novo rótulo no mesmo fluxo (PostgreSQL).
    with op.get_context().autocommit_block():
        op.execute(sa.text("ALTER TYPE order_source_enum ADD VALUE IF NOT EXISTS 'accon'"))

    bind.execute(sa.text("UPDATE orders SET source = 'accon' WHERE source = 'acco'"))
    bind.execute(sa.text("UPDATE integration_sync_log SET source = 'accon' WHERE source = 'acco'"))
    bind.execute(sa.text("UPDATE deliveries SET origin_source = 'accon' WHERE origin_source = 'acco'"))

    bind.execute(
        sa.text(
            """
            UPDATE deliveries
            SET origin_source = 'accon',
                origin_external_id = COALESCE(
                    (regexp_match(raw_payload->>'notes', :pat, 'i'))[1],
                    origin_external_id
                )
            WHERE origin_source IS NULL
              AND raw_payload->>'notes' ILIKE '%Pago Site Online%'
            """
        ),
        {"pat": _ORIGIN_ID_RE},
    )
    bind.execute(
        sa.text(
            """
            UPDATE deliveries
            SET origin_source = 'ifood',
                origin_external_id = COALESCE(
                    (regexp_match(raw_payload->>'notes', :pat, 'i'))[1],
                    origin_external_id
                )
            WHERE origin_source IS NULL
              AND raw_payload->>'notes' IS NOT NULL
              AND raw_payload->>'notes' NOT ILIKE '%Pago Site Online%'
              AND raw_payload->>'notes' ~ :id_prefix
            """
        ),
        {"pat": _ORIGIN_ID_RE, "id_prefix": r"\(Id\.\s*[0-9]+"},
    )
    bind.execute(
        sa.text(
            """
            UPDATE deliveries
            SET origin_source = 'ifood'
            WHERE origin_source IS NULL
              AND raw_payload->>'notes' ILIKE '%ifood%'
            """
        )
    )
    bind.execute(
        sa.text(
            """
            UPDATE deliveries
            SET origin_source = 'goomer'
            WHERE origin_source IS NULL
              AND raw_payload->>'notes' ILIKE '%goomer%'
            """
        )
    )
    bind.execute(
        sa.text(
            """
            UPDATE deliveries
            SET origin_source = 'accon'
            WHERE origin_source IS NULL
              AND (
                raw_payload->>'notes' ILIKE '%accon%'
                OR raw_payload->>'notes' ILIKE '%acco%'
              )
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("UPDATE deliveries SET origin_source = 'acco' WHERE origin_source = 'accon'"))
    bind.execute(sa.text("UPDATE integration_sync_log SET source = 'acco' WHERE source = 'accon'"))
    bind.execute(sa.text("UPDATE orders SET source = 'acco' WHERE source = 'accon'"))
