"""Tank comparison and recommendation engine (PRD F4 & Work Division §M2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from simulation import RainDay, SimulationTotals, calculate

# Thresholds from Member 4's calibration (docs/qa/calibration/threshold_calibration.md,
# PRD §11 #3). Provisional: synthetic buildings and rainfall; re-run on survey data.
T1_OVERFLOW_RATIO = 0.25
T2_INCREMENTAL_GAIN_L = 5000.0
T3_SHORTFALL_RATIO = 0.50
DEFAULT_COLLECTION_FACTOR = 0.8


@dataclass(frozen=True)
class CandidateOption:
    """Candidate tank capacity and optional supplier quotation."""

    capacity_l: float
    installed_inr: float | None = None
    footprint_m2: float | None = None
    supplier_note: str | None = None


@dataclass(frozen=True)
class Recommendation:
    """Structured recommendation output for the 'Why this suggestion?' card."""

    rule: str
    text: str
    inputs: dict[str, Any]


@dataclass(frozen=True)
class ComparedOption:
    """Simulation and cost-efficiency result for a single candidate tank."""

    capacity_l: float
    installed_inr: float | None
    footprint_m2: float | None
    supplier_note: str | None
    totals: SimulationTotals
    incremental_used_l: float
    inr_per_incremental_l: float | None
    recommendation: Recommendation


@dataclass(frozen=True)
class ComparisonResult:
    """Full comparison output across baseline and candidate capacities."""

    baseline_capacity_l: float
    baseline_totals: SimulationTotals
    options: list[ComparedOption]
    complete_year: bool
    day_count: int
    assumption: str
    recommendation: Recommendation


def evaluate_recommendation(
    *,
    totals: SimulationTotals,
    incremental_used_l: float,
    factor: float,
    factor_confirmed: bool = False,
    baseline_totals: SimulationTotals | None = None,
    t1: float = T1_OVERFLOW_RATIO,
    t2: float = T2_INCREMENTAL_GAIN_L,
    t3: float = T3_SHORTFALL_RATIO,
) -> Recommendation:
    """Apply the three PRD F4 recommendation rules in priority order (a -> b -> c).

    ``totals`` are the candidate tank's totals and ``baseline_totals`` the existing
    tank's. Overflow is read from the baseline: a bigger tank is meant to stop the
    overflow, so the candidate's own overflow says nothing about whether it helps.
    When ``baseline_totals`` is omitted the candidate totals stand in for it.
    """
    base = baseline_totals if baseline_totals is not None else totals
    overflow_ratio = (base.overflow_l / base.captured_l) if base.captured_l > 0 else 0.0
    shortfall_ratio = (totals.shortfall_l / totals.demand_total_l) if totals.demand_total_l > 0 else 0.0

    inputs: dict[str, Any] = {
        "overflow_l": round(base.overflow_l, 2),
        "captured_l": round(base.captured_l, 2),
        "overflow_ratio": round(overflow_ratio, 4),
        "overflow_basis": "baseline" if baseline_totals is not None else "candidate",
        "incremental_used_l": round(incremental_used_l, 2),
        "shortfall_l": round(totals.shortfall_l, 2),
        "demand_total_l": round(totals.demand_total_l, 2),
        "shortfall_ratio": round(shortfall_ratio, 4),
        "factor": factor,
        "factor_confirmed": factor_confirmed,
        "thresholds": {"T1": t1, "T2": t2, "T3": t3},
    }

    # Rule (a): the existing tank overflows often and a bigger one adds material use
    if base.captured_l > 0 and overflow_ratio >= t1 and incremental_used_l >= t2:
        return Recommendation(
            rule="a",
            text="Compare more storage against demand and quote.",
            inputs=inputs,
        )

    # Rule (b): high shortfall, rare overflow, and a bigger tank adds little
    if (
        totals.demand_total_l > 0
        and shortfall_ratio >= t3
        and overflow_ratio < t1
        and incremental_used_l < t2
    ):
        return Recommendation(
            rule="b",
            text="More tank capacity alone may add little.",
            inputs=inputs,
        )

    # Rule (c): collection factor left at default 0.8 and not confirmed
    if abs(factor - DEFAULT_COLLECTION_FACTOR) < 1e-9 and not factor_confirmed:
        return Recommendation(
            rule="c",
            text="Inspect roof and gutter to confirm the collection factor.",
            inputs=inputs,
        )

    return Recommendation(
        rule="balanced",
        text="Current sizing and demand are broadly aligned for this rainfall series.",
        inputs=inputs,
    )


def compare_options(
    *,
    roof_m2: float,
    factor: float,
    demand_l_day: float,
    baseline_capacity_l: float,
    rainfall: Sequence[RainDay],
    options: Sequence[CandidateOption],
    opening_l: float = 0.0,
    factor_confirmed: bool = False,
) -> ComparisonResult:
    """Run the same rainfall & demand series across baseline and N candidate capacities."""
    if not options:
        raise ValueError("At least one candidate option is required")

    baseline_replay = calculate(
        roof_m2=roof_m2,
        factor=factor,
        demand_l_day=demand_l_day,
        capacity_l=baseline_capacity_l,
        rainfall=rainfall,
        opening_l=min(opening_l, baseline_capacity_l),
    )

    compared: list[ComparedOption] = []
    for opt in options:
        replay = calculate(
            roof_m2=roof_m2,
            factor=factor,
            demand_l_day=demand_l_day,
            capacity_l=opt.capacity_l,
            rainfall=rainfall,
            opening_l=opening_l,
        )
        inc_used = replay.totals.used_l - baseline_replay.totals.used_l
        inr_per_l = (
            round(opt.installed_inr / inc_used, 4)
            if (opt.installed_inr is not None and inc_used > 1e-6)
            else None
        )
        rec = evaluate_recommendation(
            totals=replay.totals,
            incremental_used_l=inc_used,
            factor=factor,
            factor_confirmed=factor_confirmed,
            baseline_totals=baseline_replay.totals,
        )
        compared.append(
            ComparedOption(
                capacity_l=opt.capacity_l,
                installed_inr=opt.installed_inr,
                footprint_m2=opt.footprint_m2,
                supplier_note=opt.supplier_note,
                totals=replay.totals,
                incremental_used_l=inc_used,
                inr_per_incremental_l=inr_per_l,
                recommendation=rec,
            )
        )

    # Top-level recommendation summarizes the last/primary candidate option
    primary_rec = compared[-1].recommendation
    return ComparisonResult(
        baseline_capacity_l=baseline_capacity_l,
        baseline_totals=baseline_replay.totals,
        options=compared,
        complete_year=baseline_replay.complete_year,
        day_count=baseline_replay.day_count,
        assumption=baseline_replay.assumption,
        recommendation=primary_rec,
    )
