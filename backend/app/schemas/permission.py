from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole


class MyPermissionsResponse(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    role: UserRole
    role_id: int
    allowed_pages: list[str]
    allowed_routes: list[str]
