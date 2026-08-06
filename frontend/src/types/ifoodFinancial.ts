/** Tipos analytics financeiros iFood Portal (Story 5.2). */

export interface IfoodPortalFinancialSummary {
  has_data: boolean;
  competence_from: string | null;
  competence_to: string | null;
  store_id: string | null;
  period_dimension: string;
  period_granularity: string;
  disclaimer: string;
  financial_inflows: string | number;
  store_promotions: string | number;
  ifood_subsidies: string | number;
  ifood_fees: string | number;
  transaction_fees: string | number;
  service_fees: string | number;
  logistics_costs: string | number;
  advertising: string | number;
  retentions: string | number;
  cancellations_financial: string | number;
  adjustments: string | number;
  refunds: string | number;
  reimbursements: string | number;
  unclassified: string | number;
  other: string | number;
  net_result: string | number;
  channel_costs_abs: string | number;
  channel_cost_percent: string | number | null;
  financial_inflows_positive: string | number;
  entries_count: number;
  related_orders_count: number;
  orphan_entries_count: number;
  unclassified_entries_count: number;
  notes?: string;
}

export interface IfoodPortalFinancialCompositionItem {
  category: string;
  category_label: string;
  net_amount: string | number;
  abs_amount: string | number;
  entries_count: number;
  percent_of_total_abs: string | number | null;
  percent_of_inflows: string | number | null;
}

export interface IfoodPortalFinancialComposition {
  has_data: boolean;
  items: IfoodPortalFinancialCompositionItem[];
  total_abs: string | number;
  financial_inflows: string | number;
  denominator_notes?: string;
  disclaimer: string;
}

export interface IfoodPortalFinancialTrendPoint {
  competence: string;
  store_id: string | null;
  category: string | null;
  financial_inflows: string | number;
  channel_costs_abs: string | number;
  ifood_subsidies: string | number;
  net_result: string | number;
  entries_count: number;
}

export interface IfoodPortalFinancialTrend {
  has_data: boolean;
  group_by: string;
  points: IfoodPortalFinancialTrendPoint[];
  disclaimer: string;
  notes?: string;
}

export interface IfoodPortalFinancialEntryRow {
  id: string;
  competence: string;
  store_id: string;
  store_name: string | null;
  ifood_order_uuid: string | null;
  ifood_order_short_id: string | null;
  trigger_event: string;
  entry_type: string;
  entry_description: string;
  normalized_category: string;
  category_label: string;
  amount: string | number;
  order_link_status: string;
  import_id: string;
  event_date: string | null;
  accrual_period_start: string | null;
  accrual_period_end: string | null;
}

export interface IfoodPortalFinancialEntriesPage {
  entries: IfoodPortalFinancialEntryRow[];
  total: number;
  limit: number;
  offset: number;
  has_data: boolean;
  disclaimer: string;
}

export interface IfoodPortalUnclassifiedGroup {
  entry_description: string;
  entry_type: string;
  entries_count: number;
  net_amount: string | number;
  first_competence: string | null;
  last_competence: string | null;
}

export interface IfoodPortalUnclassifiedSummary {
  has_data: boolean;
  groups: IfoodPortalUnclassifiedGroup[];
  total_entries: number;
  net_amount: string | number;
  disclaimer: string;
}

export interface IfoodPortalFinancialQueryParams {
  competence_from?: string | null;
  competence_to?: string | null;
  store_id?: string | null;
  category?: string | null;
  order_link_status?: string | null;
  entry_type?: string | null;
  group_by?: string | null;
  limit?: number;
  offset?: number;
}

export const IFOOD_FINANCIAL_DISCLAIMER =
  "Os valores representam os lançamentos presentes nos relatórios importados do iFood e não substituem a conciliação com o extrato bancário.";

export const COST_CHART_CATEGORIES = [
  "ifood_fee",
  "transaction_fee",
  "service_fee",
  "store_promotion",
  "logistics",
  "advertising",
  "retention",
  "cancellation",
] as const;
