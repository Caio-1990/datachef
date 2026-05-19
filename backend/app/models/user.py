from enum import StrEnum

from pydantic import BaseModel, EmailStr


class UserRole(StrEnum):
    DEV_ADMIN_GLOBAL = "dev_admin_global"
    ADMIN_TENANT = "admin_tenant"
    DIRETORIA = "diretoria"
    GERENCIA = "gerencia"
    OPERACIONAL = "operacional"


class User(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    tenant_id: str
    role: UserRole
    role_id: int | None = None
    is_active: bool = True
    must_change_password: bool = False
