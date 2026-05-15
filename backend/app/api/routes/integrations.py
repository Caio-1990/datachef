from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_permission
from app.core.rate_limit import limiter, token_or_ip_key
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.integration import (
    ConnectorListResponse,
    CredentialsUpsertRequest,
    CredentialsUpsertResponse,
    IntegrationHealthResponse,
    IntegrationTestResponse,
)
from app.integrations.food_delivery.poller import FoodDeliveryPollingService
from app.integrations.saipos.poller import SaiposPollingService
from app.services.ifood_polling_service import IfoodPollingService
from app.services.integration_service import IntegrationService

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.post("/ifood/sync")
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def sync_ifood_now(
    request: Request,
    response: Response,
    _: User = Depends(require_permission(Permission.SYSTEM_ADMIN)),
) -> JSONResponse:
    polling_service: IfoodPollingService | None = getattr(request.app.state, "ifood_polling_service", None)
    if polling_service is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "Servico de polling iFood nao inicializado."},
        )
    await polling_service.run_polling_cycle()
    return JSONResponse(status_code=202, content={"message": "Sincronizacao iFood executada."})


@router.post("/food_delivery/sync")
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def sync_food_delivery_now(
    request: Request,
    response: Response,
    _: User = Depends(get_current_user),
) -> JSONResponse:
    polling_service: FoodDeliveryPollingService | None = getattr(request.app.state, "food_delivery_polling_service", None)
    if polling_service is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "Servico de polling Food Delivery nao inicializado."},
        )
    await polling_service.run_polling_cycle()
    return JSONResponse(status_code=202, content={"message": "Sincronizacao Food Delivery executada."})


@router.post("/saipos/sync")
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def sync_saipos_now(
    request: Request,
    response: Response,
    background_tasks: BackgroundTasks,
    _: User = Depends(get_current_user),
) -> JSONResponse:
    polling_service: SaiposPollingService | None = getattr(request.app.state, "saipos_polling_service", None)
    if polling_service is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "Servico de polling Saipos nao inicializado."},
        )
    background_tasks.add_task(polling_service.run_full_import)
    return JSONResponse(
        status_code=202,
        content={
            "message": "Sincronizacao Saipos enfileirada (historico por turno em janelas de 15 dias + atualizacao recente). Pode levar varios minutos; dados aparecem nos canais iFood, Goomer e Outros.",
        },
    )


@router.get("/connectors", response_model=ConnectorListResponse)
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def list_connectors(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> ConnectorListResponse:
    service = IntegrationService(session)
    connectors = await service.list_connectors(tenant_id=user.tenant_id)
    return ConnectorListResponse(connectors=connectors)


@router.post("/{connector_slug}/credentials", response_model=CredentialsUpsertResponse)
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def create_credentials(
    request: Request,
    response: Response,
    connector_slug: str,
    payload: CredentialsUpsertRequest,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> CredentialsUpsertResponse:
    service = IntegrationService(session)
    result = await service.upsert_credentials(
        tenant_id=user.tenant_id,
        connector_slug=connector_slug,
        credentials=[
            {
                "credential_type": credential.credential_type.value,
                "label": credential.label,
                "value": credential.value,
            }
            for credential in payload.credentials
        ],
    )
    return CredentialsUpsertResponse(**result)


@router.put("/{connector_slug}/credentials", response_model=CredentialsUpsertResponse)
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def update_credentials(
    request: Request,
    response: Response,
    connector_slug: str,
    payload: CredentialsUpsertRequest,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> CredentialsUpsertResponse:
    service = IntegrationService(session)
    result = await service.upsert_credentials(
        tenant_id=user.tenant_id,
        connector_slug=connector_slug,
        credentials=[
            {
                "credential_type": credential.credential_type.value,
                "label": credential.label,
                "value": credential.value,
            }
            for credential in payload.credentials
        ],
    )
    return CredentialsUpsertResponse(**result)


@router.post("/{connector_slug}/test", response_model=IntegrationTestResponse)
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def test_connector(
    request: Request,
    response: Response,
    connector_slug: str,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> IntegrationTestResponse:
    service = IntegrationService(session)
    result = await service.test_connection(
        tenant_id=user.tenant_id,
        connector_slug=connector_slug,
    )
    return IntegrationTestResponse(**result)


@router.get("/health", response_model=IntegrationHealthResponse)
@limiter.limit("30/minute", key_func=token_or_ip_key)
async def integration_health(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    user: User = Depends(get_current_user),
) -> IntegrationHealthResponse:
    service = IntegrationService(session)
    health = await service.get_health(tenant_id=user.tenant_id)
    return IntegrationHealthResponse(integrations=health)
