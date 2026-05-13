"""
Scheduler para polling de pedidos do Saipos.
"""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.settings import Settings
from app.integrations.saipos.poller import SaiposPollingService

logger = logging.getLogger(__name__)


class SaiposPollingScheduler:
    """Gerencia o agendamento de polling do Saipos."""

    def __init__(
        self,
        *,
        polling_service: SaiposPollingService,
        settings: Settings,
    ) -> None:
        self.polling_service = polling_service
        self.settings = settings
        # UTC: 08:30 = 05:30 em America/Sao_Paulo (offset -3 padrao)
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        """Inicia o scheduler de polling do Saipos."""
        if not self.settings.saipos_polling_enabled:
            logger.info("Scheduler Saipos desabilitado por configuracao.")
            return
        if self.scheduler.running:
            return

        self.scheduler.add_job(
            self.polling_service.run_polling_cycle,
            trigger=CronTrigger(hour=8, minute=30, timezone="UTC"),
            id="saipos_polling",
            name="SaiposPollingService.run_polling_cycle",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )

        self.scheduler.start()
        logger.info("Scheduler Saipos iniciado (cron 08:30 UTC ~ 05:30 BRT).")

    def shutdown(self) -> None:
        """Encerra o scheduler do Saipos."""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler Saipos finalizado.")
