from enum import StrEnum


class OrderSource(StrEnum):
    IFOOD = "ifood"
    GOOMER = "goomer"
    FOOD_DELIVERY = "food_delivery"
    ACCON = "accon"
    SAIPOS = "saipos"
    OUTROS = "outros"
    PDV = "pdv"


class CanonicalOrderStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    DISPATCHED = "dispatched"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
