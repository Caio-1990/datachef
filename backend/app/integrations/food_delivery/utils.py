"""Cálculo de distância e tempo esperado de entrega (Food Delivery / Foody)."""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.delivery_time_range import DeliveryTimeRangeORM

logger = logging.getLogger(__name__)

EARTH_RADIUS_KM = 6371.0
HAVERSINE_FALLBACK_FACTOR = 1.60
OSRM_ROUTE_BASE_URL = "http://router.project-osrm.org/route/v1/driving"
OSRM_TIMEOUT_SECONDS = 5
MAX_LOOKUP_DISTANCE_KM = 20.0


def calculate_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distância Haversine em km com fator 1.6x (fallback quando OSRM indisponível)."""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = EARTH_RADIUS_KM * c
    return distance * HAVERSINE_FALLBACK_FACTOR


async def calculate_distance_osrm(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Distância por rua via OSRM (km). Em erro/timeout, fallback Haversine × 1.6.
    Coordenadas OSRM: lng,lat;lng,lat
    """
    coordinates = f"{lng1},{lat1};{lng2},{lat2}"
    url = f"{OSRM_ROUTE_BASE_URL}/{coordinates}?overview=false"
    try:
        async with httpx.AsyncClient(timeout=OSRM_TIMEOUT_SECONDS) as client:
            response = await client.get(url)
        response.raise_for_status()
        payload = response.json()
        routes = payload.get("routes")
        if not isinstance(routes, list) or not routes:
            raise ValueError("Resposta OSRM sem routes")
        distance_m = routes[0].get("distance")
        if distance_m is None:
            raise ValueError("Resposta OSRM sem distance")
        return float(distance_m) / 1000.0
    except Exception as exc:
        logger.warning(
            "OSRM indisponível (%s); usando Haversine × %.1f para (%s,%s)->(%s,%s)",
            exc,
            HAVERSINE_FALLBACK_FACTOR,
            lat1,
            lng1,
            lat2,
            lng2,
        )
        return calculate_distance(lat1, lng1, lat2, lng2)


def extract_coordinates(point: dict[str, Any] | None) -> tuple[float, float] | None:
    """Extrai (lat, lng) de collectionPoint / deliveryPoint da Foody."""
    if not isinstance(point, dict):
        return None

    coords = point.get("coordinates")
    if isinstance(coords, dict):
        lat = coords.get("latitude", coords.get("lat"))
        lng = coords.get("longitude", coords.get("lng", coords.get("lon")))
    else:
        lat = point.get("latitude", point.get("lat"))
        lng = point.get("longitude", point.get("lng", point.get("lon")))

    try:
        if lat is None or lng is None:
            return None
        return float(lat), float(lng)
    except (TypeError, ValueError):
        return None


def resolve_time_minutes_for_distance(
    *,
    distance_km: float,
    ranges: list[tuple[float, float, int]],
) -> int:
    """Lookup puro (min_km, max_km, minutes) — usado em testes."""
    effective = min(max(distance_km, 0.0), MAX_LOOKUP_DISTANCE_KM)
    matching = [(max_km, minutes) for min_km, max_km, minutes in ranges if min_km <= effective <= max_km]
    if not matching:
        return ranges[-1][2] if ranges else 0
    return min(matching, key=lambda item: item[0])[1]


async def get_delivery_time_minutes(
    session: AsyncSession,
    distance_km: float,
    delivery_class: int,
) -> int:
    """Consulta delivery_time_ranges; acima de 20 km usa faixa de 20 km."""
    effective = min(max(distance_km, 0.0), MAX_LOOKUP_DISTANCE_KM)
    stmt = (
        select(DeliveryTimeRangeORM.time_minutes)
        .where(
            DeliveryTimeRangeORM.delivery_class == delivery_class,
            DeliveryTimeRangeORM.min_distance_km <= effective,
            DeliveryTimeRangeORM.max_distance_km >= effective,
        )
        .order_by(DeliveryTimeRangeORM.max_distance_km.asc())
        .limit(1)
    )
    result = await session.execute(stmt)
    minutes = result.scalar_one_or_none()
    if minutes is not None:
        return int(minutes)

    fallback = await session.execute(
        select(DeliveryTimeRangeORM.time_minutes)
        .where(
            DeliveryTimeRangeORM.delivery_class == delivery_class,
            DeliveryTimeRangeORM.max_distance_km == MAX_LOOKUP_DISTANCE_KM,
        )
        .limit(1)
    )
    fallback_minutes = fallback.scalar_one_or_none()
    return int(fallback_minutes or 0)


def calculate_expected_delivery_time(
    order_date: datetime,
    *,
    time_minutes: int,
) -> datetime:
    """Instante esperado de entrega = data do pedido + tempo da tabela."""
    return order_date + timedelta(minutes=time_minutes)


async def compute_delivery_timing_fields(
    session: AsyncSession,
    *,
    order_date: datetime,
    collection_point: dict[str, Any] | None,
    delivery_point: dict[str, Any] | None,
    delivered_at: datetime | None,
    delivery_class: int = 1,
) -> tuple[datetime | None, bool | None]:
    """
    Calcula expected_delivery_time e on_time a partir das coordenadas.
    Retorna (None, None) quando coordenadas indisponíveis.
    """
    origin = extract_coordinates(collection_point)
    destination = extract_coordinates(delivery_point)
    if origin is None or destination is None:
        return None, None

    distance_km = await calculate_distance_osrm(origin[0], origin[1], destination[0], destination[1])
    time_minutes = await get_delivery_time_minutes(session, distance_km, delivery_class)
    expected = calculate_expected_delivery_time(order_date, time_minutes=time_minutes)

    if delivered_at is None:
        return expected, None
    return expected, delivered_at <= expected
