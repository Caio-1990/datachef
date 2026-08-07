/** Tipos analytics operação iFood Portal (Story 4.2). */

export const IFOOD_OPERATIONS_DISCLAIMER =
  "Indicadores operacionais dos pedidos importados do Portal iFood. Total pago pelos clientes não é faturamento líquido nem repasse bancário. A taxa de cancelamento desta página usa o status do arquivo de pedidos e pode diferir da taxa analítica de ocorrências em Cancelamentos.";

export interface CoverageMeta {
  available_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
}

export interface IfoodPortalOperationsQueryParams {
  ordered_from?: string | null;
  ordered_to?: string | null;
  store_id?: string | null;
  status?: string | null;
  sales_channel?: string | null;
  delivery_type?: string | null;
  logistics_product?: string | null;
  payment_method?: string | null;
  is_promoted?: boolean | null;
  is_cancelled?: boolean | null;
  granularity?: string | null;
  limit?: number;
  offset?: number;
}

export interface IfoodPortalOperationsSummary {
  has_data: boolean;
  period_dimension: string;
  ordered_from: string | null;
  ordered_to: string | null;
  store_id: string | null;
  disclaimer: string;
  total_orders: number;
  items_value_total: string | number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  ticket_orders_count: number;
  ticket_coverage: CoverageMeta | null;
  completed_orders: number;
  cancelled_orders: number;
  cancellation_rate_percent: string | number | null;
  promoted_orders: number;
  store_promotion_total: string | number;
  ifood_promotion_total: string | number;
  delivery_orders: number;
  pickup_orders: number;
  own_delivery_orders: number;
  ifood_logistics_orders: number;
  avg_prep_time_seconds: string | number | null;
  prep_time_coverage: CoverageMeta | null;
  avg_wait_time_seconds: string | number | null;
  wait_time_available: boolean;
  avg_total_time_seconds: string | number | null;
  total_time_available: boolean;
  avg_actual_delivery_seconds: string | number | null;
  actual_delivery_coverage: CoverageMeta | null;
  delayed_orders: number;
  delay_known_orders: number;
  delay_unknown_orders: number;
  delay_rate_percent: string | number | null;
  stores_with_orders: number;
  first_ordered_at: string | null;
  last_ordered_at: string | null;
  notes?: string;
}

export interface IfoodPortalOperationsTrendPoint {
  period_start: string;
  period_label: string;
  orders_count: number;
  items_value_total: string | number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  cancelled_orders: number;
  delayed_orders: number;
  avg_prep_time_seconds: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
}

export interface IfoodPortalOperationsTrend {
  has_data: boolean;
  granularity: string;
  points: IfoodPortalOperationsTrendPoint[];
  disclaimer: string;
}

export interface IfoodPortalOperationsStatusItem {
  status: string;
  orders_count: number;
  percent_of_orders: string | number | null;
  items_value_total: string | number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
}

export interface IfoodPortalOperationsStatuses {
  has_data: boolean;
  items: IfoodPortalOperationsStatusItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsHourItem {
  hour: number;
  label: string;
  orders_count: number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  percent_of_orders: string | number | null;
  avg_prep_time_seconds: string | number | null;
  delayed_orders: number;
}

export interface IfoodPortalOperationsByHour {
  has_data: boolean;
  timezone_mode: string;
  timezone_note: string;
  items: IfoodPortalOperationsHourItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsWeekdayItem {
  weekday: number;
  label: string;
  orders_count: number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  avg_prep_time_seconds: string | number | null;
  percent_of_orders: string | number | null;
}

export interface IfoodPortalOperationsByWeekday {
  has_data: boolean;
  items: IfoodPortalOperationsWeekdayItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsStoreItem {
  store_id: string;
  store_name: string | null;
  store_is_active: boolean | null;
  orders_count: number;
  items_value_total: string | number;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  cancelled_orders: number;
  cancellation_rate_percent: string | number | null;
  avg_prep_time_seconds: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  promoted_orders: number;
  volume_share_percent: string | number | null;
}

export interface IfoodPortalOperationsByStore {
  has_data: boolean;
  items: IfoodPortalOperationsStoreItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsChannelItem {
  channel: string;
  orders_count: number;
  percent_of_orders: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
}

export interface IfoodPortalOperationsChannels {
  has_data: boolean;
  available: boolean;
  items: IfoodPortalOperationsChannelItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsDeliveryItem {
  key: string;
  label: string;
  orders_count: number;
  percent_of_orders: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  avg_prep_time_seconds: string | number | null;
  delayed_orders: number;
  avg_distance_km: string | number | null;
}

export interface IfoodPortalOperationsDelivery {
  has_data: boolean;
  by_logistics_product: IfoodPortalOperationsDeliveryItem[];
  by_delivery_type: IfoodPortalOperationsDeliveryItem[];
  disclaimer: string;
  notes?: string;
}

export interface IfoodPortalOperationsPaymentItem {
  payment_method: string;
  orders_count: number;
  percent_of_orders: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
}

export interface IfoodPortalOperationsPayments {
  has_data: boolean;
  items: IfoodPortalOperationsPaymentItem[];
  disclaimer: string;
}

export interface IfoodPortalOperationsPromotions {
  has_data: boolean;
  promoted_orders: number;
  non_promoted_orders: number;
  promoted_percent: string | number | null;
  store_promotion_total: string | number;
  ifood_promotion_total: string | number;
  network_promotion_total: string | number;
  ticket_medio_promoted: string | number | null;
  ticket_medio_non_promoted: string | number | null;
  disclaimer: string;
  notes?: string;
}

export interface IfoodPortalOperationsOrderRow {
  id: string;
  ordered_at: string;
  store_id: string;
  store_name: string | null;
  ifood_order_uuid: string;
  ifood_order_short_id: string;
  status: string;
  items_value: string | number;
  customer_paid_total: string | number;
  payment_method: string | null;
  delivery_type: string | null;
  logistics_product: string | null;
  sales_channel: string | null;
  is_promoted: boolean;
  prep_time_seconds: number | null;
  actual_delivery_seconds: number | null;
  delivery_delay_seconds: number | null;
  is_delayed: boolean | null;
  last_import_id: string | null;
}

export interface IfoodPortalOperationsOrdersPage {
  orders: IfoodPortalOperationsOrderRow[];
  total: number;
  limit: number;
  offset: number;
  has_data: boolean;
  disclaimer: string;
}
