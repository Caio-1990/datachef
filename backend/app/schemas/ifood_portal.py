"""Schemas — fundação iFood Portal (Épico 2). Sem payloads analíticos inventados."""

from pydantic import BaseModel, Field


class IfoodPortalModuleItem(BaseModel):
    id: str
    title: str
    path: str
    description: str
    data_available: bool = Field(
        default=False,
        description="Sempre false até existir importação real; não retorna métricas.",
    )


class IfoodPortalModulesResponse(BaseModel):
    modules: list[IfoodPortalModuleItem]
    notes: str = (
        "Fundacao do modulo. Dados analiticos e upload serao adicionados em epicos posteriores. "
        "Filtro de loja futuro: GET /api/stores."
    )


class IfoodPortalHealthResponse(BaseModel):
    status: str = "ok"
    module: str = "ifood-portal"
    imports_enabled: bool = False
