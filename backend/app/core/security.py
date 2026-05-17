from datetime import UTC, datetime, timedelta
from typing import Any
import uuid

import jwt
from fastapi import HTTPException, status
from jwt import InvalidTokenError

from app.core.password import hash_password
from app.core.settings import get_settings

__all__ = [
    "create_access_token",
    "create_refresh_token",
    "decode_token",
    "hash_password",
]


def _encode_token(payload: dict[str, Any], expires_delta: timedelta) -> str:
    settings = get_settings()
    expire_at = datetime.now(UTC) + expires_delta
    to_encode = {"exp": expire_at, **payload}
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(subject: str, tenant_id: str, role: str) -> str:
    settings = get_settings()
    return _encode_token(
        {"sub": subject, "tenant_id": tenant_id, "role": role, "type": "access"},
        timedelta(minutes=settings.jwt_access_token_expire_minutes),
    )


def create_refresh_token(subject: str, tenant_id: str, role: str) -> str:
    settings = get_settings()
    return _encode_token(
        {
            "sub": subject,
            "tenant_id": tenant_id,
            "role": role,
            "type": "refresh",
            "jti": str(uuid.uuid4()),
        },
        timedelta(days=settings.jwt_refresh_token_expire_days),
    )


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalido ou expirado.",
        ) from exc
