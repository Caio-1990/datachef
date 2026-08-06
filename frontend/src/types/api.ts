export type ApiSource = "all" | "ifood" | "goomer" | "accon" | "saipos";
export type ApiPeriod = "7d" | "30d" | "custom";

export interface DateRange {
  startDate: string;
  endDate: string;
}

export interface ApiFilters extends DateRange {
  source: ApiSource;
}

export interface LogisticsDashboardKpis {
  avg_delivery_minutes: number;
  below_goal_count: number;
  below_goal_pct: number;
  above_goal_count: number;
  above_goal_pct: number;
  total_deliveries: number;
  goal_minutes: number;
}

export interface DeliveryPerformance {
  period: {
    start_date: string;
    end_date: string;
  };
  total_deliveries: number;
  on_time_count: number;
  on_time_percentage: number;
  average_delay_minutes: number;
}

export interface DashboardOverview {
  period: {
    start_date: string;
    end_date: string;
  };
  filters: {
    source: string | null;
    status: string | null;
  };
  kpis: {
    gross_revenue: number;
    net_revenue: number;
    commission_total: number;
    avg_ticket: number;
    orders_count: number;
    cancellation_rate: number;
  };
  delivery_prep: {
    reference_date: string;
    avg_minutes: number | null;
    sample_count: number;
  };
  updated_at: string;
}

export interface OrdersSummary {
  period: {
    start_date: string;
    end_date: string;
  };
  group_by: "day" | "hour";
  filters: {
    source: string | null;
  };
  totals: {
    orders_count: number;
  };
  status_distribution: Array<{
    status: string;
    orders_count: number;
    percentage: number;
  }>;
  timeseries: Array<{
    bucket: string;
    orders_count: number;
  }>;
  weekday_distribution?: Array<{
    weekday: number;
    label: string;
    orders_count: number;
  }>;
  hourly_distribution?: Array<{
    hour: number;
    orders_count: number;
  }>;
}

export interface SalesBySource {
  source: string;
  gross_revenue: number;
  net_revenue: number;
  commission_total: number;
  orders_count: number;
  avg_ticket: number;
}

export interface SalesData {
  period: {
    start_date: string;
    end_date: string;
  };
  filters: {
    source: string | null;
  };
  sales_by_source: SalesBySource[];
  top_items_by_volume: Array<{
    item_name: string;
    quantity: number;
    growth_pct: number | null;
  }>;
  top_items_by_revenue: Array<{
    item_name: string;
    revenue: number;
    quantity?: number | null;
    growth_pct?: number | null;
  }>;
}

export interface RevenueByPeriodResponse {
  period: {
    start_date: string;
    end_date: string;
  };
  group_by: "day" | "week";
  filters: {
    source: string | null;
  };
  series: Array<{
    bucket: string;
    gross_revenue: number;
    orders_count: number;
  }>;
}

export interface RevenueByMonthResponse {
  months: number;
  filters: {
    source: string | null;
  };
  series: Array<{
    month: string;
    gross_revenue: number;
    is_current_month: boolean;
  }>;
}

export interface CancellationsData {
  period: {
    start_date: string;
    end_date: string;
  };
  filters: {
    source: string | null;
  };
  summary: {
    cancelled_orders: number;
    total_orders: number;
    cancellation_rate: number;
    gross_lost_value: number;
  };
  timeseries: Array<{
    bucket: string;
    cancelled_orders: number;
    total_orders: number;
    cancellation_rate: number;
    gross_lost_value: number;
  }>;
  by_source: Array<{
    source: string;
    cancelled_orders: number;
    cancellation_rate: number;
    gross_lost_value: number;
  }>;
}

export interface TableHeatmapRow {
  table_number: number;
  order_count: number;
  total_revenue: number;
  avg_ticket: number;
}

export interface PerformanceData {
  period: {
    start_date: string;
    end_date: string;
  };
  filters: {
    source: string | null;
    hour_from: number | null;
    hour_to: number | null;
  };
  status_snapshot: Array<{
    status: string;
    orders_count: number;
  }>;
  hourly_distribution: Array<{
    hour: number;
    orders_count: number;
  }>;
  source_mix: Array<{
    source: string;
    orders_count: number;
    percentage: number;
  }>;
  delivery_avg_prep_minutes_today?: number | null;
  delivery_prep_sample_count_today?: number;
}

export interface IntegrationsHealth {
  integrations: Array<{
    connector_slug: string;
    connector_name: string;
    status: string;
    last_sync_at: string | null;
    last_error_at: string | null;
    last_error_message: string | null;
    orders_last_24h: number;
  }>;
}

export interface ConnectorsResponse {
  connectors: Array<{
    id: string;
    name: string;
    slug: string;
    description: string | null;
    is_active: boolean;
    tenant_status: string;
    activated_at: string | null;
    last_sync_at: string | null;
    last_error_at: string | null;
    last_error_message: string | null;
  }>;
}

export interface IntegrationCredentialsPayload {
  credential_type: "api_key" | "oauth2" | "webhook_secret";
  value: string;
  label: string;
}

export interface IntegrationTestResponse {
  connector_slug: string;
  success: boolean;
  status: string;
  tested_at: string;
  message: string;
}

export interface LogisticsOverview {
  period: {
    start_date: string;
    end_date: string;
  };
  kpis: {
    on_time_count: number;
    off_time_count: number;
    avg_bench_minutes: number;
    avg_delivery_minutes: number;
    avg_total_minutes: number;
    in_progress_now: number;
  };
  updated_at: string;
}

export interface CourierRanking {
  period: {
    start_date: string;
    end_date: string;
  };
  couriers: Array<{
    courier_name: string;
    total_entregas: number;
    total_deliveries: number;
    in_progress: number;
    avg_total_minutes: number | null;
    avg_accept_minutes?: number | null;
    avg_delivery_minutes?: number | null;
  }>;
}

/** Canal de origem da entrega (logística); `none` = sem origem no banco. */
export type LogisticsOriginSource = "all" | "ifood" | "accon" | "goomer" | "none";

export interface LogisticsDeliveryListItem {
  id: string;
  foody_uid: string;
  foody_id: string;
  origin_source: string | null;
  origin_external_id: string | null;
  origin_order_id: string | null;
  status: string;
  courier_name: string | null;
  courier_phone: string | null;
  courier_type: string | null;
  delivery_fee: number;
  courier_fee: number;
  payment_method: string | null;
  customer_name: string | null;
  customer_phone: string | null;
  delivery_address: Record<string, unknown>;
  collection_point: Record<string, unknown>;
  created_at: string;
  ready_at: string | null;
  dispatched_at: string | null;
  accepted_at: string | null;
  collected_at: string | null;
  delivered_at: string | null;
  due_at: string | null;
  updated_at: string;
}

export interface LogisticsDeliveriesResponse {
  period: {
    start_date: string;
    end_date: string;
  };
  pagination: {
    page: number;
    page_size: number;
    total: number;
  };
  deliveries: LogisticsDeliveryListItem[];
}

export type UserRoleCode =
  | "dev_admin_global"
  | "admin_tenant"
  | "diretoria"
  | "gerencia"
  | "operacional";

/** Perfis que podem ser atribuídos via API de usuários do tenant. */
export type TenantUserRole = UserRoleCode;

export interface TenantUser {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role: UserRoleCode;
  is_active: boolean;
  must_change_password: boolean;
  created_at: string;
  updated_at: string;
}

export interface RoleDefinition {
  code: string;
  name: string;
  permissions: string[];
}

export interface TenantRecord {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TenantProvisionResult {
  tenant: TenantRecord;
  admin_user_id: string;
  admin_email: string;
}

export interface MyPermissionsResponse {
  role: string;
  role_id: number;
  allowed_pages: string[];
  allowed_routes: string[];
  /** Ações RBAC (ex.: ifood_portal:import). Story 3.7. */
  allowed_permissions?: string[];
}
