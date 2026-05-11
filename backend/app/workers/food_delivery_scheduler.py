import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.settings import Settings
from app.integrations.food_delivery.poller import FoodDeliveryPollingService

logger = logging.getLogger(__name__)


class FoodDeliveryPollingScheduler:
    def __init__(self, *, polling_service: FoodDeliveryPollingService, settings: Settings) -> None:
        self.polling_service = polling_service
        self.settings = settings
        self.scheduler = AsyncIOScheduler(timezone="UTC")

    def start(self) -> None:
        if not self.settings.food_delivery_polling_enabled:
            logger.info("Scheduler Foody desabilitado por configuracao.")
            return
        if self.scheduler.running:
            return

        self.scheduler.add_job(
            self.polling_service.run_polling_cycle,
            trigger="interval",
            seconds=self.settings.food_delivery_polling_interval_seconds,
            id="food-delivery-polling",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler Foody iniciado intervalo=%ss",
            self.settings.food_delivery_polling_interval_seconds,
        )

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler Foody finalizado.")
