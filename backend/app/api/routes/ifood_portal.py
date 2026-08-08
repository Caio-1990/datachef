"""Rotas de fundação do domínio iFood Portal (Épico 2).

Prefixo: /api/ifood-portal
Story 4.3: data_available da Visão Geral reflete pedidos/financeiro/cancelamentos.
Story 7.1: data_available de Entregas exige pedidos + sinal de campo de entrega.
Story 8.1: data_available de Promoções exige pedidos + campo promo OU lançamentos
store_promotion/ifood_subsidy.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.ifood_portal_cancellation import IfoodPortalCancellationORM
from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
from app.models.ifood_portal_import import IfoodPortalImportORM
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.user import User
from app.schemas.ifood_portal import (
    IfoodPortalHealthResponse,
    IfoodPortalModuleItem,
    IfoodPortalModulesResponse,
)

router = APIRouter(prefix="/ifood-portal", tags=["ifood-portal"])


def _base_modules(
    *,
    overview_available: bool,
    financial_available: bool,
    operations_available: bool,
    cancellations_available: bool,
    deliveries_available: bool,
    promotions_available: bool,
    imports_available: bool,
) -> list[IfoodPortalModuleItem]:
    return [
        IfoodPortalModuleItem(
            id="visao-geral",
            title="Visão Geral",
            path="/ifood/visao-geral",
            description="Indicadores consolidados do Portal iFood.",
            data_available=overview_available,
        ),
        IfoodPortalModuleItem(
            id="financeiro",
            title="Financeiro",
            path="/ifood/financeiro",
            description="Conciliação e lançamentos financeiros.",
            data_available=financial_available,
        ),
        IfoodPortalModuleItem(
            id="operacao",
            title="Operação",
            path="/ifood/operacao",
            description="Pedidos e operação básica do Portal.",
            data_available=operations_available,
        ),
        IfoodPortalModuleItem(
            id="cancelamentos",
            title="Cancelamentos",
            path="/ifood/cancelamentos",
            description="Cancelamentos importados do Portal.",
            data_available=cancellations_available,
        ),
        IfoodPortalModuleItem(
            id="entregas",
            title="Entregas",
            path="/ifood/entregas",
            description="Entregas reportadas nas planilhas.",
            data_available=deliveries_available,
        ),
        IfoodPortalModuleItem(
            id="promocoes",
            title="Promoções",
            path="/ifood/promocoes",
            description="Promoções e incentivos do canal.",
            data_available=promotions_available,
        ),
        IfoodPortalModuleItem(
            id="importacoes",
            title="Importações",
            path="/ifood/importacoes",
            description="Histórico de importações do Portal.",
            data_available=imports_available,
        ),
    ]


@router.get("/health", response_model=IfoodPortalHealthResponse)
async def ifood_portal_health(
    _: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
) -> IfoodPortalHealthResponse:
    return IfoodPortalHealthResponse()


@router.get("/modules", response_model=IfoodPortalModulesResponse)
async def list_ifood_portal_modules(
    current_user: User = Depends(require_permission(Permission.IFOOD_PORTAL_READ)),
    session: AsyncSession = Depends(get_db_session),
) -> IfoodPortalModulesResponse:
    tid = current_user.tenant_id
    O = IfoodPortalOrderORM
    orders_n = int(
        (
            await session.execute(
                select(func.count()).select_from(O).where(O.tenant_id == tid)
            )
        ).scalar_one()
        or 0
    )
    fin_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(IfoodPortalFinancialEntryORM)
                .where(IfoodPortalFinancialEntryORM.tenant_id == tid)
            )
        ).scalar_one()
        or 0
    )
    canc_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(IfoodPortalCancellationORM)
                .where(IfoodPortalCancellationORM.tenant_id == tid)
            )
        ).scalar_one()
        or 0
    )
    delivery_signals_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(O)
                .where(
                    and_(
                        O.tenant_id == tid,
                        or_(
                            and_(O.delivery_type.is_not(None), O.delivery_type != ""),
                            and_(
                                O.logistics_product.is_not(None),
                                O.logistics_product != "",
                            ),
                            O.distance_km.is_not(None),
                            O.actual_delivery_seconds.is_not(None),
                            O.delivery_delay_seconds.is_not(None),
                            O.delivery_fee.is_not(None),
                        ),
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    promo_order_signals_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(O)
                .where(
                    and_(
                        O.tenant_id == tid,
                        or_(
                            O.store_promotion_value.is_not(None),
                            O.ifood_promotion_value.is_not(None),
                            O.network_promotion_value.is_not(None),
                        ),
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    F = IfoodPortalFinancialEntryORM
    promo_fin_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(F)
                .where(
                    and_(
                        F.tenant_id == tid,
                        F.normalized_category.in_(
                            ("store_promotion", "ifood_subsidy")
                        ),
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    overview_available = orders_n > 0 or fin_n > 0 or canc_n > 0
    deliveries_available = orders_n > 0 and delivery_signals_n > 0
    # Story 8.1: pedidos com campo promo preenchido OU lançamentos financeiros promocionais.
    promotions_available = (orders_n > 0 and promo_order_signals_n > 0) or promo_fin_n > 0
    imports_n = int(
        (
            await session.execute(
                select(func.count())
                .select_from(IfoodPortalImportORM)
                .where(IfoodPortalImportORM.tenant_id == tid)
            )
        ).scalar_one()
        or 0
    )
    return IfoodPortalModulesResponse(
        modules=_base_modules(
            overview_available=overview_available,
            financial_available=fin_n > 0,
            operations_available=orders_n > 0,
            cancellations_available=canc_n > 0,
            deliveries_available=deliveries_available,
            promotions_available=promotions_available,
            imports_available=imports_n > 0,
        )
    )
