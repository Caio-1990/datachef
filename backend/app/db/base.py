from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Importa models para registrar metadata no Base.metadata (side-effect imports).
from app.models import (  # noqa: E402, F401, I001
    audit_log,
    connector,
    delivery,
    integration_credential,
    integration_sync_log,
    order,
    order_item,
    order_status_history,
    revoked_token,
    store,
    store_external_identifier,
    ifood_portal_import,
    ifood_portal_import_store,
    ifood_portal_order,
    ifood_portal_financial_entry,
    ifood_portal_cancellation,
    tenant,
    tenant_connector,
    user_account,
    user_role,
)
