from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.integrations import router as integrations_router
from app.api.routes.ifood_portal import router as ifood_portal_router
from app.api.routes.ifood_portal_imports import router as ifood_portal_imports_router
from app.api.routes.ifood_portal_maintenance import router as ifood_portal_maintenance_router
from app.api.routes.ifood_portal_cancellations import (
    router as ifood_portal_cancellations_router,
)
from app.api.routes.ifood_portal_financial import router as ifood_portal_financial_router
from app.api.routes.ifood_portal_operations import (
    router as ifood_portal_operations_router,
)
from app.api.routes.ifood_portal_overview import router as ifood_portal_overview_router
from app.api.routes.ifood_portal_deliveries import router as ifood_portal_deliveries_router
from app.api.routes.ifood_portal_promotions import router as ifood_portal_promotions_router
from app.api.routes.logistics import router as logistics_router
from app.api.routes.rbac_demo import router as rbac_router
from app.api.routes.tenants import router as tenants_router
from app.api.routes.permissions import router as permissions_router
from app.api.routes.stores import router as stores_router
from app.api.routes.users import router as users_router
from app.core.settings import get_settings

api_router = APIRouter()


@api_router.get("/health", tags=["system"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


api_router.include_router(auth_router)
api_router.include_router(analytics_router)
api_router.include_router(logistics_router)
api_router.include_router(integrations_router)
api_router.include_router(ifood_portal_router)
api_router.include_router(ifood_portal_imports_router, prefix="/ifood-portal")
api_router.include_router(ifood_portal_maintenance_router, prefix="/ifood-portal")
api_router.include_router(ifood_portal_financial_router)
api_router.include_router(ifood_portal_cancellations_router)
api_router.include_router(ifood_portal_operations_router)
api_router.include_router(ifood_portal_overview_router)
api_router.include_router(ifood_portal_deliveries_router)
api_router.include_router(ifood_portal_promotions_router)
api_router.include_router(tenants_router)
api_router.include_router(users_router, prefix="/users")
api_router.include_router(stores_router)
api_router.include_router(permissions_router)

if get_settings().environment == "development":
    api_router.include_router(rbac_router)
