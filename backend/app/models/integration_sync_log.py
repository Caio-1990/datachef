from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.order_enums import OrderSource


class IntegrationSyncStatus(StrEnum):
    SUCCESS = "success"
    ERROR = "error"
    RATE_LIMIT = "rate_limit"
    AUTH_ERROR = "auth_error"


class IntegrationSyncLogORM(Base):
    __tablename__ = "integration_sync_log"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False)
    source: Mapped[OrderSource] = mapped_column(
        Enum(
            OrderSource,
            name="order_source_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
            create_type=False,
        ),
        nullable=False,
    )
    status: Mapped[IntegrationSyncStatus] = mapped_column(
        Enum(
            IntegrationSyncStatus,
            name="integration_sync_status_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
        ),
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    orders_processed: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    synced_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
