import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.settings import Settings
from app.integrations.goomer.poller import GoomerPollingService

logger = logging.getLogger(__name__)


class GoomerPollingScheduler:
    def __init__(self, *, polling_service: GoomerPollingService, settings: Settings) -> None:
        self.polling_service = polling_service
        self.settings = settings
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        if not self.settings.goomer_polling_enabled:
            logger.info("Scheduler Goomer desabilitado por configuracao.")
            return
        if not (self.settings.goomer_api_base_url or "").strip():
            logger.info("Scheduler Goomer nao iniciado: GOOMER_API_BASE_URL vazio.")
            return
        if self.scheduler.running:
            return

        self.scheduler.add_job(
            self.polling_service.run_polling_cycle,
            trigger="interval",
            seconds=self.settings.goomer_polling_interval_seconds,
            id="goomer-polling",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler Goomer iniciado intervalo=%ss",
            self.settings.goomer_polling_interval_seconds,
        )

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler Goomer finalizado.")
