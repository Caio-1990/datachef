from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.services.audit_service import AuditService

router = APIRouter(prefix="/rbac", tags=["rbac"])


@router.get("/operations")
def operations_view(
    _: User = Depends(require_permission(Permission.OPERATIONS_VIEW)),
) -> dict[str, str]:
    return {"message": "Acesso operacional permitido."}


@router.get("/dashboard")
def dashboard_view(
    _: User = Depends(require_permission(Permission.DASHBOARD_VIEW)),
) -> dict[str, str]:
    return {"message": "Acesso dashboard permitido."}


@router.get("/admin")
def admin_view(
    _: User = Depends(require_permission(Permission.SYSTEM_ADMIN)),
) -> dict[str, str]:
    return {"message": "Acesso administrativo permitido."}


@router.post("/permissions/change")
async def change_permission_demo(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.SYSTEM_ADMIN)),
) -> dict[str, str]:
    audit_service = AuditService(session)
    await audit_service.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="permission.change",
        resource="rbac",
        resource_id=current_user.id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"note": "Endpoint demonstrativo para auditoria de alteracao de permissao."},
    )
    await session.commit()
    return {"message": "Alteracao de permissao registrada."}
