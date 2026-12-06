"""Unit, invariant, edge-case, property, and shared-vector parity tests for simulation.py."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from simulation import ASSUMPTION_TEXT, RainDay, calculate

SHARED_VECTORS_PATH = Path(__file__).resolve().parents[2] / "shared" / "test_vectors" / "simulation_parity.json"


def _make_year_series(year: int, mm_fn) -> list[RainDay]:
    start = date(year, 1, 1)
    days_in_year = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
    return [
        RainDay(date=(start + timedelta(days=i)).isoformat(), rainfall_mm=float(mm_fn(i)))
        for i in range(days_in_year)
    ]


def test_capture_and_capacity() -> None:
    """PRD §8 worked example: 100 m2 * 20 mm * 0.8 = 1,600 L."""
    rain = [RainDay(date="2024-06-15", rainfall_mm=20.0)]

    small = calculate(roof_m2=100.0, factor=0.8, demand_l_day=0.0, capacity_l=1000.0, rainfall=rain)
    assert small.totals.captured_l == pytest.approx(1600.0)
    assert small.totals.overflow_l == pytest.approx(600.0)
    assert small.totals.end_storage_l == pytest.approx(1000.0)
    assert small.assumption == ASSUMPTION_TEXT

    large = calculate(roof_m2=100.0, factor=0.8, demand_l_day=0.0, capacity_l=2000.0, rainfall=rain)
    assert large.totals.captured_l == pytest.approx(1600.0)
    assert large.totals.overflow_l == pytest.approx(0.0)
    assert large.totals.end_storage_l == pytest.approx(1600.0)


def test_mass_balance_zero_and_nonzero_opening() -> None:
    """Invariant: opening + captured = used + overflow + end_storage."""
    rain = _make_year_series(2023, lambda i: 15.0 if i % 5 == 0 else 0.0)

    for opening in (0.0, 500.0, 1000.0):
        replay = calculate(
            roof_m2=100.0,
            factor=0.8,
            demand_l_day=500.0,
            capacity_l=1000.0,
            opening_l=opening,
            rainfall=rain,
        )
        lhs = opening + replay.totals.captured_l
        rhs = replay.totals.used_l + replay.totals.overflow_l + replay.totals.end_storage_l
        assert lhs == pytest.approx(rhs, abs=1e-6)


def test_no_rainfall() -> None:
    rain = [RainDay(date=f"2024-01-0{i}", rainfall_mm=0.0) for i in range(1, 6)]
    replay = calculate(roof_m2=100.0, factor=0.8, demand_l_day=500.0, capacity_l=1000.0, rainfall=rain)
    assert replay.totals.captured_l == pytest.approx(0.0)
    assert replay.totals.used_l == pytest.approx(0.0)
    assert replay.totals.overflow_l == pytest.approx(0.0)
    assert replay.totals.shortfall_l == pytest.approx(2500.0)
    assert replay.totals.fully_covered_days == 0
    assert replay.totals.empty_days == 5


def test_zero_demand() -> None:
    rain = [RainDay(date=f"2024-06-0{i}", rainfall_mm=10.0) for i in range(1, 4)]
    replay = calculate(roof_m2=100.0, factor=0.8, demand_l_day=0.0, capacity_l=1500.0, rainfall=rain)
    assert replay.totals.captured_l == pytest.approx(2400.0)
    assert replay.totals.used_l == pytest.approx(0.0)
    assert replay.totals.overflow_l == pytest.approx(900.0)
    assert replay.totals.end_storage_l == pytest.approx(1500.0)
    assert replay.totals.fully_covered_days == 3


def test_opening_tank_full() -> None:
    rain = [RainDay(date="2024-07-01", rainfall_mm=20.0)]
    replay = calculate(
        roof_m2=100.0,
        factor=0.8,
        demand_l_day=500.0,
        capacity_l=1000.0,
        opening_l=1000.0,
        rainfall=rain,
    )
    assert replay.totals.overflow_l == pytest.approx(1600.0)
    assert replay.totals.used_l == pytest.approx(500.0)
    assert replay.totals.end_storage_l == pytest.approx(500.0)


def test_leap_year_366_days_and_incomplete_flag() -> None:
    leap_rain = _make_year_series(2024, lambda i: 5.0 if i % 7 == 0 else 0.0)
    replay_leap = calculate(
        roof_m2=100.0, factor=0.8, demand_l_day=300.0, capacity_l=2000.0, rainfall=leap_rain
    )
    assert replay_leap.day_count == 366
    assert replay_leap.complete_year is True

    partial = leap_rain[:365]
    replay_partial = calculate(
        roof_m2=100.0, factor=0.8, demand_l_day=300.0, capacity_l=2000.0, rainfall=partial
    )
    assert replay_partial.day_count == 365
    assert replay_partial.complete_year is False


def test_no_negative_storage_and_mass_balance_property() -> None:
    """Property test over random rainfall, capacities, demands, and opening storage."""
    rng = random.Random(42)
    for _ in range(50):
        capacity = rng.uniform(500.0, 10000.0)
        opening = rng.uniform(0.0, capacity)
        demand = rng.uniform(0.0, 2000.0)
        roof = rng.uniform(20.0, 500.0)
        factor = rng.uniform(0.5, 0.95)
        n_days = rng.randint(10, 120)
        start = date(2024, 1, 1)
        rain = [
            RainDay(
                date=(start + timedelta(days=i)).isoformat(),
                rainfall_mm=round(rng.choice([0.0, 0.0, rng.uniform(0.1, 80.0)]), 2),
            )
            for i in range(n_days)
        ]

        replay = calculate(
            roof_m2=roof,
            factor=factor,
            demand_l_day=demand,
            capacity_l=capacity,
            opening_l=opening,
            rainfall=rain,
        )
        for row in replay.daily:
            assert row.opening_l >= -1e-9
            assert row.end_storage_l >= -1e-9
            assert row.end_storage_l <= capacity + 1e-9
            assert row.overflow_l >= -1e-9
            assert row.used_l >= -1e-9

        lhs = opening + replay.totals.captured_l
        rhs = replay.totals.used_l + replay.totals.overflow_l + replay.totals.end_storage_l
        assert lhs == pytest.approx(rhs, abs=1e-6)


def test_rejects_opening_above_capacity() -> None:
    with pytest.raises(ValueError, match="opening_l"):
        calculate(
            roof_m2=100.0,
            factor=0.8,
            demand_l_day=500.0,
            capacity_l=1000.0,
            opening_l=1001.0,
            rainfall=[RainDay(date="2024-01-01", rainfall_mm=0.0)],
        )


def test_parity_against_shared_vectors() -> None:
    payload = json.loads(SHARED_VECTORS_PATH.read_text(encoding="utf-8"))
    for case in payload["cases"]:
        inp = case["input"]
        exp = case["expected_totals"]
        rain = [RainDay(date=d["date"], rainfall_mm=d["rainfall_mm"]) for d in inp["rainfall"]]
        replay = calculate(
            roof_m2=inp["roof_m2"],
            factor=inp["factor"],
            demand_l_day=inp["demand_l_day"],
            capacity_l=inp["capacity_l"],
            opening_l=inp.get("opening_l", 0.0),
            rainfall=rain,
        )
        assert replay.totals.captured_l == pytest.approx(exp["captured_l"], abs=1e-6)
        assert replay.totals.used_l == pytest.approx(exp["used_l"], abs=1e-6)
        assert replay.totals.overflow_l == pytest.approx(exp["overflow_l"], abs=1e-6)
        assert replay.totals.shortfall_l == pytest.approx(exp["shortfall_l"], abs=1e-6)
        assert replay.totals.fully_covered_days == exp["fully_covered_days"]
        assert replay.totals.empty_days == exp["empty_days"]
        assert replay.totals.end_storage_l == pytest.approx(exp["end_storage_l"], abs=1e-6)
        assert replay.totals.demand_total_l == pytest.approx(exp["demand_total_l"], abs=1e-6)
