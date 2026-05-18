from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

TenantUserRole = Literal[
    "dev_admin_global",
    "admin_tenant",
    "diretoria",
    "gerencia",
    "operacional",
]


class UserResponse(BaseModel):
    id: str
    tenant_id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseModel):
    users: list[UserResponse]


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: TenantUserRole


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: TenantUserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class RoleInfoResponse(BaseModel):
    code: str
    name: str
    permissions: list[str]


class RoleListResponse(BaseModel):
    roles: list[RoleInfoResponse]
