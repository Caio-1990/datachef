"""Agregações SQL — entregas iFood Portal (Story 7.1). Fonte: ifood_portal_orders."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.services.ifood_portal_delivery_formulas import NOT_INFORMED_LABEL


class IfoodPortalDeliveryAnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _clauses(
        self,
        *,
        tenant_id: str,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        status: str | None = None,
        delivery_type: str | None = None,
        logistics_product: str | None = None,
        delivery_responsibility: str | None = None,
        delay_known: bool | None = None,
        is_delayed: bool | None = None,
        has_distance: bool | None = None,
    ) -> list[Any]:
        O = IfoodPortalOrderORM
        clauses: list[Any] = [O.tenant_id == tenant_id]
        if ordered_from is not None:
            clauses.append(O.ordered_at >= ordered_from)
        if ordered_to is not None:
            clauses.append(O.ordered_at <= ordered_to)
        if store_ids is not None:
            if len(store_ids) == 0:
                clauses.append(O.store_id == "__none__")
            else:
                clauses.append(O.store_id.in_(store_ids))
        if status:
            clauses.append(O.status == status)
        if delivery_type:
            if delivery_type == "__none__":
                clauses.append(or_(O.delivery_type.is_(None), O.delivery_type == ""))
            else:
                clauses.append(O.delivery_type == delivery_type)
        if logistics_product:
            if logistics_product == "__none__":
                clauses.append(or_(O.logistics_product.is_(None), O.logistics_product == ""))
            else:
                clauses.append(O.logistics_product == logistics_product)
        if delivery_responsibility == "own":
            clauses.append(
                and_(
                    O.logistics_product.is_not(None),
                    func.upper(O.logistics_product).like("%PROPRIA%"),
                )
            )
        elif delivery_responsibility == "ifood":
            clauses.append(
                and_(
                    O.logistics_product.is_not(None),
                    ~func.upper(O.logistics_product).like("%PROPRIA%"),
                )
            )
        elif delivery_responsibility == "unknown":
            clauses.append(or_(O.logistics_product.is_(None), O.logistics_product == ""))
        if delay_known is True:
            clauses.append(O.delivery_delay_seconds.is_not(None))
        elif delay_known is False:
            clauses.append(O.delivery_delay_seconds.is_(None))
        if is_delayed is True:
            clauses.append(O.delivery_delay_seconds > 0)
        elif is_delayed is False:
            clauses.append(O.delivery_delay_seconds == 0)
        if has_distance is True:
            clauses.append(O.distance_km.is_not(None))
        elif has_distance is False:
            clauses.append(O.distance_km.is_(None))
        return clauses

    def _delivery_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                and_(
                    O.delivery_type.is_not(None),
                    O.delivery_type != "",
                    ~func.upper(O.delivery_type).like("%RETIRADA%"),
                ),
                1,
            ),
            else_=0,
        )

    def _pickup_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                and_(
                    O.delivery_type.is_not(None),
                    O.delivery_type != "",
                    func.upper(O.delivery_type).like("%RETIRADA%"),
                ),
                1,
            ),
            else_=0,
        )

    def _modality_known_case(self):
        O = IfoodPortalOrderORM
        return case(
            (and_(O.delivery_type.is_not(None), O.delivery_type != ""), 1),
            else_=0,
        )

    def _own_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                and_(
                    O.logistics_product.is_not(None),
                    func.upper(O.logistics_product).like("%PROPRIA%"),
                ),
                1,
            ),
            else_=0,
        )

    def _ifood_logistics_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                and_(
                    O.logistics_product.is_not(None),
                    O.logistics_product != "",
                    ~func.upper(O.logistics_product).like("%PROPRIA%"),
                ),
                1,
            ),
            else_=0,
        )

    def _delayed_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds > 0, 1), else_=0)

    def _delay_known_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds.is_not(None), 1), else_=0)

    async def field_coverage(self, **filters: Any) -> dict[str, dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = select(
            func.count(O.id),
            func.sum(case((and_(O.logistics_product.is_not(None), O.logistics_product != ""), 1), else_=0)),
            func.sum(case((and_(O.delivery_type.is_not(None), O.delivery_type != ""), 1), else_=0)),
            func.sum(case((O.distance_km.is_not(None), 1), else_=0)),
            func.sum(case((O.actual_delivery_seconds.is_not(None), 1), else_=0)),
            func.sum(case((O.delivery_delay_seconds.is_not(None), 1), else_=0)),
            func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            func.sum(case((O.promised_delivery_seconds.is_not(None), 1), else_=0)),
            func.sum(self._own_case()),
            func.sum(self._ifood_logistics_case()),
            func.sum(self._pickup_case()),
            func.sum(self._delivery_case()),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        total = int(row[0] or 0)

        def pack(filled: int, *, unit: str | None, note: str) -> dict[str, Any]:
            filled_i = int(filled or 0)
            pct = (
                (Decimal(filled_i) / Decimal(total) * Decimal("100")) if total > 0 else None
            )
            return {
                "available": filled_i > 0,
                "filled_count": filled_i,
                "total_count": total,
                "coverage_percentage": pct,
                "unit": unit,
                "note": note,
            }

        return {
            "total_orders": total,
            "logistics_product": pack(
                row[1], unit=None, note="Produto logistico do Portal (texto livre)."
            ),
            "delivery_type": pack(
                row[2], unit=None, note="Modalidade (entrega vs retirada)."
            ),
            "distance_km": pack(
                row[3], unit="km", note="Distancia percorrida ate o cliente (km)."
            ),
            "actual_delivery_seconds": pack(
                row[4], unit="seconds", note="Tempo realizado de entrega (origem minutos)."
            ),
            "delivery_delay_seconds": pack(
                row[5],
                unit="seconds",
                note="Atraso persistido (>0 atrasado; 0 no prazo; null desconhecido).",
            ),
            "delivery_fee": pack(
                row[6],
                unit="BRL",
                note="Taxa de entrega cobrada do cliente (nao custo do restaurante).",
            ),
            "promised_delivery_seconds": pack(
                row[7],
                unit="seconds",
                note="Tempo prometido persistido; nao usado para pontualidade nesta story.",
            ),
            "own_delivery": pack(
                row[8],
                unit=None,
                note="Derivado de logistics_product contendo PROPRIA (mesma regra da Operacao).",
            ),
            "ifood_logistics": pack(
                row[9],
                unit=None,
                note="logistics_product informado e nao classificado como entrega propria.",
            ),
            "pickup": pack(row[10], unit=None, note="delivery_type com RETIRADA."),
            "delivery_modality": pack(
                row[11], unit=None, note="delivery_type informado sem RETIRADA."
            ),
        }

    async def summary_counts(self, **filters: Any) -> dict[str, Any]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        delay_positive_sum = func.coalesce(
            func.sum(
                case(
                    (O.delivery_delay_seconds > 0, O.delivery_delay_seconds),
                    else_=None,
                )
            ),
            0,
        )
        stmt = select(
            func.count(O.id),
            func.sum(self._delivery_case()),
            func.sum(self._pickup_case()),
            func.sum(self._modality_known_case()),
            func.sum(self._own_case()),
            func.sum(self._ifood_logistics_case()),
            func.avg(O.distance_km),
            func.sum(case((O.distance_km.is_not(None), 1), else_=0)),
            func.avg(O.actual_delivery_seconds),
            func.sum(case((O.actual_delivery_seconds.is_not(None), 1), else_=0)),
            func.sum(self._delayed_case()),
            func.sum(self._delay_known_case()),
            delay_positive_sum,
            func.coalesce(func.sum(O.delivery_fee), 0),
            func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            func.count(func.distinct(O.store_id)),
            func.min(O.ordered_at),
            func.max(O.ordered_at),
            func.coalesce(func.sum(O.customer_paid_total), 0),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "total_orders": int(row[0] or 0),
            "delivery_orders": int(row[1] or 0),
            "pickup_orders": int(row[2] or 0),
            "modality_known_orders": int(row[3] or 0),
            "own_delivery_orders": int(row[4] or 0),
            "ifood_logistics_orders": int(row[5] or 0),
            "avg_distance_km": Decimal(str(row[6])) if row[6] is not None else None,
            "distance_available": int(row[7] or 0),
            "avg_actual_delivery_seconds": Decimal(str(row[8])) if row[8] is not None else None,
            "delivery_time_available": int(row[9] or 0),
            "delayed_orders": int(row[10] or 0),
            "delay_known_orders": int(row[11] or 0),
            "delay_positive_sum_seconds": Decimal(str(row[12] or 0)),
            "delivery_fee_total": Decimal(str(row[13])),
            "delivery_fee_count": int(row[14] or 0),
            "stores_with_orders": int(row[15] or 0),
            "first_ordered_at": row[16],
            "last_ordered_at": row[17],
            "customer_paid_total": Decimal(str(row[18])),
        }

    async def top_logistics_product(self, **filters: Any) -> str | None:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        label = func.coalesce(func.nullif(O.logistics_product, ""), None)
        stmt = (
            select(label, func.count(O.id))
            .where(and_(*clauses, label.is_not(None)))
            .group_by(label)
            .order_by(func.count(O.id).desc())
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return None if row is None else row[0]

    async def group_by_logistics(self, **filters: Any) -> list[dict[str, Any]]:
        return await self._group_enriched(field="logistics_product", **filters)

    async def group_by_delivery_type(self, **filters: Any) -> list[dict[str, Any]]:
        return await self._group_enriched(field="delivery_type", **filters)

    async def _group_enriched(self, *, field: str, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        col = getattr(O, field)
        label = func.coalesce(func.nullif(col, ""), None)
        stmt = (
            select(
                label,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
                func.avg(O.distance_km),
                func.sum(case((O.distance_km.is_not(None), 1), else_=0)),
                func.avg(O.actual_delivery_seconds),
                func.sum(case((O.actual_delivery_seconds.is_not(None), 1), else_=0)),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(label)
            .order_by(func.count(O.id).desc())
            .limit(50)
        )
        out = []
        for row in (await self.session.execute(stmt)).all():
            out.append(
                {
                    "key": row[0],
                    "orders_count": int(row[1]),
                    "customer_paid_total": Decimal(str(row[2])),
                    "ticket_orders_count": int(row[3] or 0),
                    "avg_distance_km": Decimal(str(row[4])) if row[4] is not None else None,
                    "distance_available": int(row[5] or 0),
                    "avg_actual_delivery_seconds": Decimal(str(row[6]))
                    if row[6] is not None
                    else None,
                    "delivery_time_available": int(row[7] or 0),
                    "delayed_orders": int(row[8] or 0),
                    "delay_known_orders": int(row[9] or 0),
                    "delivery_fee_total": Decimal(str(row[10])),
                    "delivery_fee_count": int(row[11] or 0),
                }
            )
        return out

    async def by_store(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = (
            select(
                O.store_id,
                StoreORM.name,
                StoreORM.is_active,
                func.count(O.id),
                func.sum(self._delivery_case()),
                func.sum(self._own_case()),
                func.sum(self._ifood_logistics_case()),
                func.avg(O.actual_delivery_seconds),
                func.sum(case((O.actual_delivery_seconds.is_not(None), 1), else_=0)),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.avg(O.distance_km),
                func.sum(case((O.distance_km.is_not(None), 1), else_=0)),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == O.store_id, StoreORM.tenant_id == O.tenant_id),
            )
            .where(and_(*clauses))
            .group_by(O.store_id, StoreORM.name, StoreORM.is_active)
            .order_by(func.count(O.id).desc())
        )
        return [
            {
                "store_id": sid,
                "store_name": name,
                "store_is_active": active,
                "orders_count": int(cnt),
                "delivery_orders": int(del_o or 0),
                "own_delivery_orders": int(own or 0),
                "ifood_logistics_orders": int(ifo or 0),
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "delivery_time_available": int(adel_n or 0),
                "delayed_orders": int(del_cnt or 0),
                "delay_known_orders": int(known or 0),
                "avg_distance_km": Decimal(str(dist)) if dist is not None else None,
                "distance_available": int(dist_n or 0),
                "delivery_fee_total": Decimal(str(fee_t)),
                "delivery_fee_count": int(fee_n or 0),
            }
            for (
                sid,
                name,
                active,
                cnt,
                del_o,
                own,
                ifo,
                adel,
                adel_n,
                del_cnt,
                known,
                dist,
                dist_n,
                fee_t,
                fee_n,
            ) in (await self.session.execute(stmt)).all()
        ]

    def _local_hour_expr(self, tz_name: str):
        O = IfoodPortalOrderORM
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect == "postgresql":
            return func.extract("hour", func.timezone(tz_name, O.ordered_at))
        # SQLite testes: America/Sao_Paulo ≈ UTC-3
        if tz_name == "America/Sao_Paulo":
            return func.strftime("%H", func.datetime(O.ordered_at, "-3 hours"))
        return func.strftime("%H", O.ordered_at)

    def _local_weekday_expr(self, tz_name: str):
        """0=segunda … 6=domingo."""
        O = IfoodPortalOrderORM
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect == "postgresql":
            # extract(dow): 0=domingo → converter
            dow = func.extract("dow", func.timezone(tz_name, O.ordered_at))
            return case((dow == 0, 6), else_=dow - 1)
        if tz_name == "America/Sao_Paulo":
            # strftime %w: 0=domingo
            raw = func.strftime("%w", func.datetime(O.ordered_at, "-3 hours"))
        else:
            raw = func.strftime("%w", O.ordered_at)
        return case((raw == "0", 6), else_=func.cast(raw, type_=None) - 1)

    async def by_hour(self, *, tz_name: str, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        hour = self._local_hour_expr(tz_name)
        stmt = (
            select(
                hour,
                func.sum(self._delivery_case()),
                func.count(O.id),
                func.avg(O.actual_delivery_seconds),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.avg(O.distance_km),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(hour)
        )
        rows = {
            int(h if not isinstance(h, str) else int(h)): {
                "delivery_orders": int(d or 0),
                "orders_count": int(c or 0),
                "avg_actual_delivery_seconds": Decimal(str(a)) if a is not None else None,
                "delayed_orders": int(del_c or 0),
                "delay_known_orders": int(known or 0),
                "avg_distance_km": Decimal(str(dist)) if dist is not None else None,
                "delivery_fee_total": Decimal(str(fee_t)),
                "delivery_fee_count": int(fee_n or 0),
            }
            for h, d, c, a, del_c, known, dist, fee_t, fee_n in (
                await self.session.execute(stmt)
            ).all()
            if h is not None
        }
        out = []
        for h in range(24):
            base = rows.get(
                h,
                {
                    "delivery_orders": 0,
                    "orders_count": 0,
                    "avg_actual_delivery_seconds": None,
                    "delayed_orders": 0,
                    "delay_known_orders": 0,
                    "avg_distance_km": None,
                    "delivery_fee_total": Decimal("0"),
                    "delivery_fee_count": 0,
                },
            )
            out.append({"hour": h, **base})
        return out

    async def by_weekday(self, *, tz_name: str, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        wd = self._local_weekday_expr(tz_name)
        # SQLite weekday expr may be awkward — compute in Python fallback via ordered_at
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect != "postgresql":
            # Fetch lightweight rows and bucket in Python for test portability
            stmt = select(
                O.ordered_at,
                O.delivery_type,
                O.actual_delivery_seconds,
                O.delivery_delay_seconds,
                O.distance_km,
                O.delivery_fee,
            ).where(and_(*clauses))
            from zoneinfo import ZoneInfo

            tz = ZoneInfo(tz_name if tz_name else "America/Sao_Paulo")
            buckets: dict[int, dict[str, Any]] = {
                i: {
                    "delivery_orders": 0,
                    "orders_count": 0,
                    "adel_sum": Decimal("0"),
                    "adel_n": 0,
                    "delayed": 0,
                    "known": 0,
                    "dist_sum": Decimal("0"),
                    "dist_n": 0,
                    "fee_sum": Decimal("0"),
                    "fee_n": 0,
                }
                for i in range(7)
            }
            for ordered_at, dtype, adel, delay, dist, fee in (
                await self.session.execute(stmt)
            ).all():
                local = ordered_at.astimezone(tz) if ordered_at.tzinfo else ordered_at.replace(tzinfo=tz)
                w = local.weekday()  # 0=Mon
                b = buckets[w]
                b["orders_count"] += 1
                if dtype and "RETIRADA" not in dtype.upper():
                    b["delivery_orders"] += 1
                if adel is not None:
                    b["adel_sum"] += Decimal(adel)
                    b["adel_n"] += 1
                if delay is not None:
                    b["known"] += 1
                    if delay > 0:
                        b["delayed"] += 1
                if dist is not None:
                    b["dist_sum"] += Decimal(str(dist))
                    b["dist_n"] += 1
                if fee is not None:
                    b["fee_sum"] += Decimal(str(fee))
                    b["fee_n"] += 1
            return [
                {
                    "weekday": i,
                    "delivery_orders": buckets[i]["delivery_orders"],
                    "orders_count": buckets[i]["orders_count"],
                    "avg_actual_delivery_seconds": (
                        buckets[i]["adel_sum"] / buckets[i]["adel_n"]
                        if buckets[i]["adel_n"]
                        else None
                    ),
                    "delayed_orders": buckets[i]["delayed"],
                    "delay_known_orders": buckets[i]["known"],
                    "avg_distance_km": (
                        buckets[i]["dist_sum"] / buckets[i]["dist_n"]
                        if buckets[i]["dist_n"]
                        else None
                    ),
                    "delivery_fee_total": buckets[i]["fee_sum"],
                    "delivery_fee_count": buckets[i]["fee_n"],
                }
                for i in range(7)
            ]

        stmt = (
            select(
                wd,
                func.sum(self._delivery_case()),
                func.count(O.id),
                func.avg(O.actual_delivery_seconds),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.avg(O.distance_km),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(wd)
        )
        rows = {
            int(w): {
                "delivery_orders": int(d or 0),
                "orders_count": int(c or 0),
                "avg_actual_delivery_seconds": Decimal(str(a)) if a is not None else None,
                "delayed_orders": int(del_c or 0),
                "delay_known_orders": int(known or 0),
                "avg_distance_km": Decimal(str(dist)) if dist is not None else None,
                "delivery_fee_total": Decimal(str(fee_t)),
                "delivery_fee_count": int(fee_n or 0),
            }
            for w, d, c, a, del_c, known, dist, fee_t, fee_n in (
                await self.session.execute(stmt)
            ).all()
            if w is not None
        }
        return [
            {
                "weekday": i,
                **rows.get(
                    i,
                    {
                        "delivery_orders": 0,
                        "orders_count": 0,
                        "avg_actual_delivery_seconds": None,
                        "delayed_orders": 0,
                        "delay_known_orders": 0,
                        "avg_distance_km": None,
                        "delivery_fee_total": Decimal("0"),
                        "delivery_fee_count": 0,
                    },
                ),
            }
            for i in range(7)
        ]

    async def distance_bands(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        band = case(
            (O.distance_km.is_(None), "nao_informado"),
            (O.distance_km <= 1, "ate_1_km"),
            (O.distance_km <= 3, "1_a_3_km"),
            (O.distance_km <= 5, "3_a_5_km"),
            (O.distance_km <= 8, "5_a_8_km"),
            else_="acima_8_km",
        )
        return await self._band_metrics(band=band, clauses=clauses)

    async def delay_bands(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        band = case(
            (O.delivery_delay_seconds.is_(None), "nao_informado"),
            (O.delivery_delay_seconds == 0, "on_time"),
            (O.delivery_delay_seconds <= 300, "ate_5_min"),
            (O.delivery_delay_seconds <= 600, "5_a_10_min"),
            (O.delivery_delay_seconds <= 1200, "10_a_20_min"),
            else_="acima_20_min",
        )
        return await self._band_metrics(band=band, clauses=clauses)

    async def _band_metrics(self, *, band, clauses: list[Any]) -> list[dict[str, Any]]:
        O = IfoodPortalOrderORM
        stmt = (
            select(
                band,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
                func.avg(O.actual_delivery_seconds),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(band)
        )
        return [
            {
                "band": b,
                "orders_count": int(cnt),
                "customer_paid_total": Decimal(str(paid)),
                "ticket_orders_count": int(tix or 0),
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "delayed_orders": int(del_c or 0),
                "delay_known_orders": int(known or 0),
                "delivery_fee_total": Decimal(str(fee_t)),
                "delivery_fee_count": int(fee_n or 0),
            }
            for b, cnt, paid, tix, adel, del_c, known, fee_t, fee_n in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def trend_buckets(self, *, granularity: str, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect == "postgresql":
            if granularity == "hour":
                bucket = func.to_char(func.date_trunc("hour", O.ordered_at), "YYYY-MM-DD HH24:00:00")
            elif granularity == "week":
                bucket = func.to_char(func.date_trunc("week", O.ordered_at), 'IYYY-"W"IW')
            elif granularity == "month":
                bucket = func.to_char(func.date_trunc("month", O.ordered_at), "YYYY-MM")
            else:
                bucket = func.to_char(func.date_trunc("day", O.ordered_at), "YYYY-MM-DD")
        else:
            if granularity == "hour":
                bucket = func.strftime("%Y-%m-%d %H:00:00", O.ordered_at)
            elif granularity == "week":
                bucket = func.strftime("%Y-W%W", O.ordered_at)
            elif granularity == "month":
                bucket = func.strftime("%Y-%m", O.ordered_at)
            else:
                bucket = func.strftime("%Y-%m-%d", O.ordered_at)
        stmt = (
            select(
                bucket,
                func.sum(self._delivery_case()),
                func.sum(self._own_case()),
                func.sum(self._ifood_logistics_case()),
                func.avg(O.actual_delivery_seconds),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.coalesce(
                    func.sum(
                        case(
                            (O.delivery_delay_seconds > 0, O.delivery_delay_seconds),
                            else_=None,
                        )
                    ),
                    0,
                ),
                func.avg(O.distance_km),
                func.coalesce(func.sum(O.delivery_fee), 0),
                func.sum(case((O.delivery_fee.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(bucket)
            .order_by(bucket)
        )
        return [
            {
                "period_label": str(label),
                "delivery_orders": int(d or 0),
                "own_delivery_orders": int(own or 0),
                "ifood_logistics_orders": int(ifo or 0),
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "delayed_orders": int(del_c or 0),
                "delay_known_orders": int(known or 0),
                "delay_positive_sum_seconds": Decimal(str(dsum or 0)),
                "avg_distance_km": Decimal(str(dist)) if dist is not None else None,
                "delivery_fee_total": Decimal(str(fee_t)),
                "delivery_fee_count": int(fee_n or 0),
            }
            for label, d, own, ifo, adel, del_c, known, dsum, dist, fee_t, fee_n in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def list_orders(
        self, *, limit: int, offset: int, **filters: Any
    ) -> tuple[int, list[dict[str, Any]]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        total = int(
            (
                await self.session.execute(
                    select(func.count(O.id)).where(and_(*clauses))
                )
            ).scalar_one()
            or 0
        )
        stmt = (
            select(O, StoreORM.name)
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == O.store_id, StoreORM.tenant_id == O.tenant_id),
            )
            .where(and_(*clauses))
            .order_by(O.ordered_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = []
        for row, store_name in (await self.session.execute(stmt)).all():
            delay = row.delivery_delay_seconds
            items.append(
                {
                    "id": row.id,
                    "ordered_at": row.ordered_at,
                    "store_id": row.store_id,
                    "store_name": store_name,
                    "ifood_order_short_id": row.ifood_order_short_id,
                    "ifood_order_uuid": row.ifood_order_uuid,
                    "status": row.status,
                    "logistics_product": row.logistics_product or NOT_INFORMED_LABEL,
                    "delivery_type": row.delivery_type or NOT_INFORMED_LABEL,
                    "delivery_responsibility": (
                        "own"
                        if row.logistics_product
                        and "PROPRIA" in row.logistics_product.upper()
                        else ("ifood" if row.logistics_product else "unknown")
                    ),
                    "distance_km": row.distance_km,
                    "actual_delivery_seconds": row.actual_delivery_seconds,
                    "delivery_delay_seconds": delay,
                    "is_delayed": None if delay is None else delay > 0,
                    "delivery_fee": row.delivery_fee,
                    "customer_paid_total": row.customer_paid_total,
                    "last_import_id": row.last_import_id,
                }
            )
        return total, items

    async def tenant_has_delivery_signals(self, *, tenant_id: str) -> bool:
        O = IfoodPortalOrderORM
        stmt = (
            select(func.count(O.id))
            .where(
                and_(
                    O.tenant_id == tenant_id,
                    or_(
                        and_(O.delivery_type.is_not(None), O.delivery_type != ""),
                        and_(O.logistics_product.is_not(None), O.logistics_product != ""),
                        O.distance_km.is_not(None),
                        O.actual_delivery_seconds.is_not(None),
                        O.delivery_delay_seconds.is_not(None),
                        O.delivery_fee.is_not(None),
                    ),
                )
            )
            .limit(1)
        )
        return int((await self.session.execute(stmt)).scalar_one() or 0) > 0
