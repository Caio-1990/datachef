/** Tipos analytics de entregas iFood Portal (Story 7.1). */

export const IFOOD_DELIVERIES_DISCLAIMER =
  "Os indicadores de entrega dependem dos campos disponíveis no relatório de pedidos importado. Métricas sem cobertura suficiente são sinalizadas na página. Taxa de entrega é o valor cobrado do cliente (não custo logístico do restaurante).";

export interface CoverageMeta {
  available_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
}

export interface OptionalMetric {
  value: string | number | null;
  available: boolean;
  coverage: CoverageMeta | null;
}

export interface IfoodPortalDeliveriesQueryParams {
  ordered_from?: string | null;
  ordered_to?: string | null;
  store_id?: string | null;
  status?: string | null;
  delivery_type?: string | null;
  logistics_product?: string | null;
  delivery_responsibility?: "own" | "ifood" | "unknown" | null;
  delay_known?: boolean | null;
  is_delayed?: boolean | null;
  has_distance?: boolean | null;
  granularity?: string | null;
  limit?: number;
  offset?: number;
}

export interface FieldAvailability {
  field: string;
  available: boolean;
  filled_count: number;
  total_count: number;
  coverage_percentage: string | number | null;
  unit: string | null;
  note: string | null;
}

export interface IfoodPortalDeliveriesAvailability {
  has_orders: boolean;
  has_delivery_signals: boolean;
  has_data: boolean;
  total_orders: number;
  fields: FieldAvailability[];
  distance_unit: string;
  duration_unit: string;
  median_supported: boolean;
  disclaimer: string;
  notes?: string | null;
}

export interface IfoodPortalDeliveriesSummary {
  has_data: boolean;
  has_orders: boolean;
  has_delivery_signals: boolean;
  period_dimension: string;
  ordered_from: string | null;
  ordered_to: string | null;
  store_id: string | null;
  disclaimer: string;
  total_orders: number;
  delivery_orders: number;
  pickup_orders: number;
  modality_unknown_orders: number;
  delivery_share_percent: string | number | null;
  own_delivery_orders: number;
  ifood_logistics_orders: number;
  top_logistics_product: string | null;
  avg_distance_km: OptionalMetric | null;
  avg_actual_delivery_seconds: OptionalMetric | null;
  delayed_orders: number;
  delay_known_orders: number;
  delay_unknown_orders: number;
  delay_rate_percent: string | number | null;
  avg_delay_seconds: OptionalMetric | null;
  delivery_fee_total: OptionalMetric | null;
  avg_delivery_fee: OptionalMetric | null;
  stores_with_orders: number;
  first_ordered_at: string | null;
  last_ordered_at: string | null;
  customer_paid_total: string | number;
  distance_unit: string;
  duration_unit: string;
  median_supported: boolean;
}

export interface DeliveriesTrendPoint {
  period_label: string;
  delivery_orders: number;
  own_delivery_orders: number;
  ifood_logistics_orders: number;
  avg_actual_delivery_seconds: string | number | null;
  delay_rate_percent: string | number | null;
  avg_delay_seconds: string | number | null;
  avg_distance_km: string | number | null;
  avg_delivery_fee: string | number | null;
}

export interface IfoodPortalDeliveriesTrend {
  has_data: boolean;
  granularity: string;
  points: DeliveriesTrendPoint[];
  disclaimer: string;
}

export interface DeliveriesGroupItem {
  label: string;
  orders_count: number;
  share_percent: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  avg_distance_km: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  avg_delivery_fee: string | number | null;
  coverage: CoverageMeta | null;
}

export interface IfoodPortalDeliveriesLogisticProducts {
  has_data: boolean;
  items: DeliveriesGroupItem[];
  disclaimer: string;
  notes?: string | null;
}

export interface DeliveriesTypeItem {
  delivery_type: string;
  delivery_responsibility: string | null;
  orders_count: number;
  share_percent: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  avg_distance_km: string | number | null;
}

export interface IfoodPortalDeliveriesTypes {
  has_data: boolean;
  items: DeliveriesTypeItem[];
  disclaimer: string;
  notes?: string | null;
}

export interface DeliveriesHourItem {
  hour: number;
  delivery_orders: number;
  share_percent: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  avg_distance_km: string | number | null;
  avg_delivery_fee: string | number | null;
}

export interface IfoodPortalDeliveriesByHour {
  has_data: boolean;
  timezone: string;
  timezone_mode: string;
  items: DeliveriesHourItem[];
  disclaimer: string;
}

export interface DeliveriesWeekdayItem {
  weekday: number;
  label: string;
  delivery_orders: number;
  share_percent: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  avg_distance_km: string | number | null;
  avg_delivery_fee: string | number | null;
}

export interface IfoodPortalDeliveriesByWeekday {
  has_data: boolean;
  timezone: string;
  items: DeliveriesWeekdayItem[];
  disclaimer: string;
}

export interface DeliveriesStoreItem {
  store_id: string;
  store_name: string | null;
  store_is_active: boolean | null;
  delivery_orders: number;
  orders_count: number;
  volume_share_percent: string | number | null;
  own_delivery_orders: number;
  ifood_logistics_orders: number;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  avg_distance_km: string | number | null;
  delivery_fee_total: string | number | null;
  avg_delivery_fee: string | number | null;
  coverage: CoverageMeta | null;
}

export interface IfoodPortalDeliveriesByStore {
  has_data: boolean;
  items: DeliveriesStoreItem[];
  disclaimer: string;
}

export interface DistanceBandItem {
  band: string;
  label: string;
  orders_count: number;
  share_percent: string | number | null;
  avg_actual_delivery_seconds: string | number | null;
  delayed_orders: number;
  delay_rate_percent: string | number | null;
  customer_paid_total: string | number;
  ticket_medio: string | number | null;
  avg_delivery_fee: string | number | null;
}

export interface IfoodPortalDeliveriesDistanceBands {
  has_data: boolean;
  available: boolean;
  unit: string;
  items: DistanceBandItem[];
  disclaimer: string;
  notes?: string | null;
}

export interface IfoodPortalDeliveriesDelays {
  has_data: boolean;
  available: boolean;
  known_count: number;
  unknown_count: number;
  on_time_count: number;
  delayed_count: number;
  delay_rate_percent: string | number | null;
  avg_delay_seconds: string | number | null;
  bands: { band: string; label: string; orders_count: number; share_percent: string | number | null }[];
  disclaimer: string;
  notes?: string | null;
}

export interface IfoodPortalDeliveriesFees {
  has_data: boolean;
  available: boolean;
  label: string;
  total: string | number | null;
  average: string | number | null;
  orders_with_fee: number;
  orders_without_fee: number;
  disclaimer: string;
  notes?: string | null;
}

export interface DeliveriesOrderItem {
  id: string;
  ordered_at: string;
  store_id: string;
  store_name: string | null;
  ifood_order_short_id: string;
  ifood_order_uuid: string;
  status: string;
  logistics_product: string | null;
  delivery_type: string | null;
  delivery_responsibility: string | null;
  distance_km: string | number | null;
  actual_delivery_seconds: number | null;
  delivery_delay_seconds: number | null;
  is_delayed: boolean | null;
  delivery_fee: string | number | null;
  customer_paid_total: string | number;
  last_import_id: string | null;
}

export interface IfoodPortalDeliveriesOrdersPage {
  has_data: boolean;
  total: number;
  limit: number;
  offset: number;
  items: DeliveriesOrderItem[];
  disclaimer: string;
}
