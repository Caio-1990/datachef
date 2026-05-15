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

router = APIRouter(prefix="/auth", tags=["auth"])


def _refresh_cookie_secure(request: Request, settings: Settings) -> bool:
    """True em HTTPS (inclui proxy com X-Forwarded-Proto) ou ambiente marcado como producao."""
    env = (settings.environment or settings.app_env or "").lower()
    if env in ("production", "prod"):
        return True
    forwarded = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if forwarded == "https":
        return True
    return request.url.scheme == "https"


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    user = await authenticate_user_with_audit(
        session,
        email=payload.email,
        password=payload.password,
        ip_address=ip,
        user_agent=user_agent,
    )
    access_token, refresh_token = issue_tokens(user)
    settings = get_settings()
    cookie_secure = _refresh_cookie_secure(request, settings)
    cookie_kwargs: dict = {
        "key": "refresh_token",
        "value": refresh_token,
        "httponly": True,
        "secure": cookie_secure,
        "samesite": "lax",
        "max_age": 7 * 24 * 60 * 60,
        "path": "/",
    }
    if (settings.refresh_token_cookie_domain or "").strip():
        cookie_kwargs["domain"] = settings.refresh_token_cookie_domain.strip()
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
    cookie_secure = _refresh_cookie_secure(request, settings)
    del_kwargs: dict = {
        "key": "refresh_token",
        "path": "/",
        "samesite": "lax",
        "httponly": True,
        "secure": cookie_secure,
    }
    if (settings.refresh_token_cookie_domain or "").strip():
        del_kwargs["domain"] = settings.refresh_token_cookie_domain.strip()
    response.delete_cookie(**del_kwargs)
    return {"message": "Logout realizado com sucesso."}


@router.get("/me", response_model=AuthUserResponse)
def me(current_user: User = Depends(get_current_user)) -> AuthUserResponse:
    return AuthUserResponse.from_user(current_user)
