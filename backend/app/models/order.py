from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.order_enums import CanonicalOrderStatus, OrderSource


class OrderORM(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(100), nullable=False)
    source: Mapped[OrderSource] = mapped_column(
        Enum(
            OrderSource,
            name="order_source_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
        ),
        nullable=False,
    )
    status: Mapped[CanonicalOrderStatus] = mapped_column(
        Enum(
            CanonicalOrderStatus,
            name="canonical_order_status_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
        ),
        nullable=False,
    )
    gross_value = mapped_column(Numeric(12, 2), nullable=False, server_default=text("0"))
    commission_value = mapped_column(Numeric(12, 2), nullable=False, server_default=text("0"))
    net_value = mapped_column(Numeric(12, 2), nullable=False, server_default=text("0"))
    platform_discount = mapped_column(Numeric(12, 2), nullable=False, server_default=text("0"))
    store_discount = mapped_column(Numeric(12, 2), nullable=False, server_default=text("0"))
    items = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    table_number = mapped_column(Integer, nullable=True)
    table_notes = mapped_column(Text, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
