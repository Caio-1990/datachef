/** Tipos analytics cancelamentos iFood Portal (Story 6.2). */

export const IFOOD_CANCELLATIONS_DISCLAIMER =
  "O valor cancelado não representa necessariamente a perda financeira líquida. Ressarcimentos, retenções, ajustes e reembolsos devem ser analisados na conciliação financeira.";

export interface IfoodPortalCancellationQueryParams {
  ordered_from?: string | null;
  ordered_to?: string | null;
  store_id?: string | null;
  cancellation_type?: string | null;
  match_method?: string | null;
  is_contestable?: boolean | null;
  contest_status?: string | null;
  reason?: string | null;
  origin?: string | null;
  limit?: number;
  offset?: number;
}

export interface IfoodPortalCancellationSummary {
  has_data: boolean;
  period_dimension: string;
  ordered_from: string | null;
  ordered_to: string | null;
  store_id: string | null;
  disclaimer: string;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  estimated_distinct_unresolved_keys: number;
  cancelled_value_total: string | number;
  average_value_per_occurrence: string | number | null;
  total_cancellations: number;
  partial_cancellations: number;
  unknown_type_cancellations: number;
  total_orders: number;
  cancellation_rate_percent: string | number | null;
  exact_count: number;
  time_window_count: number;
  unresolved_count: number;
  linked_count: number;
  linked_percent: string | number | null;
  contestable_count: number;
  non_contestable_count: number;
  contestability_unknown_count: number;
  contestable_percent: string | number | null;
  due_soon_count: number;
  expired_count: number;
  distinct_reasons_count: number;
  stores_with_cancellations: number;
  notes?: string;
}

export interface IfoodPortalCancellationTrendPoint {
  period_start: string;
  period_label: string;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  cancelled_value_total: string | number;
  total_orders: number;
  cancellation_rate_percent: string | number | null;
  total_cancellations: number;
  partial_cancellations: number;
  contestable_count: number;
  unresolved_count: number;
}

export interface IfoodPortalCancellationTrend {
  has_data: boolean;
  granularity: string;
  points: IfoodPortalCancellationTrendPoint[];
  disclaimer: string;
}

export interface IfoodPortalCancellationReasonItem {
  reason: string;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  cancelled_value_total: string | number;
  percent_of_occurrences: string | number | null;
  percent_of_value: string | number | null;
  total_cancellations: number;
  partial_cancellations: number;
  contestable_count: number;
  unresolved_count: number;
}

export interface IfoodPortalCancellationReasons {
  has_data: boolean;
  items: IfoodPortalCancellationReasonItem[];
  disclaimer: string;
}

export interface IfoodPortalCancellationOriginItem {
  origin: string;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  cancelled_value_total: string | number;
  percent_of_occurrences: string | number | null;
  contestable_count: number;
}

export interface IfoodPortalCancellationOrigins {
  has_data: boolean;
  available: boolean;
  items: IfoodPortalCancellationOriginItem[];
  disclaimer: string;
  notes?: string;
}

export interface IfoodPortalCancellationMatchingGroup {
  match_method: string;
  label: string;
  occurrences_count: number;
  percent_of_occurrences: string | number | null;
  cancelled_value_total: string | number;
  distinct_linked_affected_orders: number;
}

export interface IfoodPortalCancellationMatching {
  has_data: boolean;
  groups: IfoodPortalCancellationMatchingGroup[];
  linked_count: number;
  unresolved_count: number;
  disclaimer: string;
}

export interface IfoodPortalCancellationContestability {
  has_data: boolean;
  contestable_count: number;
  non_contestable_count: number;
  unknown_count: number;
  contestable_value: string | number;
  non_contestable_value: string | number;
  unknown_value: string | number;
  due_soon_count: number;
  expired_count: number;
  future_count: number;
  no_deadline_count: number;
  due_soon_days: number;
  by_contest_status: Array<{
    contest_status: string | null;
    occurrences_count: number;
    cancelled_value_total: string | number;
  }>;
  disclaimer: string;
}

export interface IfoodPortalCancellationStoreItem {
  store_id: string;
  store_name: string | null;
  store_is_active: boolean | null;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  total_orders: number;
  cancellation_rate_percent: string | number | null;
  cancelled_value_total: string | number;
  average_value: string | number | null;
  contestable_count: number;
  unresolved_count: number;
}

export interface IfoodPortalCancellationByStore {
  has_data: boolean;
  items: IfoodPortalCancellationStoreItem[];
  disclaimer: string;
}

export interface IfoodPortalCancellationEntry {
  id: string;
  ordered_at: string;
  cancelled_at: string | null;
  store_id: string;
  store_name: string | null;
  ifood_order_short_id: string;
  ifood_order_uuid: string | null;
  cancellation_type: string;
  order_status: string;
  cancellation_reason: string;
  cancellation_origin: string | null;
  cancelled_value: string | number;
  match_method: string;
  match_method_label: string;
  match_time_difference_seconds: number | null;
  is_contestable: boolean | null;
  contest_deadline: string | null;
  contest_deadline_bucket: string | null;
  contest_status: string | null;
  import_id: string;
}

export interface IfoodPortalCancellationEntriesPage {
  entries: IfoodPortalCancellationEntry[];
  total: number;
  limit: number;
  offset: number;
  has_data: boolean;
  disclaimer: string;
}
