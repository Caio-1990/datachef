from __future__ import annotations

import math

import pytest

from app.integrations.food_delivery.utils import (
    calculate_distance,
    extract_coordinates,
    resolve_time_minutes_for_distance,
)

# Faixas classe 1 (min, max, minutes)
_CLASS_1_RANGES = [
    (0.0, 0.5, 30),
    (0.5, 1.0, 39),
    (1.0, 1.5, 39),
    (1.5, 2.0, 39),
    (2.0, 2.5, 45),
    (2.5, 3.0, 45),
    (3.0, 3.5, 50),
    (3.5, 4.0, 50),
    (4.0, 5.0, 55),
    (5.0, 6.0, 60),
    (6.0, 7.0, 65),
    (7.0, 10.0, 70),
    (10.0, 20.0, 75),
]


def test_calculate_distance_applies_margin():
    # Mesmo ponto → 0 km (margem não altera zero)
    assert calculate_distance(-23.5, -46.6, -23.5, -46.6) == 0.0


def test_calculate_distance_known_haversine_with_margin():
    # ~1 grau de latitude ≈ 111 km; fator fallback 1.6x
    raw_km = 111.0
    expected = raw_km * 1.60
    dist = calculate_distance(0.0, 0.0, 1.0, 0.0)
    assert math.isclose(dist, expected, rel_tol=0.02)


def test_extract_coordinates_nested():
    point = {"coordinates": {"latitude": -23.5, "longitude": -46.6}}
    assert extract_coordinates(point) == (-23.5, -46.6)


def test_extract_coordinates_flat():
    point = {"lat": -23.5, "lng": -46.6}
    assert extract_coordinates(point) == (-23.5, -46.6)


@pytest.mark.parametrize(
    ("distance", "expected_minutes"),
    [
        (0.3, 30),
        (0.5, 30),
        (1.0, 39),
        (2.5, 45),
        (20.0, 75),
        (25.0, 75),
    ],
)
def test_resolve_time_minutes_for_distance_class_1(distance: float, expected_minutes: int):
    minutes = resolve_time_minutes_for_distance(distance_km=distance, ranges=_CLASS_1_RANGES)
    assert minutes == expected_minutes
