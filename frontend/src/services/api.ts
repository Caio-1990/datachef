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
import type {
  IfoodPortalContinueResponse,
  IfoodPortalImportDetail,
  IfoodPortalImportErrorListResponse,
  IfoodPortalImportListParams,
  IfoodPortalImportListResponse,
  IfoodPortalImportStoresResponse,
  IfoodPortalImportSummaryResponse,
  IfoodPortalImportUploadResponse,
  IfoodPortalMapStoreRequest,
  IfoodPortalMapStoreResponse,
  IfoodPortalStartResponse,
  IfoodPortalUnmapStoreResponse,
  StoreListResponse,
} from "@/types/ifoodPortal";
import type {
  IfoodPortalFinancialComposition,
  IfoodPortalFinancialEntriesPage,
  IfoodPortalFinancialQueryParams,
  IfoodPortalFinancialSummary,
  IfoodPortalFinancialTrend,
  IfoodPortalUnclassifiedSummary,
} from "@/types/ifoodFinancial";
import type {
  IfoodPortalCancellationByStore,
  IfoodPortalCancellationContestability,
  IfoodPortalCancellationEntriesPage,
  IfoodPortalCancellationMatching,
  IfoodPortalCancellationOrigins,
  IfoodPortalCancellationQueryParams,
  IfoodPortalCancellationReasons,
  IfoodPortalCancellationSummary,
  IfoodPortalCancellationTrend,
} from "@/types/ifoodCancellations";
import type {
  IfoodPortalOperationsByHour,
  IfoodPortalOperationsByStore,
  IfoodPortalOperationsByWeekday,
  IfoodPortalOperationsChannels,
  IfoodPortalOperationsDelivery,
  IfoodPortalOperationsOrdersPage,
  IfoodPortalOperationsPayments,
  IfoodPortalOperationsPromotions,
  IfoodPortalOperationsQueryParams,
  IfoodPortalOperationsStatuses,
  IfoodPortalOperationsSummary,
  IfoodPortalOperationsTrend,
} from "@/types/ifoodOperations";
import type {
  IfoodPortalOverviewAttention,
  IfoodPortalOverviewByStore,
  IfoodPortalOverviewQueryParams,
  IfoodPortalOverviewSummary,
  IfoodPortalOverviewTrend,
} from "@/types/ifoodOverview";
import type {
  IfoodPortalDeliveriesAvailability,
  IfoodPortalDeliveriesByHour,
  IfoodPortalDeliveriesByStore,
  IfoodPortalDeliveriesByWeekday,
  IfoodPortalDeliveriesDelays,
  IfoodPortalDeliveriesDistanceBands,
  IfoodPortalDeliveriesFees,
  IfoodPortalDeliveriesLogisticProducts,
  IfoodPortalDeliveriesOrdersPage,
  IfoodPortalDeliveriesQueryParams,
  IfoodPortalDeliveriesSummary,
  IfoodPortalDeliveriesTrend,
  IfoodPortalDeliveriesTypes,
} from "@/types/ifoodDeliveries";
import type {
  IfoodPortalPromotionsAvailability,
  IfoodPortalPromotionsByHour,
  IfoodPortalPromotionsByStore,
  IfoodPortalPromotionsByWeekday,
  IfoodPortalPromotionsComparison,
  IfoodPortalPromotionsFinancialComposition,
  IfoodPortalPromotionsOrdersPage,
  IfoodPortalPromotionsQueryParams,
  IfoodPortalPromotionsSummary,
  IfoodPortalPromotionsTrend,
  IfoodPortalPromotionsTypes,
} from "@/types/ifoodPromotions";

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

    // --- iFood Portal imports (Story 3.6) ---
    fetchIfoodPortalImportsSummary() {
      return apiRequest<IfoodPortalImportSummaryResponse>("/api/ifood-portal/imports/summary");
    },
    fetchIfoodPortalImports(params: IfoodPortalImportListParams = {}) {
      const query = new URLSearchParams();
      if (params.import_type) query.set("import_type", params.import_type);
      if (params.status) query.set("status", params.status);
      if (params.created_from) query.set("created_from", params.created_from);
      if (params.created_to) query.set("created_to", params.created_to);
      if (params.limit != null) query.set("limit", String(params.limit));
      if (params.offset != null) query.set("offset", String(params.offset));
      const qs = query.toString();
      return apiRequest<IfoodPortalImportListResponse>(
        `/api/ifood-portal/imports${qs ? `?${qs}` : ""}`,
      );
    },
    fetchIfoodPortalImport(importId: string) {
      return apiRequest<IfoodPortalImportDetail>(`/api/ifood-portal/imports/${importId}`);
    },
    fetchIfoodPortalImportErrors(importId: string, limit = 100, offset = 0) {
      const query = new URLSearchParams({
        limit: String(limit),
        offset: String(offset),
      });
      return apiRequest<IfoodPortalImportErrorListResponse>(
        `/api/ifood-portal/imports/${importId}/errors?${query.toString()}`,
      );
    },
    fetchIfoodPortalImportStores(importId: string) {
      return apiRequest<IfoodPortalImportStoresResponse>(
        `/api/ifood-portal/imports/${importId}/stores`,
      );
    },
    uploadIfoodPortalImport(importType: string, file: File) {
      const body = new FormData();
      body.append("import_type", importType);
      body.append("file", file);
      return apiRequest<IfoodPortalImportUploadResponse>("/api/ifood-portal/imports", {
        method: "POST",
        body,
      });
    },
    startIfoodPortalImport(importId: string) {
      return apiRequest<IfoodPortalStartResponse>(`/api/ifood-portal/imports/${importId}/start`, {
        method: "POST",
      });
    },
    continueIfoodPortalImport(importId: string) {
      return apiRequest<IfoodPortalContinueResponse>(
        `/api/ifood-portal/imports/${importId}/continue`,
        { method: "POST" },
      );
    },
    mapIfoodPortalDetectedStore(
      importId: string,
      detectedStoreId: string,
      payload: IfoodPortalMapStoreRequest,
    ) {
      return apiRequest<IfoodPortalMapStoreResponse>(
        `/api/ifood-portal/imports/${importId}/stores/${detectedStoreId}/map`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
      );
    },
    unmapIfoodPortalDetectedStore(importId: string, detectedStoreId: string) {
      return apiRequest<IfoodPortalUnmapStoreResponse>(
        `/api/ifood-portal/imports/${importId}/stores/${detectedStoreId}/unmap`,
        { method: "POST" },
      );
    },
    fetchStores(isActive?: boolean | null) {
      const query = new URLSearchParams();
      if (isActive === true) query.set("is_active", "true");
      if (isActive === false) query.set("is_active", "false");
      const qs = query.toString();
      return apiRequest<StoreListResponse>(`/api/stores${qs ? `?${qs}` : ""}`);
    },

    // --- iFood Portal financial analytics (Story 5.2) ---
    fetchIfoodPortalFinancialSummary(params: IfoodPortalFinancialQueryParams = {}) {
      return apiRequest<IfoodPortalFinancialSummary>(
        `/api/ifood-portal/financial/summary?${buildFinancialQuery(params)}`,
      );
    },
    fetchIfoodPortalFinancialComposition(params: IfoodPortalFinancialQueryParams = {}) {
      return apiRequest<IfoodPortalFinancialComposition>(
        `/api/ifood-portal/financial/composition?${buildFinancialQuery(params)}`,
      );
    },
    fetchIfoodPortalFinancialTrend(params: IfoodPortalFinancialQueryParams = {}) {
      return apiRequest<IfoodPortalFinancialTrend>(
        `/api/ifood-portal/financial/trend?${buildFinancialQuery(params)}`,
      );
    },
    fetchIfoodPortalFinancialEntries(params: IfoodPortalFinancialQueryParams = {}) {
      return apiRequest<IfoodPortalFinancialEntriesPage>(
        `/api/ifood-portal/financial/entries?${buildFinancialQuery(params)}`,
      );
    },
    fetchIfoodPortalFinancialUnclassified(params: IfoodPortalFinancialQueryParams = {}) {
      return apiRequest<IfoodPortalUnclassifiedSummary>(
        `/api/ifood-portal/financial/unclassified-summary?${buildFinancialQuery(params)}`,
      );
    },

    // --- iFood Portal cancellation analytics (Story 6.2) ---
    fetchIfoodPortalCancellationSummary(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationSummary>(
        `/api/ifood-portal/cancellations/summary?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationTrend(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationTrend>(
        `/api/ifood-portal/cancellations/trend?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationReasons(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationReasons>(
        `/api/ifood-portal/cancellations/reasons?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationOrigins(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationOrigins>(
        `/api/ifood-portal/cancellations/origins?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationMatching(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationMatching>(
        `/api/ifood-portal/cancellations/matching?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationContestability(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationContestability>(
        `/api/ifood-portal/cancellations/contestability?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationByStore(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationByStore>(
        `/api/ifood-portal/cancellations/by-store?${buildCancellationQuery(params)}`,
      );
    },
    fetchIfoodPortalCancellationEntries(params: IfoodPortalCancellationQueryParams = {}) {
      return apiRequest<IfoodPortalCancellationEntriesPage>(
        `/api/ifood-portal/cancellations/entries?${buildCancellationQuery(params)}`,
      );
    },

    // --- iFood Portal operations analytics (Story 4.2) ---
    fetchIfoodPortalOperationsSummary(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsSummary>(
        `/api/ifood-portal/operations/summary?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsTrend(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsTrend>(
        `/api/ifood-portal/operations/trend?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsStatuses(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsStatuses>(
        `/api/ifood-portal/operations/statuses?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsByHour(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsByHour>(
        `/api/ifood-portal/operations/by-hour?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsByWeekday(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsByWeekday>(
        `/api/ifood-portal/operations/by-weekday?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsByStore(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsByStore>(
        `/api/ifood-portal/operations/by-store?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsChannels(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsChannels>(
        `/api/ifood-portal/operations/channels?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsDelivery(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsDelivery>(
        `/api/ifood-portal/operations/delivery?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsPayments(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsPayments>(
        `/api/ifood-portal/operations/payments?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsPromotions(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsPromotions>(
        `/api/ifood-portal/operations/promotions?${buildOperationsQuery(params)}`,
      );
    },
    fetchIfoodPortalOperationsOrders(params: IfoodPortalOperationsQueryParams = {}) {
      return apiRequest<IfoodPortalOperationsOrdersPage>(
        `/api/ifood-portal/operations/orders?${buildOperationsQuery(params)}`,
      );
    },

    // --- iFood Portal executive overview (Story 4.3) ---
    fetchIfoodPortalOverviewSummary(params: IfoodPortalOverviewQueryParams) {
      return apiRequest<IfoodPortalOverviewSummary>(
        `/api/ifood-portal/overview/summary?${buildOverviewQuery(params)}`,
      );
    },
    fetchIfoodPortalOverviewTrend(params: IfoodPortalOverviewQueryParams) {
      return apiRequest<IfoodPortalOverviewTrend>(
        `/api/ifood-portal/overview/trend?${buildOverviewQuery(params)}`,
      );
    },
    fetchIfoodPortalOverviewByStore(params: IfoodPortalOverviewQueryParams) {
      return apiRequest<IfoodPortalOverviewByStore>(
        `/api/ifood-portal/overview/by-store?${buildOverviewQuery(params)}`,
      );
    },
    fetchIfoodPortalOverviewAttention(params: IfoodPortalOverviewQueryParams) {
      return apiRequest<IfoodPortalOverviewAttention>(
        `/api/ifood-portal/overview/attention?${buildOverviewQuery(params)}`,
      );
    },

    // --- iFood Portal delivery analytics (Story 7.1) ---
    fetchIfoodPortalDeliveriesAvailability(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesAvailability>(
        `/api/ifood-portal/deliveries/availability?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesSummary(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesSummary>(
        `/api/ifood-portal/deliveries/summary?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesTrend(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesTrend>(
        `/api/ifood-portal/deliveries/trend?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesLogisticProducts(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesLogisticProducts>(
        `/api/ifood-portal/deliveries/logistic-products?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesTypes(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesTypes>(
        `/api/ifood-portal/deliveries/types?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesByHour(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesByHour>(
        `/api/ifood-portal/deliveries/by-hour?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesByWeekday(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesByWeekday>(
        `/api/ifood-portal/deliveries/by-weekday?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesByStore(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesByStore>(
        `/api/ifood-portal/deliveries/by-store?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesDistanceBands(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesDistanceBands>(
        `/api/ifood-portal/deliveries/distance-bands?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesDelays(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesDelays>(
        `/api/ifood-portal/deliveries/delays?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesFees(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesFees>(
        `/api/ifood-portal/deliveries/fees?${buildDeliveriesQuery(params)}`,
      );
    },
    fetchIfoodPortalDeliveriesOrders(params: IfoodPortalDeliveriesQueryParams = {}) {
      return apiRequest<IfoodPortalDeliveriesOrdersPage>(
        `/api/ifood-portal/deliveries/orders?${buildDeliveriesQuery(params)}`,
      );
    },

    // --- iFood Portal promotion analytics (Story 8.1) ---
    fetchIfoodPortalPromotionsAvailability(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsAvailability>(
        `/api/ifood-portal/promotions/availability?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsSummary(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsSummary>(
        `/api/ifood-portal/promotions/summary?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsTrend(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsTrend>(
        `/api/ifood-portal/promotions/trend?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsByStore(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsByStore>(
        `/api/ifood-portal/promotions/by-store?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsTypes(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsTypes>(
        `/api/ifood-portal/promotions/types?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsByHour(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsByHour>(
        `/api/ifood-portal/promotions/by-hour?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsByWeekday(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsByWeekday>(
        `/api/ifood-portal/promotions/by-weekday?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsComparison(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsComparison>(
        `/api/ifood-portal/promotions/comparison?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsFinancialComposition(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsFinancialComposition>(
        `/api/ifood-portal/promotions/financial-composition?${buildPromotionsQuery(params)}`,
      );
    },
    fetchIfoodPortalPromotionsOrders(params: IfoodPortalPromotionsQueryParams) {
      return apiRequest<IfoodPortalPromotionsOrdersPage>(
        `/api/ifood-portal/promotions/orders?${buildPromotionsQuery(params)}`,
      );
    },
  };
}

function buildFinancialQuery(params: IfoodPortalFinancialQueryParams) {
  const query = new URLSearchParams();
  if (params.competence_from) query.set("competence_from", params.competence_from);
  if (params.competence_to) query.set("competence_to", params.competence_to);
  if (params.store_id) query.set("store_id", params.store_id);
  if (params.category) query.set("category", params.category);
  if (params.order_link_status) query.set("order_link_status", params.order_link_status);
  if (params.entry_type) query.set("entry_type", params.entry_type);
  if (params.group_by) query.set("group_by", params.group_by);
  if (params.limit != null) query.set("limit", String(params.limit));
  if (params.offset != null) query.set("offset", String(params.offset));
  return query.toString();
}

function buildCancellationQuery(params: IfoodPortalCancellationQueryParams) {
  const query = new URLSearchParams();
  if (params.ordered_from) query.set("ordered_from", params.ordered_from);
  if (params.ordered_to) query.set("ordered_to", params.ordered_to);
  if (params.store_id) query.set("store_id", params.store_id);
  if (params.cancellation_type) query.set("cancellation_type", params.cancellation_type);
  if (params.match_method) query.set("match_method", params.match_method);
  if (params.is_contestable != null) query.set("is_contestable", String(params.is_contestable));
  if (params.contest_status) query.set("contest_status", params.contest_status);
  if (params.reason) query.set("reason", params.reason);
  if (params.origin) query.set("origin", params.origin);
  if (params.limit != null) query.set("limit", String(params.limit));
  if (params.offset != null) query.set("offset", String(params.offset));
  return query.toString();
}

function buildOperationsQuery(params: IfoodPortalOperationsQueryParams) {
  const query = new URLSearchParams();
  if (params.ordered_from) query.set("ordered_from", params.ordered_from);
  if (params.ordered_to) query.set("ordered_to", params.ordered_to);
  if (params.store_id) query.set("store_id", params.store_id);
  if (params.status) query.set("status", params.status);
  if (params.sales_channel) query.set("sales_channel", params.sales_channel);
  if (params.delivery_type) query.set("delivery_type", params.delivery_type);
  if (params.logistics_product) query.set("logistics_product", params.logistics_product);
  if (params.payment_method) query.set("payment_method", params.payment_method);
  if (params.is_promoted != null) query.set("is_promoted", String(params.is_promoted));
  if (params.is_cancelled != null) query.set("is_cancelled", String(params.is_cancelled));
  if (params.granularity) query.set("granularity", params.granularity);
  if (params.limit != null) query.set("limit", String(params.limit));
  if (params.offset != null) query.set("offset", String(params.offset));
  return query.toString();
}

function buildOverviewQuery(params: IfoodPortalOverviewQueryParams) {
  const query = new URLSearchParams();
  query.set("month_from", params.month_from);
  query.set("month_to", params.month_to);
  if (params.store_id) query.set("store_id", params.store_id);
  return query.toString();
}

function buildDeliveriesQuery(params: IfoodPortalDeliveriesQueryParams) {
  const query = new URLSearchParams();
  if (params.ordered_from) query.set("ordered_from", params.ordered_from);
  if (params.ordered_to) query.set("ordered_to", params.ordered_to);
  if (params.store_id) query.set("store_id", params.store_id);
  if (params.status) query.set("status", params.status);
  if (params.delivery_type) query.set("delivery_type", params.delivery_type);
  if (params.logistics_product) query.set("logistics_product", params.logistics_product);
  if (params.delivery_responsibility) {
    query.set("delivery_responsibility", params.delivery_responsibility);
  }
  if (params.delay_known != null) query.set("delay_known", String(params.delay_known));
  if (params.is_delayed != null) query.set("is_delayed", String(params.is_delayed));
  if (params.has_distance != null) query.set("has_distance", String(params.has_distance));
  if (params.granularity) query.set("granularity", params.granularity);
  if (params.limit != null) query.set("limit", String(params.limit));
  if (params.offset != null) query.set("offset", String(params.offset));
  return query.toString();
}

function buildPromotionsQuery(params: IfoodPortalPromotionsQueryParams) {
  const query = new URLSearchParams();
  query.set("month_from", params.month_from);
  query.set("month_to", params.month_to);
  if (params.store_id) query.set("store_id", params.store_id);
  if (params.status) query.set("status", params.status);
  if (params.is_promoted != null) query.set("is_promoted", String(params.is_promoted));
  if (params.sales_channel) query.set("sales_channel", params.sales_channel);
  if (params.limit != null) query.set("limit", String(params.limit));
  if (params.offset != null) query.set("offset", String(params.offset));
  return query.toString();
}

export function useApiService() {
  const { apiRequest } = useAuth();
  return useMemo(() => createApiService(apiRequest), [apiRequest]);
}
