from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, case, extract, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reporting_timezone import REPORT_TZ_NAME
from app.models.delivery import DeliveryORM
from app.models.order import OrderORM

_LOGISTICS_ORIGIN_SQL = """
AND (
  :origin_mode = 'all'
  OR (
    :origin_mode = 'none'
    AND (origin_source IS NULL OR TRIM(origin_source) = '')
  )
  OR (
    :origin_mode = 'exact'
    AND origin_source = :origin_value
  )
)
"""

# deliveryDueDate (fim da entrega); fallback deliveryDate para histórico Foody.
_SQL_DELIVERY_DUE_AT = """
COALESCE(
  delivery_due_at,
  CASE
    WHEN NULLIF(TRIM(raw_payload->>'deliveryDueDate'), '') IS NOT NULL
    THEN (NULLIF(TRIM(raw_payload->>'deliveryDueDate'), ''))::timestamptz
    ELSE NULL
  END,
  CASE
    WHEN NULLIF(TRIM(raw_payload->>'deliveryDate'), '') IS NOT NULL
    THEN (NULLIF(TRIM(raw_payload->>'deliveryDate'), ''))::timestamptz
    ELSE NULL
  END
)
"""

_SQL_COLLECTED_AT = """
COALESCE(
  collected_at,
  CASE
    WHEN NULLIF(TRIM(raw_payload->>'collectedDate'), '') IS NOT NULL
    THEN (NULLIF(TRIM(raw_payload->>'collectedDate'), ''))::timestamptz
    ELSE NULL
  END,
  CASE
    WHEN NULLIF(TRIM(raw_payload->>'collectedAt'), '') IS NOT NULL
    THEN (NULLIF(TRIM(raw_payload->>'collectedAt'), ''))::timestamptz
    ELSE NULL
  END
)
"""

_IN_PROGRESS_STATUSES = ("open", "ready", "dispatched", "accepted", "ongoing")


class DeliveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_foody_uid(self, *, tenant_id: str, foody_uid: str) -> DeliveryORM | None:
        result = await self.session.execute(
            select(DeliveryORM)
            .where(DeliveryORM.tenant_id == tenant_id)
            .where(DeliveryORM.foody_uid == foody_uid)
        )
        return result.scalar_one_or_none()

    async def list_existing_foody_uids(self, *, tenant_id: str, uids: list[str]) -> list[str]:
        if not uids:
            return []
        result = await self.session.execute(
            select(DeliveryORM.foody_uid).where(DeliveryORM.tenant_id == tenant_id).where(DeliveryORM.foody_uid.in_(uids))
        )
        return sorted({str(row) for row in result.scalars().all() if row})

    async def create_delivery(self, *, tenant_id: str, payload: dict[str, Any]) -> DeliveryORM:
        now = datetime.now(UTC)
        row = DeliveryORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            foody_uid=payload["foody_uid"],
            foody_id=payload["foody_id"],
            origin_source=payload.get("origin_source"),
            origin_external_id=payload.get("origin_external_id"),
            origin_order_id=payload.get("origin_order_id"),
            status=payload["status"],
            courier_name=payload.get("courier_name"),
            courier_phone=payload.get("courier_phone"),
            courier_type=payload.get("courier_type"),
            delivery_fee=payload.get("delivery_fee", 0),
            courier_fee=payload.get("courier_fee", 0),
            payment_method=payload.get("payment_method"),
            customer_name=payload.get("customer_name"),
            customer_phone=payload.get("customer_phone"),
            delivery_address=payload.get("delivery_address") or {},
            collection_point=payload.get("collection_point") or {},
            raw_payload=payload.get("raw_payload") or {},
            created_at=payload["created_at"],
            ready_at=payload.get("ready_at"),
            dispatched_at=payload.get("dispatched_at"),
            accepted_at=payload.get("accepted_at"),
            collected_at=payload.get("collected_at"),
            delivered_at=payload.get("delivered_at"),
            due_at=payload.get("due_at"),
            delivery_due_at=payload.get("delivery_due_at"),
            expected_delivery_time=payload.get("expected_delivery_time"),
            on_time=payload.get("on_time"),
            updated_at=now,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def update_delivery(self, *, delivery: DeliveryORM, payload: dict[str, Any]) -> DeliveryORM:
        delivery.foody_id = payload["foody_id"]
        delivery.origin_source = payload.get("origin_source")
        delivery.origin_external_id = payload.get("origin_external_id")
        delivery.origin_order_id = payload.get("origin_order_id")
        delivery.status = payload["status"]
        delivery.courier_name = payload.get("courier_name")
        delivery.courier_phone = payload.get("courier_phone")
        delivery.courier_type = payload.get("courier_type")
        delivery.delivery_fee = payload.get("delivery_fee", 0)
        delivery.courier_fee = payload.get("courier_fee", 0)
        delivery.payment_method = payload.get("payment_method")
        delivery.customer_name = payload.get("customer_name")
        delivery.customer_phone = payload.get("customer_phone")
        delivery.delivery_address = payload.get("delivery_address") or {}
        delivery.collection_point = payload.get("collection_point") or {}
        delivery.raw_payload = payload.get("raw_payload") or {}
        delivery.created_at = payload["created_at"]
        delivery.ready_at = payload.get("ready_at")
        delivery.dispatched_at = payload.get("dispatched_at")
        delivery.accepted_at = payload.get("accepted_at")
        delivery.collected_at = payload.get("collected_at")
        delivery.delivered_at = payload.get("delivered_at")
        delivery.due_at = payload.get("due_at")
        delivery.delivery_due_at = payload.get("delivery_due_at")
        delivery.expected_delivery_time = payload.get("expected_delivery_time")
        delivery.on_time = payload.get("on_time")
        delivery.updated_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(delivery)
        return delivery

    async def find_origin_order_id(
        self,
        *,
        tenant_id: str,
        origin_source: str | None,
        origin_external_id: str | None,
    ) -> str | None:
        if not origin_source or not origin_external_id:
            return None
        result = await self.session.execute(
            select(OrderORM.id)
            .where(OrderORM.tenant_id == tenant_id)
            .where(OrderORM.source == origin_source)
            .where(OrderORM.external_id == origin_external_id)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_logistics_overview(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        today_start: datetime,
        today_end: datetime,
        origin_mode: str = "all",
        origin_value: str | None = None,
    ) -> dict[str, Any]:
        del today_start, today_end  # timezone-aware today is computed in SQL (America/Sao_Paulo)
        params: dict[str, Any] = {
            "tenant_id": tenant_id,
            "start_dt": start_dt,
            "end_dt": end_dt,
            "origin_mode": origin_mode,
            "origin_value": origin_value or "",
            "report_tz": REPORT_TZ_NAME,
        }
        total_today = await self.session.execute(
            text(
                f"""
                SELECT
                    COUNT(*) FILTER (
                        WHERE on_time IS TRUE
                          AND delivered_at IS NOT NULL
                          AND expected_delivery_time IS NOT NULL
                    ) AS on_time_count,
                    COUNT(*) FILTER (
                        WHERE on_time IS FALSE
                          AND delivered_at IS NOT NULL
                          AND expected_delivery_time IS NOT NULL
                    ) AS off_time_count,
                    AVG(EXTRACT(EPOCH FROM (dispatched_at - ready_at)) / 60.0) FILTER (
                        WHERE dispatched_at IS NOT NULL
                          AND ready_at IS NOT NULL
                          AND dispatched_at >= ready_at
                    ) AS avg_bench_minutes,
                    AVG(
                        EXTRACT(EPOCH FROM (({_SQL_DELIVERY_DUE_AT}) - ({_SQL_COLLECTED_AT}))) / 60.0
                    ) FILTER (
                        WHERE ({_SQL_DELIVERY_DUE_AT}) IS NOT NULL
                          AND ({_SQL_COLLECTED_AT}) IS NOT NULL
                          AND ({_SQL_DELIVERY_DUE_AT}) >= ({_SQL_COLLECTED_AT})
                    ) AS avg_delivery_minutes,
                    AVG(
                        EXTRACT(EPOCH FROM (({_SQL_DELIVERY_DUE_AT}) - created_at)) / 60.0
                    ) FILTER (
                        WHERE ({_SQL_DELIVERY_DUE_AT}) IS NOT NULL
                    ) AS avg_total_minutes
                FROM deliveries
                WHERE tenant_id = :tenant_id
                  AND created_at >= :start_dt
                  AND created_at < :end_dt
                  {_LOGISTICS_ORIGIN_SQL}
                """
            ),
            params,
        )
        in_progress_now = await self.session.execute(
            text(
                f"""
                SELECT COUNT(id) AS in_progress_now
                FROM deliveries
                WHERE tenant_id = :tenant_id
                  AND LOWER(status) IN ('open', 'ready', 'dispatched', 'accepted', 'ongoing')
                  {_LOGISTICS_ORIGIN_SQL}
                """
            ),
            params,
        )

        kpi_row = total_today.one()

        return {
            "on_time_count": int(kpi_row.on_time_count or 0),
            "off_time_count": int(kpi_row.off_time_count or 0),
            "avg_bench_minutes": float(kpi_row.avg_bench_minutes or 0),
            "avg_delivery_minutes": float(kpi_row.avg_delivery_minutes or 0),
            "avg_total_minutes": float(kpi_row.avg_total_minutes or 0),
            "in_progress_now": int(in_progress_now.scalar() or 0),
        }

    async def get_courier_ranking(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        origin_mode: str = "all",
        origin_value: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "tenant_id": tenant_id,
            "start_dt": start_dt,
            "end_dt": end_dt,
            "origin_mode": origin_mode,
            "origin_value": origin_value or "",
        }
        stmt = text(
            f"""
            SELECT
                courier_name,
                COUNT(*) AS total_entregas,
                COUNT(*) FILTER (
                    WHERE LOWER(status) IN ('open', 'ready', 'dispatched', 'accepted', 'ongoing')
                ) AS in_progress,
                COUNT(*) FILTER (WHERE delivered_at IS NOT NULL) AS total_deliveries,
                AVG(
                    EXTRACT(EPOCH FROM (({_SQL_COLLECTED_AT}) - dispatched_at)) / 60.0
                ) FILTER (
                    WHERE ({_SQL_COLLECTED_AT}) IS NOT NULL
                      AND dispatched_at IS NOT NULL
                      AND ({_SQL_COLLECTED_AT}) >= dispatched_at
                ) AS avg_accept_minutes,
                AVG(
                    EXTRACT(EPOCH FROM (({_SQL_DELIVERY_DUE_AT}) - ({_SQL_COLLECTED_AT}))) / 60.0
                ) FILTER (
                    WHERE ({_SQL_DELIVERY_DUE_AT}) IS NOT NULL
                      AND ({_SQL_COLLECTED_AT}) IS NOT NULL
                      AND ({_SQL_DELIVERY_DUE_AT}) >= ({_SQL_COLLECTED_AT})
                ) AS avg_delivery_minutes,
                AVG(
                    EXTRACT(EPOCH FROM (({_SQL_DELIVERY_DUE_AT}) - created_at)) / 60.0
                ) FILTER (
                    WHERE ({_SQL_DELIVERY_DUE_AT}) IS NOT NULL
                ) AS avg_total_minutes
            FROM deliveries
            WHERE tenant_id = :tenant_id
              AND courier_name IS NOT NULL
              AND TRIM(courier_name) <> ''
              AND created_at >= :start_dt
              AND created_at < :end_dt
              {_LOGISTICS_ORIGIN_SQL}
            GROUP BY courier_name
            HAVING COUNT(*) > 0
            ORDER BY COUNT(*) DESC, courier_name ASC
            """
        )
        rows = (await self.session.execute(stmt, params)).all()
        return [
            {
                "courier_name": str(row.courier_name),
                "total_entregas": int(row.total_entregas or 0),
                "total_deliveries": int(row.total_deliveries or 0),
                "in_progress": int(row.in_progress or 0),
                "avg_accept_minutes": float(row.avg_accept_minutes) if row.avg_accept_minutes is not None else None,
                "avg_delivery_minutes": float(row.avg_delivery_minutes) if row.avg_delivery_minutes is not None else None,
                "avg_total_minutes": float(row.avg_total_minutes) if row.avg_total_minutes is not None else None,
            }
            for row in rows
        ]

    async def get_dashboard_kpis(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        goal_minutes: float = 15.0,
    ) -> dict[str, Any]:
        """Métricas agregadas de tempo despacho → entrega (apenas entregas finalizadas com ambos timestamps)."""
        params: dict[str, Any] = {
            "tenant_id": tenant_id,
            "start_dt": start_dt,
            "end_dt": end_dt,
            "goal": goal_minutes,
        }
        stmt = text(
            """
            SELECT
                AVG(EXTRACT(EPOCH FROM (delivered_at - dispatched_at)) / 60.0) AS avg_delivery_minutes,
                COUNT(*) FILTER (
                    WHERE EXTRACT(EPOCH FROM (delivered_at - dispatched_at)) / 60.0 <= :goal
                ) AS below_goal_count,
                COUNT(*) FILTER (
                    WHERE EXTRACT(EPOCH FROM (delivered_at - dispatched_at)) / 60.0 > :goal
                ) AS above_goal_count,
                COUNT(*)::bigint AS total_deliveries
            FROM deliveries
            WHERE tenant_id = :tenant_id
              AND delivered_at IS NOT NULL
              AND dispatched_at IS NOT NULL
              AND created_at >= :start_dt
              AND created_at < :end_dt
            """
        )
        row = (await self.session.execute(stmt, params)).one()
        total = int(row.total_deliveries or 0)
        below = int(row.below_goal_count or 0)
        above = int(row.above_goal_count or 0)
        avg = float(row.avg_delivery_minutes) if row.avg_delivery_minutes is not None else None
        below_pct = (100.0 * below / total) if total else 0.0
        above_pct = (100.0 * above / total) if total else 0.0
        return {
            "avg_delivery_minutes": avg,
            "below_goal_count": below,
            "below_goal_pct": below_pct,
            "above_goal_count": above,
            "above_goal_pct": above_pct,
            "total_deliveries": total,
            "goal_minutes": int(goal_minutes),
        }

    async def get_delivery_performance(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        origin_mode: str = "all",
        origin_value: str | None = None,
    ) -> dict[str, Any]:
        filters: list[Any] = [
            DeliveryORM.tenant_id == tenant_id,
            DeliveryORM.delivered_at.isnot(None),
            DeliveryORM.expected_delivery_time.isnot(None),
            DeliveryORM.created_at >= start_dt,
            DeliveryORM.created_at < end_dt,
        ]
        if origin_mode == "none":
            filters.append(
                or_(
                    DeliveryORM.origin_source.is_(None),
                    func.trim(DeliveryORM.origin_source) == "",
                )
            )
        elif origin_mode == "exact" and origin_value:
            filters.append(DeliveryORM.origin_source == origin_value)

        result = await self.session.execute(
            select(
                func.count().label("total"),
                func.sum(case((DeliveryORM.on_time.is_(True), 1), else_=0)).label("on_time_count"),
                func.avg(
                    extract("epoch", DeliveryORM.delivered_at - DeliveryORM.expected_delivery_time) / 60
                ).label("avg_delay_minutes"),
            ).where(*filters)
        )
        row = result.one()
        total = int(row.total or 0)
        on_time_count = int(row.on_time_count or 0)
        avg_delay = float(row.avg_delay_minutes or 0)
        return {
            "total_deliveries": total,
            "on_time_count": on_time_count,
            "on_time_percentage": round(100.0 * on_time_count / total, 2) if total > 0 else 0.0,
            "average_delay_minutes": round(avg_delay, 2),
        }

    async def list_deliveries(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        status: str | None,
        courier_name: str | None,
        origin_mode: str = "all",
        origin_value: str | None = None,
        page: int,
        page_size: int,
        in_progress_only: bool = False,
    ) -> tuple[int, list[DeliveryORM]]:
        filters: list[Any] = [DeliveryORM.tenant_id == tenant_id]
        if not in_progress_only:
            filters.extend(
                [
                    DeliveryORM.created_at >= start_dt,
                    DeliveryORM.created_at < end_dt,
                ]
            )
        if in_progress_only:
            filters.append(func.lower(DeliveryORM.status).in_(_IN_PROGRESS_STATUSES))
        elif status:
            filters.append(DeliveryORM.status == status)
        if courier_name:
            filters.append(DeliveryORM.courier_name == courier_name)
        if origin_mode == "none":
            filters.append(
                or_(
                    DeliveryORM.origin_source.is_(None),
                    func.trim(DeliveryORM.origin_source) == "",
                )
            )
        elif origin_mode == "exact" and origin_value:
            filters.append(DeliveryORM.origin_source == origin_value)

        total_stmt = select(func.count(DeliveryORM.id)).where(and_(*filters))
        rows_stmt = (
            select(DeliveryORM)
            .where(and_(*filters))
            .order_by(DeliveryORM.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = int((await self.session.execute(total_stmt)).scalar() or 0)
        rows = list((await self.session.execute(rows_stmt)).scalars().all())
        return total, rows
