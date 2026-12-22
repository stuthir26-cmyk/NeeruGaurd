"""Automatic tank-size estimate from several years of daily rainfall."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from simulation import RainDay, calculate

# Sizes commonly sold as ready-made tanks, then typical built sump sizes.
STANDARD_SIZES_L = (
    500, 750, 1000, 1500, 2000, 3000, 5000, 7500, 10000, 15000, 20000, 25000,
    30000, 40000, 50000, 75000, 100000, 150000, 200000,
)

# Keep going up a size only while each added litre of tank delivers at least this many
# litres of used rainwater per year. A provisional rule of thumb, not a measured cost
# threshold: replace it once the team has local tank and tanker-water prices.
MIN_TURNS_PER_YEAR = 10.0


@dataclass(frozen=True)
class SizeResult:
    """Average yearly outcome for one tank size over all replayed years."""

    capacity_l: float
    used_l_year: float
    overflow_l_year: float
    covered_days_year: float
    turns_per_year: float


@dataclass(frozen=True)
class SizingResult:
    """The suggested total storage and the figures behind it."""

    recommended_l: float
    extra_needed_l: float
    captured_l_year: float
    demand_l_year: float
    min_turns_per_year: float
    options: list[SizeResult]


def estimate_tank(
    *,
    roof_m2: float,
    factor: float,
    demand_l_day: float,
    existing_tank_l: float,
    rainfall: Sequence[RainDay],
    min_turns: float = MIN_TURNS_PER_YEAR,
) -> SizingResult:
    """Pick the largest standard size whose last added litre is still used often enough."""
    if not rainfall:
        raise ValueError("rainfall cannot be empty")
    years = len(rainfall) / 365.25
    options: list[SizeResult] = []
    recommended = 0.0
    growing = True
    previous_size, previous_used = 0.0, 0.0
    captured = 0.0
    for size in STANDARD_SIZES_L:
        totals = calculate(
            roof_m2=roof_m2, factor=factor, demand_l_day=demand_l_day, capacity_l=float(size), rainfall=rainfall
        ).totals
        used = totals.used_l / years
        turns = (used - previous_used) / (size - previous_size)
        captured = totals.captured_l / years
        options.append(
            SizeResult(
                capacity_l=float(size),
                used_l_year=round(used, 1),
                overflow_l_year=round(totals.overflow_l / years, 1),
                covered_days_year=round(totals.fully_covered_days / years, 1),
                turns_per_year=round(turns, 2),
            )
        )
        growing = growing and turns >= min_turns
        if growing:
            recommended = float(size)
        previous_size, previous_used = float(size), used

    return SizingResult(
        recommended_l=recommended,
        extra_needed_l=max(0.0, recommended - existing_tank_l),
        captured_l_year=round(captured, 1),
        demand_l_year=round(demand_l_day * 365.25, 1),
        min_turns_per_year=min_turns,
        options=options,
    )
