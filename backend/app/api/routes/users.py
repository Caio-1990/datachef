from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.rbac import Permission
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.user import (
    RoleListResponse,
    UserCreateRequest,
    UserListResponse,
    UserResponse,
    UserUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.user_service import UserService

router = APIRouter(tags=["users"])


@router.get("", response_model=UserListResponse)
async def list_users(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> UserListResponse:
    service = UserService(session)
    users = await service.list_users(current_user, current_user.tenant_id)
    return UserListResponse(users=[UserResponse(**u) for u in users])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> UserResponse:
    service = UserService(session)
    user = await service.create_user(current_user, current_user.tenant_id, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="user.create",
        resource="user",
        resource_id=user["id"],
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"email": payload.email, "role": payload.role},
    )
    await session.commit()
    return UserResponse(**user)


@router.get("/roles", response_model=RoleListResponse)
async def list_roles(
    current_user: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> RoleListResponse:
    roles = UserService.list_role_definitions(current_user)
    return RoleListResponse(roles=roles)


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> UserResponse:
    service = UserService(session)
    user = await service.update_user(current_user, user_id, payload)
    audit = AuditService(session)
    await audit.log_event(
        tenant_id=current_user.tenant_id,
        user_id=current_user.id,
        action="user.update",
        resource="user",
        resource_id=user_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"role": payload.role, "is_active": payload.is_active},
    )
    await session.commit()
    return UserResponse(**user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission(Permission.USER_MANAGE)),
) -> None:
    service = UserService(session)
    deleted = await service.delete_user(current_user, user_id)

    audit = AuditService(session)
    await audit.log_event(
        tenant_id=deleted["tenant_id"],
        user_id=current_user.id,
        action="user.delete",
        resource="user",
        resource_id=user_id,
        ip_address=None,
        user_agent=None,
        result="success",
        detail={"email": deleted["email"], "role": deleted["role"]},
    )
    await session.commit()
