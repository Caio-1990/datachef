"""Integração de leitura/validação de planilhas iFood Portal (Story 3.3+)."""

from app.integrations.ifood_portal.error_codes import IfoodPortalLayoutErrorCode
from app.integrations.ifood_portal.layout_registry import get_layout, list_layouts

__all__ = [
    "IfoodPortalLayoutErrorCode",
    "get_layout",
    "list_layouts",
]
