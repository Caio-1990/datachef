"""
Reprocessa delivery_due_at e collected_at a partir do raw_payload Foody.

delivery_due_at: deliveryDueDate → fallback deliveryDate (histórico).

Uso:
  python app/scripts/backfill_foody_delivery_timestamps.py --tenant-id t-platform-001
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

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.delivery import DeliveryORM
from app.services.delivery_service import DeliveryService

logger = logging.getLogger(__name__)

BATCH_SIZE = 100


def _payload_fields(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    built = DeliveryService._build_payload_data(
        foody_uid="x",
        foody_id="x",
        payload=raw,
        origin_source=None,
        origin_external_id=None,
    )
    return {
        "collected_at": built.get("collected_at"),
        "delivery_due_at": built.get("delivery_due_at"),
        "due_at": built.get("due_at"),
    }


async def run(*, tenant_id: str | None, dry_run: bool) -> None:
    async with SessionLocal() as session:
        filters = [DeliveryORM.raw_payload.isnot(None)]
        if tenant_id:
            filters.append(DeliveryORM.tenant_id == tenant_id)

        total = int(
            (await session.execute(select(func.count()).select_from(DeliveryORM).where(*filters))).scalar() or 0
        )
        logger.info("Processando %s entrega(s)...", total)

        offset = 0
        updated = 0
        while offset < total:
            result = await session.execute(
                select(DeliveryORM).where(*filters).order_by(DeliveryORM.created_at.asc()).offset(offset).limit(BATCH_SIZE)
            )
            rows = list(result.scalars().all())
            if not rows:
                break

            for row in rows:
                fields = _payload_fields(row.raw_payload)
                changed = False
                if fields.get("delivery_due_at") != row.delivery_due_at:
                    row.delivery_due_at = fields.get("delivery_due_at")
                    changed = True
                if fields.get("collected_at") != row.collected_at:
                    row.collected_at = fields.get("collected_at")
                    changed = True
                if fields.get("due_at") != row.due_at:
                    row.due_at = fields.get("due_at")
                    changed = True
                if changed:
                    updated += 1

            if not dry_run:
                await session.commit()
            else:
                await session.rollback()

            offset += BATCH_SIZE
            logger.info("Progresso: %s/%s (%s alterados)", min(offset, total), total, updated)

        logger.info("Concluído. %s registro(s) atualizado(s).", updated)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(tenant_id=args.tenant_id, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
