from datetime import datetime

from pydantic import AliasChoices, BaseModel, EmailStr, Field


class TenantCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9-]+$")
    admin_email: EmailStr
    admin_password: str = Field(min_length=8, max_length=128)
    admin_name: str = Field(
        min_length=2,
        max_length=150,
        validation_alias=AliasChoices("admin_name", "admin_full_name"),
    )


class TenantResponse(BaseModel):
    id: str
    name: str
    slug: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TenantListResponse(BaseModel):
    tenants: list[TenantResponse]


class TenantProvisionResponse(BaseModel):
    tenant: TenantResponse
    admin_user_id: str
    admin_email: EmailStr
