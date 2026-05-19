import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password import hash_password, verify_password
from app.core.password_policy import validate_password_strength
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.models.user import User, UserRole
from app.repositories.auth_repository import AuthRepository
from app.repositories.token_repository import TokenRepository
from app.services.audit_service import AuditService
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


def _to_domain_user(user_row: object, role_code: str) -> User:
    user = user_row
    try:
        role = UserRole(role_code)
    except ValueError:
        logger.warning("Perfil desconhecido '%s' no usuario %s; usando operacional.", role_code, user.id)
        role = UserRole.OPERACIONAL
    return User(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        tenant_id=user.tenant_id,
        role=role,
        role_id=int(user.role_id) if user.role_id is not None else None,
        is_active=user.is_active,
        must_change_password=bool(getattr(user, "must_change_password", False)),
    )


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User:
    repository = AuthRepository(session)
    record = await repository.get_user_by_email(email)
    if record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais invalidas.")

    user_row, role_row = record
    if not verify_password(password, user_row.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais invalidas.")

    return _to_domain_user(user_row, role_row.code)


async def authenticate_user_with_audit(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    audit_service = AuditService(session)
    try:
        user = await authenticate_user(session, email, password)
        await audit_service.log_event(
            tenant_id=user.tenant_id,
            user_id=user.id,
            action="auth.login",
            resource="auth",
            resource_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            result="success",
            detail={"email": email},
        )
        await session.commit()
        return user
    except Exception:
        await audit_service.log_event(
            tenant_id=None,
            user_id=None,
            action="auth.login",
            resource="auth",
            resource_id=None,
            ip_address=ip_address,
            user_agent=user_agent,
            result="failure",
            detail={"email": email},
        )
        await session.commit()
        raise


def issue_tokens(user: User) -> tuple[str, str]:
    access_token = create_access_token(subject=user.id, tenant_id=user.tenant_id, role=user.role.value)
    refresh_token = create_refresh_token(subject=user.id, tenant_id=user.tenant_id, role=user.role.value)
    return access_token, refresh_token


async def refresh_access_token(session: AsyncSession, refresh_token: str) -> str:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tipo de token invalido para refresh.",
        )
    token_repository = TokenRepository(session)
    refresh_jti = payload.get("jti")
    if not isinstance(refresh_jti, str) or not refresh_jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token sem jti valido.",
        )
    if await token_repository.is_token_revoked(refresh_jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revogado.",
        )
    return create_access_token(subject=payload["sub"], tenant_id=payload["tenant_id"], role=payload["role"])


async def change_password(
    session: AsyncSession,
    *,
    user_id: str,
    current_password: str,
    new_password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> User:
    repository = AuthRepository(session)
    record = await repository.get_user_by_id(user_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario nao encontrado.")

    user_row, role_row = record
    if not verify_password(current_password, user_row.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha atual incorreta.")

    if current_password == new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A nova senha deve ser diferente da senha atual.",
        )

    validate_password_strength(new_password)
    user_row.password_hash = hash_password(new_password)
    user_row.must_change_password = False

    audit_service = AuditService(session)
    await audit_service.log_event(
        tenant_id=user_row.tenant_id,
        user_id=user_row.id,
        action="auth.change_password",
        resource="auth",
        resource_id=user_row.id,
        ip_address=ip_address,
        user_agent=user_agent,
        result="success",
        detail={},
    )
    try:
        await session.flush()
        await session.commit()
    except Exception:
        await session.rollback()
        logger.exception("Falha ao persistir troca de senha para usuario %s", user_id)
        raise

    logger.info("Senha alterada com sucesso para usuario %s", user_id)
    return _to_domain_user(user_row, role_row.code)


async def get_user_by_id(session: AsyncSession, user_id: str) -> User:
    repository = AuthRepository(session)
    record = await repository.get_user_by_id(user_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario nao encontrado.")
    user_row, role_row = record
    return _to_domain_user(user_row, role_row.code)


async def logout_refresh_token(
    session: AsyncSession,
    *,
    refresh_token: str,
    revoked_by: str | None,
) -> dict[str, Any]:
    payload = decode_token(refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tipo de token invalido para logout.",
        )
    refresh_jti = payload.get("jti")
    if not isinstance(refresh_jti, str) or not refresh_jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token sem jti valido.",
        )

    token_repository = TokenRepository(session)
    if await token_repository.is_token_revoked(refresh_jti):
        return payload

    await token_repository.revoke_refresh_token(
        token_jti=refresh_jti,
        tenant_id=payload["tenant_id"],
        revoked_by=revoked_by,
    )
    await session.commit()
    return payload
