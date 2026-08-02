"""Providers de identificadores externos de loja (Story 1.2).

Valores de negócio (unidade), distintos do slug de conector quando necessário
(ex.: Accon em connectors usa ``acco``; aqui usa-se ``accon``).
"""

from enum import StrEnum


class StoreExternalProvider(StrEnum):
    IFOOD = "ifood"
    SAIPOS = "saipos"
    ACCON = "accon"
    FOOD_DELIVERY = "food_delivery"
    GOOMER = "goomer"  # compatibilidade histórica; não implica integração ativa
