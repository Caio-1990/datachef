from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.order_enums import CanonicalOrderStatus


class OrderStatusHistoryORM(Base):
    __tablename__ = "order_status_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    from_status: Mapped[CanonicalOrderStatus | None] = mapped_column(
        Enum(
            CanonicalOrderStatus,
            name="canonical_order_status_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
        ),
        nullable=True,
    )
    to_status: Mapped[CanonicalOrderStatus] = mapped_column(
        Enum(
            CanonicalOrderStatus,
            name="canonical_order_status_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
        ),
        nullable=False,
    )
    changed_at = mapped_column(DateTime(timezone=True), nullable=False)
    source_event = mapped_column(JSONB, nullable=True)
