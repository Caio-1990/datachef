"""Constantes da integração Saipos."""

SAIPOS_LABEL_JWT = "Saipos JWT"
SAIPOS_DEFAULT_BASE_URL = "https://data.saipos.io/v1"


def normalize_saipos_jwt(token: str) -> str:
    """Remove espaços, quebras de linha e prefixo ``Bearer `` comum em colagens."""
    t = (token or "").replace("\r", "").replace("\n", "").strip()
    if t.lower().startswith("bearer "):
        t = t[7:].strip()
    return t
