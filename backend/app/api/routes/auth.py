from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user
from app.core.rate_limit import limiter
from app.core.security import decode_token
from app.core.settings import Settings, get_settings
from app.db.session import get_db_session
from app.models.user import User
from app.schemas.auth import AuthUserResponse, LoginRequest, TokenResponse
from app.services.audit_service import AuditService
from app.services.auth_service import (
    authenticate_user_with_audit,
    issue_tokens,
    logout_refresh_token,
    refresh_access_token,
)
from app.services.login_lockout_service import login_lockout_service

router = APIRouter(prefix="/auth", tags=["auth"])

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
    
    response_data: dict[str, str] = {"access_token": access_token, "token_type": "bearer"}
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
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token ausente.")
    
    audit_service = AuditService(session)
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    
    refresh_payload = decode_token(refresh_token)
    
    try:
        access_token = await refresh_access_token(session, refresh_token)
    except Exception:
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
        raise
    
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
    
    return TokenResponse(access_token=access_token)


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