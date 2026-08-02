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
        "Fundacao do modulo. data_available=false e temporario: no futuro sera derivado "
        "de importacoes reais (ifood_portal_imports) ou disponibilidade por modulo/periodo. "
        "Nao usar valores simulados. Filtro de loja futuro: GET /api/stores. "
        "Leitura de importacoes: GET /api/ifood-portal/imports."
    )


class IfoodPortalHealthResponse(BaseModel):
    status: str = "ok"
    module: str = "ifood-portal"
    imports_enabled: bool = False
