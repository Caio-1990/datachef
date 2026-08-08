/** Tipos analytics de promoções iFood Portal (Story 8.1). */

export const IFOOD_PROMOTIONS_DISCLAIMER =
  "As comparações entre pedidos com e sem promoção são descritivas e não demonstram que a promoção causou a diferença observada. Valores promocionais dos pedidos e lançamentos da conciliação financeira possuem origens e momentos diferentes e podem não coincidir.";

export interface CoverageMeta {
  available_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
}

export interface IfoodPortalPromotionsQueryParams {
  month_from: string;
  month_to: string;
  store_id?: string | null;
  status?: string | null;
  is_promoted?: boolean | null;
  sales_channel?: string | null;
  limit?: number;
  offset?: number;
}

export interface FieldAvailability {
  field: string;
  available: boolean;
  filled_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
  origin?: string | null;
  unit: string | null;
  note: string | null;
}

export interface IfoodPortalPromotionsAvailability {
  has_orders: boolean;
  has_order_promo_signals: boolean;
  has_financial_promo_signals: boolean;
  has_data: boolean;
  total_orders: number;
  fields: FieldAvailability[];
  disclaimer: string;
  notes?: string | null;
}

export interface PromotionsOrdersBlock {
  total_orders: number;
  promoted_orders: number;
  non_promoted_known_orders: number;
  promo_unknown_orders: number;
  promo_known_orders: number;
  promoted_share_percent: string | number | null;
  store_promotion_value_total: string | number | null;
  ifood_promotion_value_total: string | number | null;
  network_promotion_value_total: string | number | null;
  observed_promotion_value_total: string | number | null;
  customer_paid_promoted: string | number;
  customer_paid_non_promoted: string | number;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
  ticket_delta_absolute: string | number | null;
  ticket_delta_percent: string | number | null;
  stores_with_promotions: number;
  first_ordered_at: string | null;
  last_ordered_at: string | null;
  coverage: CoverageMeta | null;
}

export interface PromotionsFinancialBlock {
  available: boolean;
  store_promotion_entries: number;
  store_promotion_net: string | number | null;
  ifood_subsidy_entries: number;
  ifood_subsidy_net: string | number | null;
  entries_count: number;
  stores_with_entries: number;
}

export interface IfoodPortalPromotionsSummary {
  has_data: boolean;
  has_orders: boolean;
  month_from: string | null;
  month_to: string | null;
  store_id: string | null;
  disclaimer: string;
  causal_inference: boolean;
  orders: PromotionsOrdersBlock;
  financial: PromotionsFinancialBlock;
  notes?: string | null;
}

export interface PromotionsTrendPoint {
  month: string;
  label: string;
  total_orders: number;
  promoted_orders: number;
  promoted_share_percent: string | number | null;
  store_promotion_value_total: string | number | null;
  ifood_promotion_value_total: string | number | null;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
  financial_store_promotion_net: string | number | null;
  financial_ifood_subsidy_net: string | number | null;
  has_orders: boolean;
  has_financial: boolean;
}

export interface IfoodPortalPromotionsTrend {
  has_data: boolean;
  granularity: string;
  points: PromotionsTrendPoint[];
  disclaimer: string;
  causal_inference: boolean;
}

export interface PromotionsStoreItem {
  store_id: string;
  store_name: string | null;
  store_is_active: boolean | null;
  orders_count: number;
  promoted_orders: number;
  promoted_share_percent: string | number | null;
  store_promotion_value_total: string | number | null;
  ifood_promotion_value_total: string | number | null;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
  ticket_delta_absolute: string | number | null;
  ticket_delta_percent: string | number | null;
  financial_store_promotion_net: string | number | null;
  financial_ifood_subsidy_net: string | number | null;
  has_orders: boolean;
  has_financial: boolean;
}

export interface IfoodPortalPromotionsByStore {
  has_data: boolean;
  items: PromotionsStoreItem[];
  disclaimer: string;
  causal_inference: boolean;
}

export interface IfoodPortalPromotionsTypes {
  has_data: boolean;
  available: boolean;
  items: Record<string, unknown>[];
  disclaimer: string;
  notes?: string | null;
}

export interface PromotionsHourItem {
  hour: number;
  orders_count: number;
  promoted_orders: number;
  promoted_share_percent: string | number | null;
  store_promotion_value_total: string | number | null;
  ifood_promotion_value_total: string | number | null;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
}

export interface IfoodPortalPromotionsByHour {
  has_data: boolean;
  timezone: string;
  timezone_mode: string;
  items: PromotionsHourItem[];
  disclaimer: string;
  causal_inference: boolean;
}

export interface PromotionsWeekdayItem {
  weekday: number;
  label: string;
  orders_count: number;
  promoted_orders: number;
  promoted_share_percent: string | number | null;
  store_promotion_value_total: string | number | null;
  ifood_promotion_value_total: string | number | null;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
}

export interface IfoodPortalPromotionsByWeekday {
  has_data: boolean;
  timezone: string;
  items: PromotionsWeekdayItem[];
  disclaimer: string;
  causal_inference: boolean;
}

export interface ComparisonGroup {
  orders_count: number;
  share_percent: string | number | null;
  customer_paid_total: string | number;
  items_value_total: string | number;
  ticket_medio: string | number | null;
  cancelled_orders: number;
  cancellation_rate_percent: string | number | null;
  avg_prep_time_seconds: string | number | null;
  prep_coverage: CoverageMeta | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
}

export interface IfoodPortalPromotionsComparison {
  has_data: boolean;
  with_promotion: ComparisonGroup;
  without_promotion: ComparisonGroup;
  causal_inference: boolean;
  disclaimer: string;
  notes?: string | null;
}

export interface FinancialCompositionItem {
  category: string;
  category_label: string;
  net_amount: string | number;
  abs_amount: string | number;
  entries_count: number;
  stores_count: number;
  competence_from: string | null;
  competence_to: string | null;
}

export interface IfoodPortalPromotionsFinancialComposition {
  has_data: boolean;
  items: FinancialCompositionItem[];
  disclaimer: string;
  notes?: string | null;
  financial_entries_link: string;
}

export interface PromotionsOrderItem {
  id: string;
  ordered_at: string;
  store_id: string;
  store_name: string | null;
  ifood_order_uuid: string;
  ifood_order_short_id: string;
  status: string;
  items_value: string | number;
  customer_paid_total: string | number;
  store_promotion_value: string | number | null;
  ifood_promotion_value: string | number | null;
  network_promotion_value: string | number | null;
  is_promoted: boolean;
  payment_method: string | null;
  delivery_type: string | null;
  last_import_id: string | null;
}

export interface IfoodPortalPromotionsOrdersPage {
  has_data: boolean;
  total: number;
  limit: number;
  offset: number;
  items: PromotionsOrderItem[];
  disclaimer: string;
}
