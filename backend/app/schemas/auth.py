from pydantic import BaseModel, EmailStr

from app.models.user import User, UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"

class AuthUserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    tenant_id: str
    role: UserRole

    @classmethod
    def from_user(cls, user: User) -> "AuthUserResponse":
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            tenant_id=user.tenant_id,
            role=user.role,
        )
