"""FastAPI routes for water-balance simulation and tank comparison."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, HTTPException

from app.schemas import (
    ComparedOptionResponse,
    CompareRequest,
    CompareResponse,
    DailySimulationRowSchema,
    RecommendationSchema,
    SimulateRequest,
    SimulateResponse,
    SimulationTotalsSchema,
)
from recommendation import CandidateOption, compare_options
from simulation import RainDay, calculate

router = APIRouter(prefix="/api", tags=["simulation"])


@router.post("/simulate", response_model=SimulateResponse)
def simulate_water_balance(payload: SimulateRequest) -> SimulateResponse:
    """Run the authoritative server-side daily water-balance simulation."""
    try:
        replay = calculate(
            roof_m2=payload.roof_m2,
            factor=payload.factor,
            demand_l_day=payload.demand_l_day,
            capacity_l=payload.capacity_l,
            opening_l=payload.opening_l,
            rainfall=[RainDay(date=d.date, rainfall_mm=d.rainfall_mm) for d in payload.rainfall],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return SimulateResponse(
        totals=SimulationTotalsSchema(**asdict(replay.totals)),
        daily=[DailySimulationRowSchema(**asdict(row)) for row in replay.daily],
        complete_year=replay.complete_year,
        day_count=replay.day_count,
        assumption=replay.assumption,
    )


@router.post("/compare", response_model=CompareResponse)
def compare_tank_options(payload: CompareRequest) -> CompareResponse:
    """Compare baseline vs candidate tank capacities with quotes and recommendation rules."""
    try:
        result = compare_options(
            roof_m2=payload.roof_m2,
            factor=payload.factor,
            factor_confirmed=payload.factor_confirmed,
            demand_l_day=payload.demand_l_day,
            baseline_capacity_l=payload.baseline_capacity_l,
            opening_l=payload.opening_l,
            rainfall=[RainDay(date=d.date, rainfall_mm=d.rainfall_mm) for d in payload.rainfall],
            options=[
                CandidateOption(
                    capacity_l=opt.capacity_l,
                    installed_inr=opt.installed_inr,
                    footprint_m2=opt.footprint_m2,
                    supplier_note=opt.supplier_note,
                )
                for opt in payload.options
            ],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return CompareResponse(
        baseline_capacity_l=result.baseline_capacity_l,
        baseline_totals=SimulationTotalsSchema(**asdict(result.baseline_totals)),
        options=[
            ComparedOptionResponse(
                capacity_l=opt.capacity_l,
                installed_inr=opt.installed_inr,
                footprint_m2=opt.footprint_m2,
                supplier_note=opt.supplier_note,
                totals=SimulationTotalsSchema(**asdict(opt.totals)),
                incremental_used_l=opt.incremental_used_l,
                inr_per_incremental_l=opt.inr_per_incremental_l,
                recommendation=RecommendationSchema(**asdict(opt.recommendation)),
            )
            for opt in result.options
        ],
        complete_year=result.complete_year,
        day_count=result.day_count,
        assumption=result.assumption,
        recommendation=RecommendationSchema(**asdict(result.recommendation)),
    )
