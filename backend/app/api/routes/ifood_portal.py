"""Rotas de fundação do domínio iFood Portal (Épico 2).

Prefixo: /api/ifood-portal
Sem tabelas, sem upload, sem métricas simuladas.
"""

from fastapi import APIRouter, Depends

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.models.user import User
from app.schemas.ifood_portal import (
    IfoodPortalHealthResponse,
    IfoodPortalModuleItem,
    IfoodPortalModulesResponse,
)

router = APIRouter(prefix="/ifood-portal", tags=["ifood-portal"])

_MODULES: list[IfoodPortalModuleItem] = [
    IfoodPortalModuleItem(
        id="visao-geral",
        title="Visão Geral",
        path="/ifood/visao-geral",
        description="Indicadores consolidados do Portal iFood.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="financeiro",
        title="Financeiro",
        path="/ifood/financeiro",
        description="Conciliação e lançamentos financeiros.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="operacao",
        title="Operação",
        path="/ifood/operacao",
        description="Pedidos e operação básica do Portal.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="cancelamentos",
        title="Cancelamentos",
        path="/ifood/cancelamentos",
        description="Cancelamentos importados do Portal.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="entregas",
        title="Entregas",
        path="/ifood/entregas",
        description="Entregas reportadas nas planilhas.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="promocoes",
        title="Promoções",
        path="/ifood/promocoes",
        description="Promoções e incentivos do canal.",
        data_available=False,
    ),
    IfoodPortalModuleItem(
        id="importacoes",
        title="Importações",
        path="/ifood/importacoes",
        description="Histórico de importações (upload em épico posterior).",
        data_available=False,
    ),
]


@router.get("/health", response_model=IfoodPortalHealthResponse)
async def ifood_portal_health(
    _: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalHealthResponse:
    return IfoodPortalHealthResponse()


@router.get("/modules", response_model=IfoodPortalModulesResponse)
async def list_ifood_portal_modules(
    _: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalModulesResponse:
    return IfoodPortalModulesResponse(modules=list(_MODULES))
