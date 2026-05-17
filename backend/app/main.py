import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from slowapi import _rate_limit_exceeded_handler
from sqlalchemy import text

from app.api.router import api_router
from app.core.logging import configure_logging
from app.core.rate_limit import limiter
from app.core.settings import get_settings
from app.db.session import SessionLocal, engine
from app.integrations.accon.client import AcconClient
from app.integrations.accon.poller import AcconPollingService
from app.integrations.food_delivery.client import FoodDeliveryClient
from app.integrations.food_delivery.poller import FoodDeliveryPollingService
from app.integrations.goomer.client import GoomerClient
from app.integrations.goomer.poller import GoomerPollingService
from app.integrations.saipos.client import SaiposClient
from app.integrations.saipos.poller import SaiposPollingService
from app.integrations.ifood_client import IfoodClient
from app.middleware.correlation import CorrelationIdMiddleware
from app.middleware.security import SecurityHeadersMiddleware
from app.services.ifood_polling_service import IfoodPollingService
from app.workers.accon_scheduler import AcconPollingScheduler
from app.workers.food_delivery_scheduler import FoodDeliveryPollingScheduler
from app.workers.goomer_scheduler import GoomerPollingScheduler
from app.workers.saipos_scheduler import SaiposPollingScheduler
from app.workers.ifood_scheduler import IfoodPollingScheduler

logger = logging.getLogger(__name__)

_DB_READINESS_MAX_ATTEMPTS = 12
_DB_READINESS_RETRY_SECONDS = 5
_DB_READINESS_INITIAL_SLEEP_SECONDS = 5


async def wait_for_database_ready() -> None:
    """Aguarda o PostgreSQL (ex.: Railway) aceitar conexoes antes dos schedulers."""
    await asyncio.sleep(_DB_READINESS_INITIAL_SLEEP_SECONDS)
    last_error: Exception | None = None
    for attempt in range(1, _DB_READINESS_MAX_ATTEMPTS + 1):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("PostgreSQL respondeu ao ping (tentativa %s).", attempt)
            return
        except Exception as exc:
            last_error = exc
            logger.warning(
                "PostgreSQL indisponivel (tentativa %s/%s): %s",
                attempt,
                _DB_READINESS_MAX_ATTEMPTS,
                exc,
            )
            if attempt < _DB_READINESS_MAX_ATTEMPTS:
                await asyncio.sleep(_DB_READINESS_RETRY_SECONDS)
    msg = (
        f"PostgreSQL nao ficou disponivel apos {_DB_READINESS_MAX_ATTEMPTS} tentativas "
        f"(espera inicial {_DB_READINESS_INITIAL_SLEEP_SECONDS}s + "
        f"intervalo {_DB_READINESS_RETRY_SECONDS}s entre tentativas)."
    )
    raise RuntimeError(msg) from last_error


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    cors_origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
    if "*" in cors_origins:
        raise ValueError("CORS allow_origins nao pode conter '*' quando allow_credentials=True.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await wait_for_database_ready()

        ifood_client = IfoodClient(
            oauth_token_url=settings.ifood_oauth_token_url,
            events_url=settings.ifood_events_url,
        )
        polling_service = IfoodPollingService(
            session_factory=SessionLocal,
            settings=settings,
            client=ifood_client,
        )
        scheduler = IfoodPollingScheduler(
            polling_service=polling_service,
            settings=settings,
        )
        accon_client = AcconClient(
            base_url=settings.acco_api_base_url or "http://127.0.0.1",
            timeout_seconds=settings.acco_request_timeout_seconds,
            oauth_token_path=settings.acco_oauth_token_path,
            events_polling_path=settings.acco_events_polling_path,
            events_ack_path=settings.acco_events_ack_path,
            order_detail_path_template=settings.acco_order_detail_path_template,
        )
        accon_polling_service = AcconPollingService(
            session_factory=SessionLocal,
            settings=settings,
            client=accon_client,
        )
        accon_scheduler = AcconPollingScheduler(
            polling_service=accon_polling_service,
            settings=settings,
        )
        goomer_client = GoomerClient(
            base_url=(settings.goomer_api_base_url or "").strip() or None,
            timeout_seconds=settings.goomer_request_timeout_seconds,
            oauth_token_path=settings.goomer_oauth_token_path,
            events_polling_path=settings.goomer_events_polling_path,
            events_ack_path=settings.goomer_events_ack_path,
            order_detail_path_template=settings.goomer_order_detail_path_template,
        )
        goomer_polling_service = GoomerPollingService(
            session_factory=SessionLocal,
            settings=settings,
            client=goomer_client,
        )
        goomer_scheduler = GoomerPollingScheduler(
            polling_service=goomer_polling_service,
            settings=settings,
        )
        food_delivery_client = FoodDeliveryClient(
            base_url=settings.food_delivery_api_base_url,
            timeout_seconds=settings.food_delivery_request_timeout_seconds,
        )
        food_delivery_polling_service = FoodDeliveryPollingService(
            session_factory=SessionLocal,
            settings=settings,
            client=food_delivery_client,
        )
        food_delivery_scheduler = FoodDeliveryPollingScheduler(
            polling_service=food_delivery_polling_service,
            settings=settings,
        )
        app.state.ifood_polling_service = polling_service
        app.state.ifood_scheduler = scheduler
        app.state.accon_polling_service = accon_polling_service
        app.state.accon_scheduler = accon_scheduler
        app.state.goomer_polling_service = goomer_polling_service
        app.state.goomer_scheduler = goomer_scheduler
        app.state.food_delivery_polling_service = food_delivery_polling_service
        app.state.food_delivery_scheduler = food_delivery_scheduler
        scheduler.start()
        accon_scheduler.start()
        goomer_scheduler.start()
        food_delivery_scheduler.start()

        # Saipos
        saipos_client = SaiposClient(
            base_url=settings.saipos_api_base_url,
            timeout_seconds=settings.saipos_request_timeout_seconds,
        )
        saipos_polling_service = SaiposPollingService(
            session_factory=SessionLocal,
            settings=settings,
            client=saipos_client,
        )
        saipos_scheduler = SaiposPollingScheduler(
            polling_service=saipos_polling_service,
            settings=settings,
        )
        app.state.saipos_polling_service = saipos_polling_service
        app.state.saipos_scheduler = saipos_scheduler
        saipos_scheduler.start()
        try:
            yield
        finally:
            saipos_scheduler.shutdown()
            food_delivery_scheduler.shutdown()
            goomer_scheduler.shutdown()
            accon_scheduler.shutdown()
            scheduler.shutdown()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="DataChef backend API for Phase 1 pilot.",
        debug=settings.app_debug,
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", "-")
        client_ip = get_remote_address(request)
        logger.exception(
            "Unhandled exception request_path=%s method=%s client_ip=%s correlation_id=%s",
            request.url.path,
            request.method,
            client_ip,
            correlation_id,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "correlation_id": correlation_id,
            },
        )

    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
