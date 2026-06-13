from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reporting_timezone import REPORT_TZ, resolve_analytics_period, today_local_date
from app.integrations.food_delivery.notes_parser import parse_origin_from_notes
from app.integrations.food_delivery.utils import compute_delivery_timing_fields
from app.models.delivery import DeliveryORM
from app.repositories.delivery_repository import DeliveryRepository

LogisticsOriginMode = Literal["all", "none", "exact"]


def normalize_logistics_origin_filter(origin_source: str | None) -> tuple[LogisticsOriginMode, str | None]:
    """Maps query param origin_source to a safe filter: all | none (NULL/blank) | exact (ifood, accon, goomer)."""
    if origin_source is None or not str(origin_source).strip():
        return ("all", None)
    s = str(origin_source).strip().lower()
    if s == "none":
        return ("none", None)
    if s == "acco":
        s = "accon"
    if s in ("ifood", "accon", "goomer"):
        return ("exact", s)
    return ("all", None)


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except Exception:
            return Decimal("0")
    return Decimal("0")


def _parse_datetime(value: Any) -> datetime | None:
    """Interpreta ISO 8601 da Foody; naive = America/Sao_Paulo; persiste instante em UTC."""
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=REPORT_TZ)
    return dt.astimezone(UTC)


def _parse_delivery_due_at_from_payload(payload: dict[str, Any]) -> datetime | None:
    """deliveryDueDate (preferencial) ou deliveryDate (fallback histórico Foody)."""
    return _parse_datetime(
        payload.get("deliveryDueDate")
        or payload.get("deliveryDueAt")
        or payload.get("deliveryDate")
    )


def _str_or_none(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _merge_foody_courier_dict(order_courier: dict[str, Any], tracking: Any) -> dict[str, Any]:
    merged = dict(order_courier) if order_courier else {}
    if not isinstance(tracking, dict):
        return merged
    track_courier = tracking.get("courier")
    if not isinstance(track_courier, dict):
        return merged
    for key, val in track_courier.items():
        if key not in merged or not _str_or_none(merged.get(key)):
            if _str_or_none(val) is not None:
                merged[key] = val
    return merged


def _pick_courier_field(courier: dict[str, Any], payload: dict[str, Any], *, foody_keys: tuple[str, ...], legacy_keys: tuple[str, ...], root_key: str) -> str | None:
    for key in foody_keys:
        v = _str_or_none(courier.get(key))
        if v:
            return v
    for key in legacy_keys:
        v = _str_or_none(courier.get(key))
        if v:
            return v
    return _str_or_none(payload.get(root_key))


class DeliveryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = DeliveryRepository(session)

    async def upsert_foody_delivery(
        self,
        *,
        tenant_id: str,
        payload: dict[str, Any],
        delivery_class: int = 1,
        commit: bool = True,
    ) -> DeliveryORM | None:
        delivery = await self._upsert_foody_delivery_row(
            tenant_id=tenant_id,
            payload=payload,
            delivery_class=delivery_class,
        )
        if delivery is not None and commit:
            await self.session.commit()
        return delivery

    async def upsert_foody_deliveries_batch(
        self,
        *,
        tenant_id: str,
        payloads: list[dict[str, Any]],
    ) -> tuple[int, int]:
        """Upsert em lote com um commit; retorna (linhas_api, linhas_persistidas)."""
        persisted = 0
        for payload in payloads:
            if not isinstance(payload, dict):
                continue
            row = await self._upsert_foody_delivery_row(tenant_id=tenant_id, payload=payload)
            if row is not None:
                persisted += 1
        if persisted:
            await self.session.commit()
        return len(payloads), persisted

    async def _upsert_foody_delivery_row(
        self,
        *,
        tenant_id: str,
        payload: dict[str, Any],
        delivery_class: int = 1,
    ) -> DeliveryORM | None:
        foody_uid = str(payload.get("uid") or payload.get("id") or "").strip()
        if not foody_uid:
            return None
        foody_id = str(payload.get("id") or foody_uid).strip()

        notes = str(payload.get("notes") or "")
        origin_source, origin_external_id = parse_origin_from_notes(notes)
        source_data = self._build_payload_data(
            foody_uid=foody_uid,
            foody_id=foody_id,
            payload=payload,
            origin_source=origin_source,
            origin_external_id=origin_external_id,
        )
        source_data["origin_order_id"] = await self.try_match_origin_order(
            tenant_id=tenant_id,
            origin_source=origin_source,
            origin_external_id=origin_external_id,
        )

        expected_at, on_time = await compute_delivery_timing_fields(
            self.session,
            order_date=source_data["created_at"],
            collection_point=source_data.get("collection_point"),
            delivery_point=source_data.get("delivery_address"),
            delivered_at=source_data.get("delivered_at"),
            delivery_class=delivery_class,
        )
        source_data["expected_delivery_time"] = expected_at
        source_data["on_time"] = on_time

        existing = await self.repository.get_by_foody_uid(tenant_id=tenant_id, foody_uid=foody_uid)
        if existing is None:
            return await self.repository.create_delivery(tenant_id=tenant_id, payload=source_data)
        return await self.repository.update_delivery(delivery=existing, payload=source_data)

    async def try_match_origin_order(
        self,
        *,
        tenant_id: str,
        origin_source: str | None,
        origin_external_id: str | None,
    ) -> str | None:
        return await self.repository.find_origin_order_id(
            tenant_id=tenant_id,
            origin_source=origin_source,
            origin_external_id=origin_external_id,
        )

    async def get_logistics_overview(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        origin_source: str | None = None,
    ) -> dict[str, Any]:
        resolved_start, resolved_end, start_dt, end_dt = self._resolve_period(start_date, end_date)
        today = today_local_date()
        today_start = datetime.combine(today, time.min, tzinfo=REPORT_TZ).astimezone(UTC)
        today_end = today_start + timedelta(days=1)
        origin_mode, origin_value = normalize_logistics_origin_filter(origin_source)
        raw = await self.repository.get_logistics_overview(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            today_start=today_start,
            today_end=today_end,
            origin_mode=origin_mode,
            origin_value=origin_value,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "kpis": {
                "on_time_count": raw["on_time_count"],
                "off_time_count": raw["off_time_count"],
                "avg_bench_minutes": round(raw["avg_bench_minutes"], 1),
                "avg_delivery_minutes": round(raw["avg_delivery_minutes"], 1),
                "avg_total_minutes": round(raw["avg_total_minutes"], 1),
                "in_progress_now": raw["in_progress_now"],
            },
            "updated_at": datetime.now(UTC),
        }

    async def get_courier_ranking(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        origin_source: str | None = None,
    ) -> dict[str, Any]:
        resolved_start, resolved_end, start_dt, end_dt = self._resolve_period(start_date, end_date)
        origin_mode, origin_value = normalize_logistics_origin_filter(origin_source)
        rows = await self.repository.get_courier_ranking(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            origin_mode=origin_mode,
            origin_value=origin_value,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "couriers": [
                {
                    "courier_name": row["courier_name"],
                    "total_entregas": row["total_entregas"],
                    "total_deliveries": row["total_deliveries"],
                    "in_progress": row["in_progress"],
                    "avg_accept_minutes": round(row["avg_accept_minutes"], 2)
                    if row["avg_accept_minutes"] is not None
                    else None,
                    "avg_delivery_minutes": round(row["avg_delivery_minutes"], 2)
                    if row["avg_delivery_minutes"] is not None
                    else None,
                    "avg_total_minutes": round(row["avg_total_minutes"], 2)
                    if row["avg_total_minutes"] is not None
                    else None,
                }
                for row in rows
            ],
        }

    async def get_logistics_dashboard_kpis(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> dict[str, Any]:
        _resolved_start, _resolved_end, start_dt, end_dt = self._resolve_period(start_date, end_date)
        raw = await self.repository.get_dashboard_kpis(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            goal_minutes=15.0,
        )
        avg = raw["avg_delivery_minutes"]
        return {
            "avg_delivery_minutes": round(avg, 1) if avg is not None else 0.0,
            "below_goal_count": raw["below_goal_count"],
            "below_goal_pct": round(raw["below_goal_pct"], 1),
            "above_goal_count": raw["above_goal_count"],
            "above_goal_pct": round(raw["above_goal_pct"], 1),
            "total_deliveries": raw["total_deliveries"],
            "goal_minutes": raw["goal_minutes"],
        }

    async def get_delivery_performance(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        origin_source: str | None = None,
    ) -> dict[str, Any]:
        resolved_start, resolved_end, start_dt, end_dt = self._resolve_period(start_date, end_date)
        origin_mode, origin_value = normalize_logistics_origin_filter(origin_source)
        raw = await self.repository.get_delivery_performance(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            origin_mode=origin_mode,
            origin_value=origin_value,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            **raw,
        }

    async def list_deliveries(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        status: str | None,
        courier_name: str | None,
        origin_source: str | None,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        resolved_start, resolved_end, start_dt, end_dt = self._resolve_period(start_date, end_date)
        origin_mode, origin_value = normalize_logistics_origin_filter(origin_source)
        in_progress = bool(status and status.strip().lower() == "in_progress")
        total, rows = await self.repository.list_deliveries(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            status=status,
            courier_name=courier_name,
            origin_mode=origin_mode,
            origin_value=origin_value,
            page=page,
            page_size=page_size,
            in_progress_only=in_progress,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
            },
            "deliveries": [self._serialize_delivery(row) for row in rows],
        }

    @staticmethod
    def _resolve_period(start_date: date | None, end_date: date | None) -> tuple[date, date, datetime, datetime]:
        return resolve_analytics_period(start_date, end_date)

    @staticmethod
    def _build_payload_data(
        *,
        foody_uid: str,
        foody_id: str,
        payload: dict[str, Any],
        origin_source: str | None,
        origin_external_id: str | None,
    ) -> dict[str, Any]:
        order_courier = payload.get("courier") if isinstance(payload.get("courier"), dict) else {}
        courier = _merge_foody_courier_dict(order_courier, payload.get("tracking"))
        customer = payload.get("customer") if isinstance(payload.get("customer"), dict) else {}
        delivery_point = payload.get("deliveryPoint")
        if not isinstance(delivery_point, dict):
            delivery_point = payload.get("deliveryAddress") if isinstance(payload.get("deliveryAddress"), dict) else {}
        if not delivery_point:
            legacy_address = payload.get("address")
            delivery_point = legacy_address if isinstance(legacy_address, dict) else {}
        delivery_address = delivery_point
        collection_point = payload.get("collectionPoint")
        if not isinstance(collection_point, dict):
            collection_point = {}

        created_at = _parse_datetime(payload.get("date")) or _parse_datetime(payload.get("createdAt")) or datetime.now(UTC)
        ready_at = _parse_datetime(payload.get("readyDate") or payload.get("readyAt"))
        dispatched_at = _parse_datetime(
            payload.get("despatchDate")
            or payload.get("dispatchedDate")
            or payload.get("dispatchedAt")
        )
        accepted_at = _parse_datetime(
            payload.get("acceptanceDate")
            or payload.get("acceptance_date")
            or payload.get("acceptedDate")
            or payload.get("acceptedAt")
        )
        collected_at = _parse_datetime(payload.get("collectedDate") or payload.get("collectedAt"))
        delivered_at = _parse_datetime(
            payload.get("deliveredDate")
            or payload.get("deliveredAt")
            or payload.get("deliveryDate")
            or payload.get("closedDate")
        )
        due_at = _parse_datetime(payload.get("dueDate") or payload.get("dueAt"))
        delivery_due_at = _parse_delivery_due_at_from_payload(payload)

        return {
            "foody_uid": foody_uid,
            "foody_id": foody_id,
            "origin_source": origin_source,
            "origin_external_id": origin_external_id,
            "status": str(payload.get("status") or "open").strip().lower(),
            "courier_name": _pick_courier_field(
                courier,
                payload,
                foody_keys=("courierName",),
                legacy_keys=("name", "Name"),
                root_key="courierName",
            ),
            "courier_phone": _pick_courier_field(
                courier,
                payload,
                foody_keys=("courierPhone",),
                legacy_keys=("phone", "Phone"),
                root_key="courierPhone",
            ),
            "courier_type": _pick_courier_field(
                courier,
                payload,
                foody_keys=("courierType",),
                legacy_keys=("type", "Type"),
                root_key="courierType",
            ),
            "delivery_fee": _to_decimal(payload.get("deliveryFee")),
            "courier_fee": _to_decimal(payload.get("courierFee")),
            "payment_method": str(payload.get("paymentMethod") or "").strip() or None,
            "customer_name": str(customer.get("name") or payload.get("customerName") or "").strip() or None,
            "customer_phone": str(customer.get("phone") or payload.get("customerPhone") or "").strip() or None,
            "delivery_address": delivery_address,
            "collection_point": collection_point,
            "raw_payload": payload,
            "created_at": created_at,
            "ready_at": ready_at,
            "dispatched_at": dispatched_at,
            "accepted_at": accepted_at,
            "collected_at": collected_at,
            "delivered_at": delivered_at,
            "due_at": due_at,
            "delivery_due_at": delivery_due_at,
        }

    @staticmethod
    def _serialize_delivery(row: DeliveryORM) -> dict[str, Any]:
        return {
            "id": row.id,
            "foody_uid": row.foody_uid,
            "foody_id": row.foody_id,
            "origin_source": row.origin_source,
            "origin_external_id": row.origin_external_id,
            "origin_order_id": row.origin_order_id,
            "status": row.status,
            "courier_name": row.courier_name,
            "courier_phone": row.courier_phone,
            "courier_type": row.courier_type,
            "delivery_fee": float(row.delivery_fee or 0),
            "courier_fee": float(row.courier_fee or 0),
            "payment_method": row.payment_method,
            "customer_name": row.customer_name,
            "customer_phone": row.customer_phone,
            "delivery_address": row.delivery_address,
            "collection_point": row.collection_point,
            "created_at": row.created_at,
            "ready_at": row.ready_at,
            "dispatched_at": row.dispatched_at,
            "accepted_at": row.accepted_at,
            "collected_at": row.collected_at,
            "delivered_at": row.delivered_at,
            "due_at": row.due_at,
            "delivery_due_at": row.delivery_due_at,
            "expected_delivery_time": row.expected_delivery_time,
            "on_time": row.on_time,
            "updated_at": row.updated_at,
        }
