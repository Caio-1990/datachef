from app.models.order_enums import CanonicalOrderStatus

IFOOD_STATUS_MAP: dict[str, CanonicalOrderStatus] = {
    "PLACED": CanonicalOrderStatus.PENDING,
    "CONFIRMED": CanonicalOrderStatus.CONFIRMED,
    "STARTED": CanonicalOrderStatus.PREPARING,
    "PREPARATION_STARTED": CanonicalOrderStatus.PREPARING,
    "READY_TO_PICKUP": CanonicalOrderStatus.PREPARING,
    "PICKED_UP": CanonicalOrderStatus.DISPATCHED,
    "DISPATCHED": CanonicalOrderStatus.DISPATCHED,
    "ON_ROUTE": CanonicalOrderStatus.DISPATCHED,
    "CONCLUDED": CanonicalOrderStatus.DELIVERED,
    "DELIVERED": CanonicalOrderStatus.DELIVERED,
    "CANCELLED": CanonicalOrderStatus.CANCELLED,
    "CANCELLATION_REQUESTED": CanonicalOrderStatus.CANCELLED,
}


def map_ifood_status_to_canonical(raw_status: str | None) -> CanonicalOrderStatus:
    if raw_status is None:
        return CanonicalOrderStatus.PENDING
    return IFOOD_STATUS_MAP.get(raw_status.strip().upper(), CanonicalOrderStatus.PENDING)
