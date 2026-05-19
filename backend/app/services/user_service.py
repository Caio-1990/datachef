from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password import hash_password
from app.core.rbac import ROLE_PERMISSIONS, TENANT_ASSIGNABLE_ROLES
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreateRequest, UserUpdateRequest


def _user_response(user_row, role_row) -> dict:
    return {
        "id": user_row.id,
        "tenant_id": user_row.tenant_id,
        "email": user_row.email,
        "full_name": user_row.full_name,
        "role": role_row.code,
        "is_active": user_row.is_active,
        "must_change_password": user_row.must_change_password,
        "created_at": user_row.created_at,
        "updated_at": user_row.updated_at,
    }


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = UserRepository(session)

    def _assert_can_manage_actor(self, actor: User, target_role: UserRole) -> None:
        if actor.role == UserRole.DEV_ADMIN_GLOBAL:
            return
        if actor.role != UserRole.ADMIN_TENANT:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissao para gerenciar usuarios.")
        if target_role not in TENANT_ASSIGNABLE_ROLES and target_role != UserRole.ADMIN_TENANT:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Perfil nao permitido.")

    def _resolve_assignable_role(self, actor: User, role_code: str) -> UserRole:
        try:
            role = UserRole(role_code)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Perfil invalido.") from exc

        if actor.role == UserRole.ADMIN_TENANT:
            if role not in TENANT_ASSIGNABLE_ROLES:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Administrador do tenant so pode cadastrar Diretoria, Gerencia ou Operacional.",
                )
        elif actor.role == UserRole.DEV_ADMIN_GLOBAL:
            global_assignable = {
                UserRole.DEV_ADMIN_GLOBAL,
                UserRole.ADMIN_TENANT,
                *TENANT_ASSIGNABLE_ROLES,
            }
            if role not in global_assignable:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Perfil nao permitido.")
        else:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissao para gerenciar usuarios.")
        return role

    async def list_users(self, actor: User, tenant_id: str) -> list[dict]:
        if actor.role != UserRole.DEV_ADMIN_GLOBAL and actor.tenant_id != tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado ao tenant.")
        exclude_global = actor.role != UserRole.DEV_ADMIN_GLOBAL
        rows = await self.repository.list_by_tenant(
            tenant_id,
            exclude_dev_admin_global=exclude_global,
        )
        return [_user_response(u, r) for u, r in rows]

    async def create_user(self, actor: User, tenant_id: str, payload: UserCreateRequest) -> dict:
        if actor.role != UserRole.DEV_ADMIN_GLOBAL and actor.tenant_id != tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado ao tenant.")

        role = self._resolve_assignable_role(actor, payload.role)
        existing = await self.repository.get_by_email_in_tenant(tenant_id, payload.email)
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="E-mail ja cadastrado neste tenant.")

        role_row = await self.repository.get_role_by_code(role.value)
        if role_row is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Perfil nao encontrado.")

        user_row = await self.repository.create(
            tenant_id=tenant_id,
            role_id=role_row.id,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
        )
        return _user_response(user_row, role_row)

    async def update_user(self, actor: User, user_id: str, payload: UserUpdateRequest) -> dict:
        record = await self.repository.get_by_id(user_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario nao encontrado.")
        user_row, role_row = record

        if actor.role != UserRole.DEV_ADMIN_GLOBAL and actor.tenant_id != user_row.tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado ao usuario.")

        target_role = UserRole(role_row.code)
        self._assert_can_manage_actor(actor, target_role)

        if user_row.id == actor.id:
            if payload.role is not None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Nao e permitido alterar o proprio perfil.",
                )
            if actor.role == UserRole.ADMIN_TENANT and payload.is_active is False:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Nao e permitido desativar a si mesmo.",
                )

        if payload.role is not None:
            new_role = self._resolve_assignable_role(actor, payload.role)
            new_role_row = await self.repository.get_role_by_code(new_role.value)
            if new_role_row is None:
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Perfil nao encontrado.")
            user_row.role_id = new_role_row.id
            role_row = new_role_row

        if payload.full_name is not None:
            user_row.full_name = payload.full_name.strip()
        if payload.is_active is not None:
            user_row.is_active = payload.is_active
        if payload.password is not None:
            user_row.password_hash = hash_password(payload.password)
            user_row.must_change_password = True

        await self.session.flush()
        await self.session.refresh(user_row)
        return _user_response(user_row, role_row)

    async def delete_user(self, actor: User, user_id: str) -> dict:
        if actor.id == user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Nao e permitido excluir o proprio usuario.",
            )

        record = await self.repository.get_by_id(user_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario nao encontrado.")
        user_row, role_row = record

        if actor.role != UserRole.DEV_ADMIN_GLOBAL and actor.tenant_id != user_row.tenant_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado ao usuario.")

        target_role = UserRole(role_row.code)
        if actor.role == UserRole.ADMIN_TENANT and target_role == UserRole.ADMIN_TENANT:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrador do tenant nao pode excluir outro administrador.",
            )

        if actor.role == UserRole.ADMIN_TENANT:
            self._assert_can_manage_actor(actor, target_role)

        snapshot = _user_response(user_row, role_row)
        deleted = await self.repository.delete(user_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario nao encontrado.")
        return snapshot

    @staticmethod
    def list_role_definitions(for_actor: User) -> list[dict]:
        if for_actor.role == UserRole.DEV_ADMIN_GLOBAL:
            codes = [UserRole.DEV_ADMIN_GLOBAL, UserRole.ADMIN_TENANT, *TENANT_ASSIGNABLE_ROLES]
        else:
            codes = list(TENANT_ASSIGNABLE_ROLES)

        labels = {
            UserRole.DEV_ADMIN_GLOBAL: "Administrador Global",
            UserRole.ADMIN_TENANT: "Administrador",
            UserRole.DIRETORIA: "Diretoria",
            UserRole.GERENCIA: "Gerência",
            UserRole.OPERACIONAL: "Operacional",
        }
        return [
            {
                "code": role.value,
                "name": labels[role],
                "permissions": sorted(ROLE_PERMISSIONS.get(role, set())),
            }
            for role in codes
        ]
