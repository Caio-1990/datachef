import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.settings import Settings
from app.services.ifood_polling_service import IfoodPollingService

logger = logging.getLogger(__name__)


class IfoodPollingScheduler:
    def __init__(self, *, polling_service: IfoodPollingService, settings: Settings) -> None:
        self.polling_service = polling_service
        self.settings = settings
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        if not self.settings.ifood_polling_enabled:
            logger.info("Scheduler iFood desabilitado por configuracao.")
            return
        if self.scheduler.running:
            return

        self.scheduler.add_job(
            self.polling_service.run_polling_cycle,
            trigger="interval",
            seconds=self.settings.ifood_polling_interval_seconds,
            id="ifood-polling",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler iFood iniciado intervalo=%ss",
            self.settings.ifood_polling_interval_seconds,
        )

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler iFood finalizado.")
