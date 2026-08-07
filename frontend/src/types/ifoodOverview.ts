/** Tipos Visão Geral consolidada iFood Portal (Story 4.3). */

export const IFOOD_OVERVIEW_DISCLAIMER =
  "Os indicadores financeiros são apresentados por competência mensal. Pedidos e cancelamentos são agrupados pelo mês da data do pedido.";

export const IFOOD_OVERVIEW_RATE_NOTE =
  "Taxa analítica = pedidos distintos vinculados cancelados / pedidos totais. Taxa operacional = status cancelado no arquivo de pedidos / total. Não são iguais por definição.";

export interface IfoodPortalOverviewQueryParams {
  month_from: string;
  month_to: string;
  store_id?: string | null;
}

export interface CoverageMeta {
  available_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
}

export interface ComparisonMetric {
  current: string | number | null;
  previous: string | number | null;
  absolute_change: string | number | null;
  percent_change: string | number | null;
  direction: "up" | "down" | "flat" | null;
}

export interface OverviewOperationsBlock {
  available: boolean;
  total_orders: number;
  customer_paid_total: string | number | null;
  ticket_medio: string | number | null;
  cancelled_orders: number;
  cancellation_rate_percent: string | number | null;
  promoted_orders: number;
  avg_prep_time_seconds: string | number | null;
  prep_time_coverage: CoverageMeta | null;
  delay_rate_percent: string | number | null;
  delay_known_orders: number;
  delayed_orders: number;
}

export interface OverviewFinancialBlock {
  available: boolean;
  financial_inflows: string | number | null;
  channel_costs_abs: string | number | null;
  channel_cost_percent: string | number | null;
  net_result: string | number | null;
  store_promotions: string | number | null;
  ifood_subsidies: string | number | null;
  advertising: string | number | null;
  reimbursements: string | number | null;
  unclassified_entries_count: number;
  entries_count: number;
}

export interface OverviewCancellationsBlock {
  available: boolean;
  occurrences_count: number;
  distinct_linked_affected_orders: number;
  cancellation_rate_percent: string | number | null;
  cancelled_value_total: string | number | null;
  contestable_count: number;
  due_soon_count: number;
  expired_count: number;
  unresolved_count: number;
  linked_percent: string | number | null;
}

export interface OverviewAvailabilityBlock {
  has_orders: boolean;
  has_financial: boolean;
  has_cancellations: boolean;
  stores_with_orders: number;
  stores_with_financial: number;
  stores_with_cancellations: number;
  first_ordered_at: string | null;
  last_ordered_at: string | null;
  last_orders_import_at: string | null;
  last_financial_import_at: string | null;
  last_cancellations_import_at: string | null;
  imports_completed_with_errors: number;
}

export interface OverviewDataQualityBlock {
  ticket_coverage: CoverageMeta | null;
  prep_time_coverage: CoverageMeta | null;
  delay_coverage: CoverageMeta | null;
  linked_cancellations_percent: string | number | null;
  unclassified_entries_count: number;
  imports_completed_with_errors: number;
}

export interface OverviewComparisonsBlock {
  orders: ComparisonMetric | null;
  customer_paid_total: ComparisonMetric | null;
  ticket_medio: ComparisonMetric | null;
  net_result: ComparisonMetric | null;
  channel_costs_abs: ComparisonMetric | null;
  operational_cancellation_rate: ComparisonMetric | null;
  analytical_cancellation_rate: ComparisonMetric | null;
  cancelled_value_total: ComparisonMetric | null;
}

export interface IfoodPortalOverviewSummary {
  has_data: boolean;
  month_from: string | null;
  month_to: string | null;
  compare_month_from: string | null;
  compare_month_to: string | null;
  store_id: string | null;
  disclaimer: string;
  operations: OverviewOperationsBlock;
  financial: OverviewFinancialBlock;
  cancellations: OverviewCancellationsBlock;
  availability: OverviewAvailabilityBlock;
  data_quality: OverviewDataQualityBlock;
  comparisons: OverviewComparisonsBlock;
  notes?: string;
}

export interface OverviewTrendPoint {
  month: string;
  label: string;
  orders_count: number;
  customer_paid_total: string | number | null;
  ticket_medio: string | number | null;
  financial_inflows: string | number | null;
  channel_costs_abs: string | number | null;
  net_result: string | number | null;
  distinct_linked_affected_orders: number;
  analytical_cancellation_rate: string | number | null;
  cancelled_value_total: string | number | null;
  has_orders: boolean;
  has_financial: boolean;
  has_cancellations: boolean;
}

export interface IfoodPortalOverviewTrend {
  has_data: boolean;
  granularity: string;
  points: OverviewTrendPoint[];
  disclaimer: string;
}

export interface OverviewStoreItem {
  store_id: string;
  store_name: string | null;
  store_is_active: boolean | null;
  orders_count: number;
  volume_share_percent: string | number | null;
  customer_paid_total: string | number | null;
  ticket_medio: string | number | null;
  net_result: string | number | null;
  channel_costs_abs: string | number | null;
  channel_cost_percent: string | number | null;
  operational_cancellation_rate: string | number | null;
  analytical_cancellation_rate: string | number | null;
  cancelled_value_total: string | number | null;
  unresolved_count: number;
  has_orders: boolean;
  has_financial: boolean;
  has_cancellations: boolean;
}

export interface IfoodPortalOverviewByStore {
  has_data: boolean;
  items: OverviewStoreItem[];
  disclaimer: string;
}

export type OverviewAttentionLevel = "info" | "warning" | "critical";

export interface OverviewAttentionItem {
  code: string;
  title: string;
  description: string;
  level: OverviewAttentionLevel | string;
  count: number;
  link_path: string | null;
}

export interface IfoodPortalOverviewAttention {
  has_data: boolean;
  items: OverviewAttentionItem[];
  disclaimer: string;
}
