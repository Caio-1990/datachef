"""
Preenche expected_delivery_time e on_time a partir de raw_payload (collectionPoint + deliveryPoint).

Uso (a partir de backend/ ou /app no container):
  python app/scripts/backfill_delivery_timing.py
  python app/scripts/backfill_delivery_timing.py --tenant-id t-platform-001
  python app/scripts/backfill_delivery_timing.py --tenant-id t-platform-001 --dry-run
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import Any

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import func, select, update

from app.db.session import SessionLocal
from app.integrations.food_delivery.utils import compute_delivery_timing_fields
from app.models.delivery import DeliveryORM

logger = logging.getLogger(__name__)

BATCH_SIZE = 50


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


async def run(*, tenant_id: str | None, dry_run: bool) -> None:
    async with SessionLocal() as session:
        filters = [
            DeliveryORM.expected_delivery_time.is_(None),
            DeliveryORM.raw_payload.isnot(None),
            DeliveryORM.delivered_at.isnot(None),
        ]
        if tenant_id:
            filters.append(DeliveryORM.tenant_id == tenant_id)

        total = int(
            (await session.execute(select(func.count()).select_from(DeliveryORM).where(*filters))).scalar() or 0
        )
        if total == 0:
            logger.info("Nenhum pedido pendente de backfill.")
            return

        logger.info("Encontrados %s pedido(s) para backfill.", total)
        processed = 0
        updated = 0
        skipped = 0

        while True:
            result = await session.execute(
                select(DeliveryORM).where(*filters).order_by(DeliveryORM.created_at.asc()).limit(BATCH_SIZE)
            )
            rows = list(result.scalars().all())
            if not rows:
                break

            for row in rows:
                processed += 1
                payload = _as_dict(row.raw_payload)

                collection_point = _as_dict(payload.get("collectionPoint"))
                delivery_point = _as_dict(payload.get("deliveryPoint"))

                expected_at, on_time = await compute_delivery_timing_fields(
                    session,
                    order_date=row.created_at,
                    collection_point=collection_point or None,
                    delivery_point=delivery_point or None,
                    delivered_at=row.delivered_at,
                    delivery_class=1,
                )

                if expected_at is None:
                    skipped += 1
                    continue

                if dry_run:
                    updated += 1
                    continue

                await session.execute(
                    update(DeliveryORM)
                    .where(DeliveryORM.id == row.id)
                    .values(
                        delivery_address=delivery_point,
                        expected_delivery_time=expected_at,
                        on_time=on_time,
                    )
                )
                updated += 1

            if not dry_run:
                await session.commit()

            logger.info("Processados %s/%s pedidos...", processed, total)

        logger.info(
            "%s concluido: %s atualizado(s), %s ignorado(s) (sem coordenadas), total=%s.",
            "Dry-run" if dry_run else "Backfill",
            updated,
            skipped,
            total,
        )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Backfill expected_delivery_time / on_time em deliveries.")
    parser.add_argument("--tenant-id", default=None, help="Filtrar por tenant (opcional).")
    parser.add_argument("--dry-run", action="store_true", help="Simula sem gravar no banco.")
    args = parser.parse_args()
    asyncio.run(run(tenant_id=args.tenant_id, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
