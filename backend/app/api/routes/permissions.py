from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.permission import MyPermissionsResponse
from app.services.permission_service import get_user_permissions, resolve_role_id

router = APIRouter(prefix="/permissions", tags=["permissions"])


@router.get("/me", response_model=MyPermissionsResponse)
async def get_my_permissions(current_user: User = Depends(get_current_user)) -> MyPermissionsResponse:
    """Retorna permissoes fixas do usuario logado."""
    role_id = resolve_role_id(role_id=getattr(current_user, "role_id", None), role=current_user.role)
    permissions = get_user_permissions(role_id)
    role_code = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
    return MyPermissionsResponse(
        role=role_code,
        role_id=role_id,
        allowed_pages=permissions["pages"],
        allowed_routes=permissions["routes"],
    )
