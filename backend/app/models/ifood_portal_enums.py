"""Tipos e status de importação iFood Portal (Story 3.1)."""

from enum import StrEnum


class IfoodPortalImportType(StrEnum):
    ORDERS = "orders"
    FINANCIAL_RECONCILIATION = "financial_reconciliation"
    CANCELLATIONS = "cancellations"


class IfoodPortalImportStatus(StrEnum):
    PENDING = "pending"
    UPLOADED = "uploaded"
    VALIDATING = "validating"
    AWAITING_STORE_MAPPING = "awaiting_store_mapping"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


class IfoodPortalImportErrorSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class IfoodPortalStoreMappingStatus(StrEnum):
    """Status do vínculo loja externa → store interna (Story 3.3)."""

    MAPPED = "mapped"
    UNMAPPED = "unmapped"
    INACTIVE_MAPPING = "inactive_mapping"
    AMBIGUOUS = "ambiguous"  # reservado; constraint atual torna improvável


class IfoodPortalStorageStatus(StrEnum):
    """Estado do arquivo físico no upload root (Story 3.7). Sem path na API."""

    AVAILABLE = "available"
    MISSING = "missing"
    DELETED = "deleted"
    DELETE_FAILED = "delete_failed"


# Transições permitidas (service). Destino `failed` / `cancelled` documentados à parte.
ALLOWED_STATUS_TRANSITIONS: dict[IfoodPortalImportStatus, frozenset[IfoodPortalImportStatus]] = {
    IfoodPortalImportStatus.PENDING: frozenset(
        {
            IfoodPortalImportStatus.UPLOADED,
            IfoodPortalImportStatus.FAILED,
            IfoodPortalImportStatus.CANCELLED,
        }
    ),
    IfoodPortalImportStatus.UPLOADED: frozenset(
        {
            IfoodPortalImportStatus.VALIDATING,
            IfoodPortalImportStatus.FAILED,
            IfoodPortalImportStatus.CANCELLED,
        }
    ),
    IfoodPortalImportStatus.VALIDATING: frozenset(
        {
            IfoodPortalImportStatus.AWAITING_STORE_MAPPING,
            IfoodPortalImportStatus.PROCESSING,
            IfoodPortalImportStatus.FAILED,
            IfoodPortalImportStatus.CANCELLED,
        }
    ),
    IfoodPortalImportStatus.AWAITING_STORE_MAPPING: frozenset(
        {
            IfoodPortalImportStatus.PROCESSING,
            IfoodPortalImportStatus.FAILED,
            IfoodPortalImportStatus.CANCELLED,
        }
    ),
    IfoodPortalImportStatus.PROCESSING: frozenset(
        {
            IfoodPortalImportStatus.COMPLETED,
            IfoodPortalImportStatus.COMPLETED_WITH_ERRORS,
            IfoodPortalImportStatus.FAILED,
            IfoodPortalImportStatus.CANCELLED,
        }
    ),
    # Terminais: sem saída
    IfoodPortalImportStatus.COMPLETED: frozenset(),
    IfoodPortalImportStatus.COMPLETED_WITH_ERRORS: frozenset(),
    IfoodPortalImportStatus.FAILED: frozenset(),
    IfoodPortalImportStatus.CANCELLED: frozenset(),
}

TERMINAL_STATUSES: frozenset[IfoodPortalImportStatus] = frozenset(
    {
        IfoodPortalImportStatus.COMPLETED,
        IfoodPortalImportStatus.COMPLETED_WITH_ERRORS,
        IfoodPortalImportStatus.FAILED,
        IfoodPortalImportStatus.CANCELLED,
    }
)

# Status em que um mesmo SHA-256 bloqueia novo upload (Story 3.2).
# pending / failed / cancelled NÃO bloqueiam.
HASH_DEDUPE_STATUSES: frozenset[IfoodPortalImportStatus] = frozenset(
    {
        IfoodPortalImportStatus.UPLOADED,
        IfoodPortalImportStatus.VALIDATING,
        IfoodPortalImportStatus.AWAITING_STORE_MAPPING,
        IfoodPortalImportStatus.PROCESSING,
        IfoodPortalImportStatus.COMPLETED,
        IfoodPortalImportStatus.COMPLETED_WITH_ERRORS,
    }
)

# Alias legado (Story 3.1 docs) — preferir HASH_DEDUPE_STATUSES.
ACTIVE_OR_SUCCESS_STATUSES_FOR_HASH = HASH_DEDUPE_STATUSES
