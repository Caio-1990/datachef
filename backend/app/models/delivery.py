from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DeliveryORM(Base):
    __tablename__ = "deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False)
    foody_uid: Mapped[str] = mapped_column(String(120), nullable=False)
    foody_id: Mapped[str] = mapped_column(String(120), nullable=False)
    origin_source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    origin_external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    origin_order_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("orders.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(60), nullable=False)
    courier_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    courier_phone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    courier_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    delivery_fee = mapped_column(Numeric(10, 2), nullable=False, server_default=text("0"))
    courier_fee = mapped_column(Numeric(10, 2), nullable=False, server_default=text("0"))
    payment_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    customer_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    customer_phone: Mapped[str | None] = mapped_column(String(60), nullable=True)
    delivery_address = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    collection_point = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    raw_payload = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at = mapped_column(DateTime(timezone=True), nullable=False)
    ready_at = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_at = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at = mapped_column(DateTime(timezone=True), nullable=True)
    due_at = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_due_at = mapped_column(DateTime(timezone=True), nullable=True)
    expected_delivery_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    on_time: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    updated_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
