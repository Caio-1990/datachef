from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.integration_enums import TenantConnectorStatus


class TenantConnectorORM(Base):
    __tablename__ = "tenant_connectors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    connector_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("connectors.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[TenantConnectorStatus] = mapped_column(
        Enum(
            TenantConnectorStatus,
            name="tenant_connector_status_enum",
            values_callable=lambda enum_class: [item.value for item in enum_class],
            create_type=False,
        ),
        nullable=False,
        server_default=text("'pending'"),
    )
    activated_at = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_at = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_at = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
