import { useMemo } from "react";
import { useAuth } from "@/contexts/AuthContext";
import type {
  ApiFilters,
  CancellationsData,
  ConnectorsResponse,
  CourierRanking,
  DashboardOverview,
  IntegrationCredentialsPayload,
  IntegrationTestResponse,
  IntegrationsHealth,
  LogisticsDashboardKpis,
  DeliveryPerformance,
  LogisticsDeliveriesResponse,
  LogisticsOriginSource,
  LogisticsOverview,
  OrdersSummary,
  PerformanceData,
  RevenueByMonthResponse,
  RevenueByPeriodResponse,
  SalesData,
  TableHeatmapRow,
  TenantRecord,
  TenantUser,
  UserRoleCode,
  RoleDefinition,
  MyPermissionsResponse,
} from "@/types/api";

type ServiceRequest = <T = unknown>(path: string, init?: RequestInit) => Promise<T>;

function mapSource(source: ApiFilters["source"]) {
  return source === "all" ? null : source;
}

function buildAnalyticsQuery(filters: ApiFilters, extras?: Record<string, string | number | null | undefined>) {
  const query = new URLSearchParams({
    start_date: filters.startDate,
    end_date: filters.endDate,
  });

  const source = mapSource(filters.source);
  if (source) {
    query.set("source", source);
  }

  if (extras) {
    Object.entries(extras).forEach(([key, value]) => {
      if (value !== null && value !== undefined) {
        query.set(key, String(value));
      }
    });
  }

  return query.toString();
}

export function createApiService(apiRequest: ServiceRequest) {
  return {
    fetchDashboardOverview(filters: ApiFilters) {
      const query = buildAnalyticsQuery(filters);
      return apiRequest<DashboardOverview>(`/api/dashboard/overview?${query}`);
    },
    fetchOrdersSummary(filters: ApiFilters) {
      const query = buildAnalyticsQuery(filters, { group_by: "day" });
      return apiRequest<OrdersSummary>(`/api/orders/summary?${query}`);
    },
    fetchAnalyticsSales(filters: ApiFilters) {
      const query = buildAnalyticsQuery(filters);
      return apiRequest<SalesData>(`/api/analytics/sales?${query}`);
    },
    fetchRevenueByPeriod(filters: ApiFilters, groupBy: "day" | "week") {
      const query = buildAnalyticsQuery(filters, { group_by: groupBy });
      return apiRequest<RevenueByPeriodResponse>(`/api/analytics/revenue-by-period?${query}`);
    },
    fetchRevenueByMonth(filters: Pick<ApiFilters, "source">, months = 6) {
      const query = new URLSearchParams({ months: String(months) });
      const source = mapSource(filters.source);
      if (source) {
        query.set("source", source);
      }
      return apiRequest<RevenueByMonthResponse>(`/api/analytics/revenue-by-month?${query.toString()}`);
    },
    fetchAnalyticsCancellations(filters: ApiFilters, groupBy: "day" | "week" = "week") {
      const query = buildAnalyticsQuery(filters, { group_by: groupBy });
      return apiRequest<CancellationsData>(`/api/analytics/cancellations?${query}`);
    },
    fetchAnalyticsPerformance(filters: ApiFilters) {
      const query = buildAnalyticsQuery(filters);
      return apiRequest<PerformanceData>(`/api/analytics/performance?${query}`);
    },
    fetchAnalyticsTableHeatmap(filters: Pick<ApiFilters, "startDate" | "endDate">) {
      const query = new URLSearchParams({
        start_date: filters.startDate,
        end_date: filters.endDate,
      });
      return apiRequest<TableHeatmapRow[]>(`/api/analytics/table-heatmap?${query.toString()}`);
    },
    fetchLogisticsDashboardKpis(filters: Pick<ApiFilters, "startDate" | "endDate">) {
      const query = new URLSearchParams({
        start_date: filters.startDate,
        end_date: filters.endDate,
      });
      return apiRequest<LogisticsDashboardKpis>(`/api/logistics/dashboard-kpis?${query.toString()}`);
    },
    fetchDeliveryPerformance(
      filters: Pick<ApiFilters, "startDate" | "endDate"> & { originSource?: LogisticsOriginSource },
    ) {
      const query = new URLSearchParams({
        start_date: filters.startDate,
        end_date: filters.endDate,
      });
      if (filters.originSource && filters.originSource !== "all") {
        query.set("origin_source", filters.originSource);
      }
      return apiRequest<DeliveryPerformance>(`/api/logistics/delivery-performance?${query.toString()}`);
    },
    fetchLogisticsOverview(filters: Pick<ApiFilters, "startDate" | "endDate"> & { originSource?: LogisticsOriginSource }) {
      const query = new URLSearchParams({
        start_date: filters.startDate,
        end_date: filters.endDate,
      });
      if (filters.originSource && filters.originSource !== "all") {
        query.set("origin_source", filters.originSource);
      }
      return apiRequest<LogisticsOverview>(`/api/logistics/overview?${query.toString()}`);
    },
    fetchCourierRanking(filters: Pick<ApiFilters, "startDate" | "endDate"> & { originSource?: LogisticsOriginSource }) {
      const query = new URLSearchParams({
        start_date: filters.startDate,
        end_date: filters.endDate,
      });
      if (filters.originSource && filters.originSource !== "all") {
        query.set("origin_source", filters.originSource);
      }
      return apiRequest<CourierRanking>(`/api/logistics/couriers?${query.toString()}`);
    },
    fetchLogisticsDeliveries(params: {
      startDate: string;
      endDate: string;
      status?: string;
      originSource?: LogisticsOriginSource;
      page?: number;
      pageSize?: number;
    }) {
      const query = new URLSearchParams({
        start_date: params.startDate,
        end_date: params.endDate,
      });
      if (params.status) {
        query.set("status", params.status);
      }
      if (params.originSource && params.originSource !== "all") {
        query.set("origin_source", params.originSource);
      }
      query.set("page", String(params.page ?? 1));
      query.set("page_size", String(params.pageSize ?? 200));
      return apiRequest<LogisticsDeliveriesResponse>(`/api/logistics/deliveries?${query.toString()}`);
    },
    fetchIntegrationsHealth() {
      return apiRequest<IntegrationsHealth>("/api/integrations/health");
    },
    fetchConnectors() {
      return apiRequest<ConnectorsResponse>("/api/integrations/connectors");
    },
    async saveConnectorCredentials(
      connectorSlug: string,
      payload: IntegrationCredentialsPayload | IntegrationCredentialsPayload[],
    ) {
      const credentials = Array.isArray(payload) ? payload : [payload];
      return await apiRequest(`/api/integrations/${connectorSlug}/credentials`, {
        method: "POST",
        body: JSON.stringify({ credentials }),
      });
    },
    testConnector(connectorSlug: string) {
      return apiRequest<IntegrationTestResponse>(`/api/integrations/${connectorSlug}/test`, {
        method: "POST",
      });
    },
    syncSaiposNow() {
      return apiRequest<{ success: boolean; message: string; orders_processed: number }>(
        "/api/integrations/saipos/sync",
        {
          method: "POST",
        },
      );
    },
    fetchTenants() {
      return apiRequest<{ tenants: TenantRecord[] }>("/api/tenants");
    },
    createTenant(payload: {
      name: string;
      slug: string;
      admin_email: string;
      admin_name: string;
      admin_password: string;
    }) {
      return apiRequest<TenantRecord>("/api/tenants", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    deleteTenant(tenantId: string) {
      return apiRequest<void>(`/api/tenants/${tenantId}`, { method: "DELETE" });
    },
    fetchTenantUsers() {
      return apiRequest<{ users: TenantUser[] }>("/api/users");
    },
    createTenantUser(payload: {
      email: string;
      full_name: string;
      password: string;
      role: UserRoleCode;
    }) {
      return apiRequest<TenantUser>("/api/users", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
    updateTenantUser(
      userId: string,
      payload: Partial<{
        full_name: string;
        role: UserRoleCode;
        is_active: boolean;
        password: string;
      }>,
    ) {
      return apiRequest<TenantUser>(`/api/users/${userId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
    },
    deleteTenantUser(userId: string) {
      return apiRequest<void>(`/api/users/${userId}`, { method: "DELETE" });
    },
    fetchRoleDefinitions() {
      return apiRequest<{ roles: RoleDefinition[] }>("/api/users/roles");
    },
    fetchMyPermissions() {
      return apiRequest<MyPermissionsResponse>("/api/permissions/me");
    },
  };
}

export function useApiService() {
  const { apiRequest } = useAuth();
  return useMemo(() => createApiService(apiRequest), [apiRequest]);
}
