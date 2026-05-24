"""
Reprocessa vendas Saipos em datas específicas (ex.: falha 504).

Uso (a partir do diretório `backend/`):
  python app/scripts/reprocess_saipos_dates.py
"""
from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.core.settings import get_settings
from app.db.session import SessionLocal
from app.integrations.saipos.client import SaiposClient
from app.integrations.saipos.poller import SaiposPollingService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main() -> None:
    settings = get_settings()
    client = SaiposClient(
        base_url=settings.saipos_api_base_url,
        timeout_seconds=settings.saipos_request_timeout_seconds,
    )
    service = SaiposPollingService(
        session_factory=SessionLocal,
        settings=settings,
        client=client,
    )
    processed = await service.reprocess_date_range("2026-05-22", "2026-05-23")
    logger.info("Reprocessamento Saipos concluído: %s pedidos processados", processed)


if __name__ == "__main__":
    asyncio.run(main())
