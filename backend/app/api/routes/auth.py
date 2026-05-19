import logging

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.core.rate_limit import limiter
from app.core.security import decode_token
from app.core.settings import Settings, get_settings
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.auth import AuthUserResponse, ChangePasswordRequest, LoginRequest, TokenResponse
from app.services.audit_service import AuditService
from app.services.auth_service import (
    authenticate_user_with_audit,
    change_password,
    get_user_by_id,
    issue_tokens,
    logout_refresh_token,
    refresh_access_token,
)
from app.services.login_lockout_service import login_lockout_service

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

REFRESH_COOKIE_PATH = "/api/auth/refresh"


def _refresh_cookie_base_kwargs(request: Request, settings: Settings) -> dict:
    """
    Opcoes compartilhadas para set_cookie / delete_cookie do refresh token.
    
    Secure = True em produção (qualquer domínio público)
    Secure = False apenas em localhost (desenvolvimento local)
    """
    # Detecta se é ambiente local (localhost ou 127.0.0.1)
    is_local = request.url.hostname in ("localhost", "127.0.0.1")
    
    kwargs: dict = {
        "key": "refresh_token",
        "httponly": True,
        "secure": not is_local,  # True em produção, False em localhost
        "samesite": "strict",
        "path": REFRESH_COOKIE_PATH,
    }
    
    domain = (settings.refresh_token_cookie_domain or "").strip()
    if domain:
        kwargs["domain"] = domain
    
    return kwargs


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    login_lockout_service.check_lockout(payload.email)

    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    try:
        user = await authenticate_user_with_audit(
            session,
            email=payload.email,
            password=payload.password,
            ip_address=ip,
            user_agent=user_agent,
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            login_lockout_service.record_failed_login(payload.email)
        raise

    login_lockout_service.clear_attempts(payload.email)

    access_token, refresh_token = issue_tokens(user)
    settings = get_settings()
    
    cookie_kwargs = {
        **_refresh_cookie_base_kwargs(request, settings),
        "value": refresh_token,
        "max_age": settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
    }
    response.set_cookie(**cookie_kwargs)
    
    response_data: dict[str, str | bool] = {
        "access_token": access_token,
        "token_type": "bearer",
        "must_change_password": user.must_change_password,
    }
    if settings.environment == "development":
        response_data["refresh_token"] = refresh_token

    return TokenResponse(**response_data)


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("10/minute")
async def refresh(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    if not refresh_token:
        try:
            payload = await request.json()
        except Exception:
            payload = None
        if isinstance(payload, dict):
            token_from_body = payload.get("refresh_token")
            if isinstance(token_from_body, str) and token_from_body.strip():
                refresh_token = token_from_body
    
    if not refresh_token:
        # Sessao inexistente/expirada: nao tratar como erro de servidor para evitar ruido no frontend.
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    
    audit_service = AuditService(session)
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    
    refresh_payload = decode_token(refresh_token)
    
    try:
        access_token = await refresh_access_token(session, refresh_token)
    except Exception:
        try:
            await audit_service.log_event(
                tenant_id=refresh_payload.get("tenant_id"),
                user_id=refresh_payload.get("sub"),
                action="auth.refresh",
                resource="auth",
                resource_id=refresh_payload.get("sub"),
                ip_address=ip,
                user_agent=user_agent,
                result="failure",
                detail={"jti": refresh_payload.get("jti")},
            )
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("Falha ao registrar auditoria de refresh com erro")
        raise

    must_change_password = False
    user_sub = refresh_payload.get("sub")
    if isinstance(user_sub, str):
        try:
            user = await get_user_by_id(session, user_sub)
            must_change_password = user.must_change_password
        except Exception:
            logger.exception("Falha ao carregar usuario no refresh: %s", user_sub)

    try:
        await audit_service.log_event(
            tenant_id=refresh_payload.get("tenant_id"),
            user_id=refresh_payload.get("sub"),
            action="auth.refresh",
            resource="auth",
            resource_id=refresh_payload.get("sub"),
            ip_address=ip,
            user_agent=user_agent,
            result="success",
            detail={"jti": refresh_payload.get("jti")},
        )
        await session.commit()
    except Exception:
        await session.rollback()
        logger.exception("Falha ao registrar auditoria de refresh com sucesso")

    return TokenResponse(access_token=access_token, must_change_password=must_change_password)


@router.post("/change-password", response_model=AuthUserResponse)
@limiter.limit("10/minute")
async def change_password_endpoint(
    request: Request,
    response: Response,
    payload: ChangePasswordRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> AuthUserResponse:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        user = await change_password(
            session,
            user_id=current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
            ip_address=ip,
            user_agent=user_agent,
        )
        return AuthUserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role,
            must_change_password=user.must_change_password,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Falha ao trocar senha do usuario %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro interno ao trocar senha. Tente fazer login novamente.",
        ) from exc


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(default=None),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    audit_service = AuditService(session)
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    
    if refresh_token:
        token_payload = await logout_refresh_token(
            session,
            refresh_token=refresh_token,
            revoked_by=current_user.id,
        )
        await audit_service.log_event(
            tenant_id=token_payload.get("tenant_id"),
            user_id=current_user.id,
            action="auth.logout",
            resource="auth",
            resource_id=current_user.id,
            ip_address=ip,
            user_agent=user_agent,
            result="success",
            detail={"jti": token_payload.get("jti")},
        )
        await session.commit()
    
    settings = get_settings()
    response.delete_cookie(**_refresh_cookie_base_kwargs(request, settings))
    
    return {"message": "Logout realizado com sucesso."}


@router.get("/me", response_model=AuthUserResponse)
def me(current_user: User = Depends(get_current_user)) -> AuthUserResponse:
    return AuthUserResponse.from_user(current_user)