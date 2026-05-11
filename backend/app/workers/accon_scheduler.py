import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.settings import Settings
from app.integrations.accon.poller import AcconPollingService

logger = logging.getLogger(__name__)


class AcconPollingScheduler:
    def __init__(self, *, polling_service: AcconPollingService, settings: Settings) -> None:
        self.polling_service = polling_service
        self.settings = settings
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        if not self.settings.acco_polling_enabled:
            logger.info("Scheduler Accon desabilitado por configuracao.")
            return
        if not self.settings.acco_api_base_url:
            logger.info("Scheduler Accon nao iniciado: ACCO_API_BASE_URL vazio.")
            return
        if self.scheduler.running:
            return

        self.scheduler.add_job(
            self.polling_service.run_polling_cycle,
            trigger="interval",
            seconds=self.settings.acco_polling_interval_seconds,
            id="accon-polling",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler Accon iniciado intervalo=%ss",
            self.settings.acco_polling_interval_seconds,
        )

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler Accon finalizado.")
