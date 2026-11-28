"""Pure daily rainwater-balance simulation engine (PRD §8)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

ASSUMPTION_TEXT = "Rainfall is collected before same-day demand."
EPSILON = 1e-6


@dataclass(frozen=True)
class RainDay:
    """Single day of rainfall input."""

    date: str
    rainfall_mm: float


@dataclass(frozen=True)
class DailySimulationRow:
    """Daily water-balance output for one simulated day."""

    date: str
    rainfall_mm: float
    opening_l: float
    capture_l: float
    overflow_l: float
    available_l: float
    used_l: float
    end_storage_l: float
    shortfall_l: float
    fully_covered: bool
    empty: bool


@dataclass(frozen=True)
class SimulationTotals:
    """Aggregated totals across a simulation replay."""

    captured_l: float
    used_l: float
    overflow_l: float
    shortfall_l: float
    fully_covered_days: int
    empty_days: int
    end_storage_l: float
    demand_total_l: float


@dataclass(frozen=True)
class Replay:
    """Complete result of a daily water-balance simulation."""

    totals: SimulationTotals
    daily: list[DailySimulationRow]
    complete_year: bool
    day_count: int
    assumption: str = ASSUMPTION_TEXT


def is_complete_calendar_year(dates: Sequence[str]) -> bool:
    """Return True iff dates cover 1 Jan to 31 Dec of a single year (365 or 366 days)."""
    if len(dates) not in (365, 366):
        return False
    try:
        parsed = [date.fromisoformat(d) for d in dates]
    except ValueError:
        return False

    year = parsed[0].year
    if parsed[0] != date(year, 1, 1) or parsed[-1] != date(year, 12, 31):
        return False

    expected_days = 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365
    if len(parsed) != expected_days:
        return False

    for idx in range(1, len(parsed)):
        if (parsed[idx] - parsed[idx - 1]).days != 1:
            return False
    return True


def calculate(
    *,
    roof_m2: float,
    factor: float,
    demand_l_day: float,
    capacity_l: float,
    rainfall: Sequence[RainDay],
    opening_l: float = 0.0,
) -> Replay:
    """Run the PRD §8 daily water-balance simulation.

    Order of operations per day (collected before same-day demand):
        capture   = rainfall_mm * roof_m2 * factor
        overflow  = max(0, S + capture - capacity)
        available = min(capacity, S + capture)
        used      = min(available, demand_l_day)
        S_next    = available - used
        shortfall = demand_l_day - used
    """
    if roof_m2 <= 0:
        raise ValueError("roof_m2 must be greater than 0")
    if not (0.0 <= factor <= 1.0):
        raise ValueError("factor must be between 0 and 1")
    if demand_l_day < 0:
        raise ValueError("demand_l_day must be non-negative")
    if capacity_l < 0:
        raise ValueError("capacity_l must be non-negative")
    if opening_l < 0:
        raise ValueError("opening_l must be non-negative")
    if opening_l > capacity_l:
        raise ValueError("opening_l cannot exceed capacity_l")

    storage = float(opening_l)
    captured_total = 0.0
    used_total = 0.0
    overflow_total = 0.0
    shortfall_total = 0.0
    fully_covered_days = 0
    empty_days = 0
    daily_rows: list[DailySimulationRow] = []

    for day in rainfall:
        if day.rainfall_mm < 0:
            raise ValueError(f"Negative rainfall on {day.date}: {day.rainfall_mm}")

        day_opening = storage
        capture = day.rainfall_mm * roof_m2 * factor
        overflow = max(0.0, day_opening + capture - capacity_l)
        available = min(capacity_l, day_opening + capture)
        used = min(available, demand_l_day)
        s_next = available - used
        shortfall = demand_l_day - used
        fully_covered = shortfall < EPSILON
        empty = s_next < EPSILON

        captured_total += capture
        used_total += used
        overflow_total += overflow
        shortfall_total += shortfall
        if fully_covered:
            fully_covered_days += 1
        if empty:
            empty_days += 1

        daily_rows.append(
            DailySimulationRow(
                date=day.date,
                rainfall_mm=day.rainfall_mm,
                opening_l=day_opening,
                capture_l=capture,
                overflow_l=overflow,
                available_l=available,
                used_l=used,
                end_storage_l=s_next,
                shortfall_l=shortfall,
                fully_covered=fully_covered,
                empty=empty,
            )
        )
        storage = s_next

    day_count = len(rainfall)
    totals = SimulationTotals(
        captured_l=captured_total,
        used_l=used_total,
        overflow_l=overflow_total,
        shortfall_l=shortfall_total,
        fully_covered_days=fully_covered_days,
        empty_days=empty_days,
        end_storage_l=storage,
        demand_total_l=demand_l_day * day_count,
    )
    return Replay(
        totals=totals,
        daily=daily_rows,
        complete_year=is_complete_calendar_year([d.date for d in rainfall]),
        day_count=day_count,
        assumption=ASSUMPTION_TEXT,
    )
