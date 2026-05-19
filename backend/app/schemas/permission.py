from pydantic import BaseModel, Field


class MyPermissionsResponse(BaseModel):
    role: str = Field(description="Codigo do perfil (ex.: gerencia, operacional)")
    role_id: int
    allowed_pages: list[str]
    allowed_routes: list[str]