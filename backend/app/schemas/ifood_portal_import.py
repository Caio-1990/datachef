"""Schemas de resposta — importações iFood Portal (Story 3.1). Sem upload."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.ifood_portal_enums import IfoodPortalImportStatus, IfoodPortalImportType


class IfoodPortalImportCounters(BaseModel):
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    detected_store_count: int = 0


class IfoodPortalImportListItem(BaseModel):
    """Item de listagem — Story 3.6: campos extras para a tabela da UI (já persistidos)."""

    id: str
    import_type: IfoodPortalImportType | str
    status: IfoodPortalImportStatus | str
    original_filename: str | None = None
    file_sha256: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    period_start: date | None = None
    period_end: date | None = None
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    detected_store_count: int = 0
    uploaded_by_user_id: str | None = None


class IfoodPortalImportDetail(BaseModel):
    id: str
    tenant_id: str
    uploaded_by_user_id: str | None = None
    import_type: IfoodPortalImportType | str
    status: IfoodPortalImportStatus | str
    original_filename: str | None = None
    file_sha256: str | None = None
    file_size_bytes: int | None = None
    layout_version: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    counters: IfoodPortalImportCounters
    error_code: str | None = None
    error_message: str | None = None
    parser_version: str | None = None
    run_id: str | None = None
    locked_at: datetime | None = None
    attempt_count: int = 0
    last_attempt_at: datetime | None = None
    job_active: bool = False
    storage_status: str | None = None
    retention_until: datetime | None = None
    file_deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IfoodPortalImportListResponse(BaseModel):
    imports: list[IfoodPortalImportListItem]
    total: int
    limit: int
    offset: int


class IfoodPortalImportErrorItem(BaseModel):
    id: str
    import_id: str
    source_row_number: int | None = None
    severity: str
    error_code: str
    field_name: str | None = None
    message: str
    raw_value_preview: str | None = None
    created_at: datetime


class IfoodPortalImportErrorListResponse(BaseModel):
    errors: list[IfoodPortalImportErrorItem]
    total: int
    limit: int
    offset: int


class IfoodPortalImportSummaryResponse(BaseModel):
    by_status: dict[str, int] = Field(default_factory=dict)
    notes: str = (
        "Contagens por status no tenant autenticado. "
        "UI Story 3.6 consome este endpoint para cards de resumo."
    )


class IfoodPortalImportUploadResponse(BaseModel):
    id: str
    import_type: IfoodPortalImportType | str
    status: IfoodPortalImportStatus | str
    original_filename: str | None = None
    file_size_bytes: int | None = None
    file_sha256: str | None = None
    created_at: datetime
    orchestration_scheduled: bool = False
    run_id: str | None = None
    message: str | None = None


class IfoodPortalStartResponse(BaseModel):
    id: str
    status: IfoodPortalImportStatus | str
    run_id: str | None = None
    import_type: IfoodPortalImportType | str | None = None
    attempt_count: int = 0
    job_active: bool = False
    message: str | None = None


class IfoodPortalDetectedStoreItem(BaseModel):
    id: str
    external_store_id: str
    external_store_name: str | None = None
    store_id: str | None = None
    store_name: str | None = None
    store_is_active: bool | None = None
    mapping_status: str
    matched_external_identifier_id: str | None = None
    provider: str | None = None
    is_mapping_active: bool | None = None
    source_row_count: int = 0
    allowed_actions: list[str] = Field(default_factory=list)


class IfoodPortalImportValidateResponse(BaseModel):
    id: str
    import_type: IfoodPortalImportType | str
    status: IfoodPortalImportStatus | str
    layout_version: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    detected_store_count: int = 0
    error_code: str | None = None
    error_message: str | None = None
    matched_sheet: str | None = None
    stores: list[IfoodPortalDetectedStoreItem] = Field(default_factory=list)
    notes: str | None = None


class IfoodPortalImportStoresResponse(BaseModel):
    import_id: str
    status: IfoodPortalImportStatus | str
    stores: list[IfoodPortalDetectedStoreItem]
    total: int
    pending_count: int = 0
    pending_detected_store_ids: list[str] = Field(default_factory=list)
    can_continue: bool = False


class IfoodPortalMapStoreRequest(BaseModel):
    """Payload restrito — não aceita tenant_id, provider, external_store_id, import_id."""

    model_config = ConfigDict(extra="forbid")

    store_id: str = Field(..., min_length=1, max_length=36)
    reactivate_existing: bool = False
    external_name: str | None = Field(default=None, max_length=200)


class IfoodPortalMapStoreResponse(BaseModel):
    import_id: str
    import_status: IfoodPortalImportStatus | str
    identifier_action: str
    store: IfoodPortalDetectedStoreItem
    pending_count: int = 0
    notes: str | None = None


class IfoodPortalUnmapStoreResponse(BaseModel):
    import_id: str
    import_status: IfoodPortalImportStatus | str
    store: IfoodPortalDetectedStoreItem
    pending_count: int = 0
    notes: str | None = None


class IfoodPortalContinueResponse(BaseModel):
    id: str
    status: IfoodPortalImportStatus | str
    detected_store_count: int = 0
    layout_version: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    pending_detected_store_ids: list[str] = Field(default_factory=list)
    notes: str | None = None
    orchestration_scheduled: bool = False
    run_id: str | None = None


class IfoodPortalProcessOrdersResponse(BaseModel):
    id: str
    status: IfoodPortalImportStatus | str
    layout_version: str | None = None
    parser_version: str | None = None
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    inserted: int = 0
    updated: int = 0
    error_code: str | None = None
    error_message: str | None = None
    notes: str | None = None


class IfoodPortalProcessFinancialResponse(BaseModel):
    id: str
    status: IfoodPortalImportStatus | str
    layout_version: str | None = None
    parser_version: str | None = None
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    inserted: int = 0
    linked_orders: int = 0
    order_not_found: int = 0
    no_order_reference: int = 0
    error_code: str | None = None
    error_message: str | None = None
    notes: str | None = None


class IfoodPortalProcessCancellationsResponse(BaseModel):
    id: str
    status: IfoodPortalImportStatus | str
    layout_version: str | None = None
    parser_version: str | None = None
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    rejected_rows: int = 0
    inserted: int = 0
    matched_exact: int = 0
    matched_time_window: int = 0
    unresolved: int = 0
    error_code: str | None = None
    error_message: str | None = None
    notes: str | None = None
