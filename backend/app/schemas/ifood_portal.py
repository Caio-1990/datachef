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
        "data_available deriva de fatos persistidos do tenant (pedidos, financeiro, "
        "cancelamentos, sinais de entrega/promocao, historico de importacoes). "
        "Nao usar valores simulados. Filtro de loja: GET /api/stores."
    )


class IfoodPortalHealthResponse(BaseModel):
    status: str = "ok"
    module: str = "ifood-portal"
    # Story 9.1: imports estão habilitados no MVP (upload + orquestração in-process).
    imports_enabled: bool = True
    notes: str | None = (
        "Liveness do modulo. Nao substitui checagem de banco/volume. "
        "KNOWN_LIMITATION_BACKGROUND_TASK_DURABILITY: jobs in-process podem se perder em restart."
    )
