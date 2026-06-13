from datetime import date

from pydantic import BaseModel


class PeriodResponse(BaseModel):
    start_date: date
    end_date: date


class DashboardOverviewFilters(BaseModel):
    source: str | None
    status: str | None


class DashboardOverviewKpis(BaseModel):
    gross_revenue: float
    net_revenue: float
    commission_total: float
    avg_ticket: float
    orders_count: int
    cancellation_rate: float


class DeliveryPrepKpi(BaseModel):
    reference_date: date
    avg_minutes: float | None = None
    sample_count: int = 0


class DashboardOverviewResponse(BaseModel):
    period: PeriodResponse
    filters: DashboardOverviewFilters
    kpis: DashboardOverviewKpis
    delivery_prep: DeliveryPrepKpi
    updated_at: str


class OrdersSummaryFilters(BaseModel):
    source: str | None


class OrdersSummaryTotals(BaseModel):
    orders_count: int


class StatusDistributionItem(BaseModel):
    status: str
    orders_count: int
    percentage: float


class OrdersTimeseriesItem(BaseModel):
    bucket: str
    orders_count: int


class OrdersWeekdayDistributionItem(BaseModel):
    weekday: int
    label: str
    orders_count: int


class OrdersHourlyDistributionItem(BaseModel):
    hour: int
    orders_count: int


class OrdersSummaryResponse(BaseModel):
    period: PeriodResponse
    group_by: str
    filters: OrdersSummaryFilters
    totals: OrdersSummaryTotals
    status_distribution: list[StatusDistributionItem]
    timeseries: list[OrdersTimeseriesItem]
    weekday_distribution: list[OrdersWeekdayDistributionItem] = []
    hourly_distribution: list[OrdersHourlyDistributionItem] = []


class SalesFilters(BaseModel):
    source: str | None


class SalesBySourceItem(BaseModel):
    source: str
    gross_revenue: float
    net_revenue: float
    commission_total: float
    orders_count: int
    avg_ticket: float


class TopItemByVolume(BaseModel):
    item_name: str
    quantity: float
    growth_pct: float | None = None


class TopItemByRevenue(BaseModel):
    item_name: str
    revenue: float
    quantity: float | None = None
    growth_pct: float | None = None


class SalesAnalyticsResponse(BaseModel):
    period: PeriodResponse
    filters: SalesFilters
    sales_by_source: list[SalesBySourceItem]
    top_items_by_volume: list[TopItemByVolume]
    top_items_by_revenue: list[TopItemByRevenue]


class RevenueByPeriodItem(BaseModel):
    bucket: str
    gross_revenue: float
    orders_count: int


class RevenueByPeriodResponse(BaseModel):
    period: PeriodResponse
    group_by: str
    filters: OrdersSummaryFilters
    series: list[RevenueByPeriodItem]


class RevenueByMonthItem(BaseModel):
    month: str
    gross_revenue: float
    is_current_month: bool


class RevenueByMonthResponse(BaseModel):
    months: int
    filters: OrdersSummaryFilters
    series: list[RevenueByMonthItem]


class CancellationsFilters(BaseModel):
    source: str | None


class CancellationsSummary(BaseModel):
    cancelled_orders: int
    total_orders: int
    cancellation_rate: float
    gross_lost_value: float


class CancellationsTimeseriesItem(BaseModel):
    bucket: str
    cancelled_orders: int
    total_orders: int
    cancellation_rate: float
    gross_lost_value: float


class CancellationsBySourceItem(BaseModel):
    source: str
    cancelled_orders: int
    cancellation_rate: float
    gross_lost_value: float


class CancellationsAnalyticsResponse(BaseModel):
    period: PeriodResponse
    filters: CancellationsFilters
    summary: CancellationsSummary
    timeseries: list[CancellationsTimeseriesItem]
    by_source: list[CancellationsBySourceItem]


class PerformanceFilters(BaseModel):
    source: str | None
    hour_from: int | None
    hour_to: int | None


class PerformanceStatusSnapshotItem(BaseModel):
    status: str
    orders_count: int


class PerformanceHourlyDistributionItem(BaseModel):
    hour: int
    orders_count: int


class PerformanceSourceMixItem(BaseModel):
    source: str
    orders_count: int
    percentage: float


class PerformanceAnalyticsResponse(BaseModel):
    period: PeriodResponse
    filters: PerformanceFilters
    status_snapshot: list[PerformanceStatusSnapshotItem]
    hourly_distribution: list[PerformanceHourlyDistributionItem]
    source_mix: list[PerformanceSourceMixItem]
    delivery_avg_prep_minutes_today: float | None = None
    delivery_prep_sample_count_today: int = 0
