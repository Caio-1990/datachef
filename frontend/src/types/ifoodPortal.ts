/** Tipos do módulo iFood Portal — importações (Story 3.6). Sem `any`. */

export type IfoodPortalImportType =
  | "orders"
  | "financial_reconciliation"
  | "cancellations";

export type IfoodPortalImportStatus =
  | "pending"
  | "uploaded"
  | "validating"
  | "awaiting_store_mapping"
  | "processing"
  | "completed"
  | "completed_with_errors"
  | "failed"
  | "cancelled";

export type IfoodPortalErrorSeverity = "error" | "warning" | "info" | string;

export type IfoodPortalStoreMappingStatus =
  | "mapped"
  | "unmapped"
  | "inactive_mapping"
  | "ambiguous"
  | string;

export interface IfoodPortalImportCounters {
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  rejected_rows: number;
  detected_store_count: number;
}

export interface IfoodPortalImportListItem {
  id: string;
  import_type: IfoodPortalImportType | string;
  status: IfoodPortalImportStatus | string;
  original_filename: string | null;
  file_sha256: string | null;
  created_at: string;
  completed_at: string | null;
  period_start: string | null;
  period_end: string | null;
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  rejected_rows: number;
  detected_store_count: number;
  uploaded_by_user_id: string | null;
}

export interface IfoodPortalImportListResponse {
  imports: IfoodPortalImportListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface IfoodPortalImportDetail {
  id: string;
  tenant_id: string;
  uploaded_by_user_id: string | null;
  import_type: IfoodPortalImportType | string;
  status: IfoodPortalImportStatus | string;
  original_filename: string | null;
  file_sha256: string | null;
  file_size_bytes: number | null;
  layout_version: string | null;
  period_start: string | null;
  period_end: string | null;
  started_at: string | null;
  completed_at: string | null;
  counters: IfoodPortalImportCounters;
  error_code: string | null;
  error_message: string | null;
  parser_version: string | null;
  run_id: string | null;
  locked_at: string | null;
  attempt_count: number;
  last_attempt_at: string | null;
  job_active: boolean;
  storage_status: string | null;
  retention_until: string | null;
  file_deleted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface IfoodPortalImportSummaryResponse {
  by_status: Record<string, number>;
  notes?: string;
}

export interface IfoodPortalImportErrorItem {
  id: string;
  import_id: string;
  source_row_number: number | null;
  severity: IfoodPortalErrorSeverity;
  error_code: string;
  field_name: string | null;
  message: string;
  raw_value_preview: string | null;
  created_at: string;
}

export interface IfoodPortalImportErrorListResponse {
  errors: IfoodPortalImportErrorItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface IfoodPortalDetectedStoreItem {
  id: string;
  external_store_id: string;
  external_store_name: string | null;
  store_id: string | null;
  store_name: string | null;
  store_is_active: boolean | null;
  mapping_status: IfoodPortalStoreMappingStatus;
  matched_external_identifier_id: string | null;
  provider: string | null;
  is_mapping_active: boolean | null;
  source_row_count: number;
  allowed_actions: string[];
}

export interface IfoodPortalImportStoresResponse {
  import_id: string;
  status: IfoodPortalImportStatus | string;
  stores: IfoodPortalDetectedStoreItem[];
  total: number;
  pending_count: number;
  pending_detected_store_ids: string[];
  can_continue: boolean;
}

export interface IfoodPortalImportUploadResponse {
  id: string;
  import_type: IfoodPortalImportType | string;
  status: IfoodPortalImportStatus | string;
  original_filename: string | null;
  file_size_bytes: number | null;
  file_sha256: string | null;
  created_at: string;
  orchestration_scheduled: boolean;
  run_id: string | null;
  message: string | null;
}

export interface IfoodPortalMapStoreRequest {
  store_id: string;
  reactivate_existing?: boolean;
  external_name?: string | null;
}

export interface IfoodPortalMapStoreResponse {
  import_id: string;
  import_status: IfoodPortalImportStatus | string;
  identifier_action: string;
  store: IfoodPortalDetectedStoreItem;
  pending_count: number;
  notes: string | null;
}

export interface IfoodPortalUnmapStoreResponse {
  import_id: string;
  import_status: IfoodPortalImportStatus | string;
  store: IfoodPortalDetectedStoreItem;
  pending_count: number;
  notes: string | null;
}

export interface IfoodPortalStartResponse {
  id: string;
  status: IfoodPortalImportStatus | string;
  run_id: string | null;
  import_type: IfoodPortalImportType | string | null;
  attempt_count: number;
  job_active: boolean;
  message: string | null;
}

export interface IfoodPortalContinueResponse {
  id: string;
  status: IfoodPortalImportStatus | string;
  detected_store_count: number;
  layout_version: string | null;
  period_start: string | null;
  period_end: string | null;
  pending_detected_store_ids: string[];
  notes: string | null;
  orchestration_scheduled: boolean;
  run_id: string | null;
}

export interface StoreListItem {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  timezone: string;
}

export interface StoreListResponse {
  stores: StoreListItem[];
}

export interface IfoodPortalImportListParams {
  import_type?: string | null;
  status?: string | null;
  created_from?: string | null;
  created_to?: string | null;
  limit?: number;
  offset?: number;
}

/** Espelha settings.ifood_portal_max_upload_bytes (default 50 MiB). */
export const IFOOD_PORTAL_MAX_UPLOAD_BYTES = 50 * 1024 * 1024;

export const IFOOD_PORTAL_ACTIVE_POLL_STATUSES: ReadonlySet<string> = new Set([
  "pending",
  "uploaded",
  "validating",
  "processing",
]);

export const IFOOD_PORTAL_STOP_POLL_STATUSES: ReadonlySet<string> = new Set([
  "awaiting_store_mapping",
  "completed",
  "completed_with_errors",
  "failed",
  "cancelled",
]);
