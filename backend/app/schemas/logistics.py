from datetime import date, datetime

from pydantic import BaseModel


class LogisticsOverviewKpisResponse(BaseModel):
    on_time_count: int
    off_time_count: int
    avg_bench_minutes: float
    avg_delivery_minutes: float
    avg_total_minutes: float
    in_progress_now: int


class LogisticsOverviewResponse(BaseModel):
    period: dict[str, date]
    kpis: LogisticsOverviewKpisResponse
    updated_at: datetime


class CourierRankingItemResponse(BaseModel):
    courier_name: str
    total_entregas: int
    total_deliveries: int
    in_progress: int
    avg_total_minutes: float | None = None
    avg_accept_minutes: float | None = None
    avg_delivery_minutes: float | None = None


class CourierRankingResponse(BaseModel):
    period: dict[str, date]
    couriers: list[CourierRankingItemResponse]


class LogisticsDashboardKpisResponse(BaseModel):
    avg_delivery_minutes: float
    below_goal_count: int
    below_goal_pct: float
    above_goal_count: int
    above_goal_pct: float
    total_deliveries: int
    goal_minutes: int = 15


class DeliveryPerformanceResponse(BaseModel):
    total_deliveries: int
    on_time_count: int
    on_time_percentage: float
    average_delay_minutes: float

    class Config:
        from_attributes = True


class DeliveryListItemResponse(BaseModel):
    id: str
    foody_uid: str
    foody_id: str
    origin_source: str | None
    origin_external_id: str | None
    origin_order_id: str | None
    status: str
    courier_name: str | None
    courier_phone: str | None
    courier_type: str | None
    delivery_fee: float
    courier_fee: float
    payment_method: str | None
    customer_name: str | None
    customer_phone: str | None
    delivery_address: dict
    collection_point: dict
    created_at: datetime
    ready_at: datetime | None
    dispatched_at: datetime | None
    accepted_at: datetime | None
    collected_at: datetime | None
    delivered_at: datetime | None
    due_at: datetime | None
    expected_delivery_time: datetime | None
    on_time: bool | None
    updated_at: datetime


class LogisticsDeliveriesPaginationResponse(BaseModel):
    page: int
    page_size: int
    total: int


class LogisticsDeliveriesResponse(BaseModel):
    period: dict[str, date]
    pagination: LogisticsDeliveriesPaginationResponse
    deliveries: list[DeliveryListItemResponse]
