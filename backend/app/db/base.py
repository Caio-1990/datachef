from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Importa models para registrar metadata no Base.metadata
from app.models import audit_log  # noqa: E402,F401
from app.models import connector  # noqa: E402,F401
from app.models import delivery  # noqa: E402,F401
from app.models import integration_credential  # noqa: E402,F401
from app.models import integration_sync_log  # noqa: E402,F401
from app.models import order  # noqa: E402,F401
from app.models import order_item  # noqa: E402,F401
from app.models import order_status_history  # noqa: E402,F401
from app.models import revoked_token  # noqa: E402,F401
from app.models import tenant  # noqa: E402,F401
from app.models import tenant_connector  # noqa: E402,F401
from app.models import user_account  # noqa: E402,F401
from app.models import user_role  # noqa: E402,F401
