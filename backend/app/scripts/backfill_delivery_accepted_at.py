"""
Preenche accepted_at a partir de raw_payload->acceptanceDate quando o mapeamento antigo deixou NULL.

Uso (a partir de backend/):
  python app/scripts/backfill_delivery_accepted_at.py --tenant-id t-platform-001
  python app/scripts/backfill_delivery_accepted_at.py --tenant-id t-platform-001 --dry-run
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import text

from app.db.session import SessionLocal
from app.services.delivery_service import _parse_datetime

logger = logging.getLogger(__name__)


async def run(*, tenant_id: str, dry_run: bool) -> None:
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT id, raw_payload
                    FROM deliveries
                    WHERE tenant_id = :tenant_id
                      AND accepted_at IS NULL
                      AND raw_payload IS NOT NULL
                      AND COALESCE(raw_payload->>'acceptanceDate', '') <> ''
                    """
                ),
                {"tenant_id": tenant_id},
            )
        ).all()

        updated = 0
        for row in rows:
            payload = row.raw_payload if isinstance(row.raw_payload, dict) else {}
            parsed = _parse_datetime(payload.get("acceptanceDate") or payload.get("acceptance_date"))
            if parsed is None:
                continue
            if dry_run:
                updated += 1
                continue
            await session.execute(
                text("UPDATE deliveries SET accepted_at = :accepted_at WHERE id = :id"),
                {"accepted_at": parsed, "id": row.id},
            )
            updated += 1

        if not dry_run:
            await session.commit()

    logger.info(
        "%s %s linha(s) com acceptanceDate no payload.",
        "Atualizaria" if dry_run else "Atualizou",
        updated,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--tenant-id", required=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    asyncio.run(run(tenant_id=args.tenant_id, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
