"""Saved plan routes calling authoritative simulation.calculate and storing rainfall_runs."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth import get_building_or_404, require_building_token
from app.db import get_db
from app.models import Building, Plan, Quote, RainfallRun
from app.schemas import (
    MonthlyBalanceSchema,
    PlanCreate,
    PlanResponse,
    RainfallRunSummary,
    RecommendationSchema,
    SimulationTotalsSchema,
)
from recommendation import evaluate_recommendation
from simulation import DailySimulationRow, RainDay, calculate

router = APIRouter(prefix="/api/buildings/{building_id}/plans", tags=["plans"])


def aggregate_monthly(daily_rows: list[DailySimulationRow]) -> list[dict[str, float | str]]:
    """Aggregate daily simulation rows into YYYY-MM buckets for charts and export."""
    buckets: dict[str, dict[str, float]] = defaultdict(
        lambda: {"captured_l": 0.0, "used_l": 0.0, "overflow_l": 0.0}
    )
    for row in daily_rows:
        month = row.date[:7]
        buckets[month]["captured_l"] += row.capture_l
        buckets[month]["used_l"] += row.used_l
        buckets[month]["overflow_l"] += row.overflow_l

    return [
        {
            "month": month,
            "captured_l": round(vals["captured_l"], 2),
            "used_l": round(vals["used_l"], 2),
            "overflow_l": round(vals["overflow_l"], 2),
        }
        for month, vals in sorted(buckets.items())
    ]


def _to_plan_response(plan: Plan, rainfall_run: RainfallRun) -> PlanResponse:
    return PlanResponse(
        id=plan.id,
        building_id=plan.building_id,
        rainfall_run_id=plan.rainfall_run_id,
        quote_id=plan.quote_id,
        capacity_l=plan.capacity_l,
        opening_l=plan.opening_l,
        baseline_capacity_l=plan.baseline_capacity_l,
        incremental_used_l=plan.incremental_used_l,
        totals=SimulationTotalsSchema(**plan.totals_json),
        monthly=[MonthlyBalanceSchema(**m) for m in plan.monthly_json],
        recommendation=RecommendationSchema(**plan.recommendation_json),
        assumption=plan.assumption,
        rainfall_run=RainfallRunSummary.model_validate(rainfall_run),
        is_active=plan.is_active,
        created_at=plan.created_at,
    )


@router.post(
    "",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a tank plan computed by the authoritative server simulation",
)
def create_plan(
    payload: PlanCreate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> PlanResponse:
    """Persist the rainfall_runs snapshot and save the calculated plan for a building."""
    if payload.quote_id is not None:
        quote = db.get(Quote, payload.quote_id)
        if quote is None or quote.building_id != building.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=[{"field": "quote_id", "message": "Quote not found for this building"}],
            )

    rr_in = payload.rainfall_run
    rain_days = [RainDay(date=d.date, rainfall_mm=d.rainfall_mm) for d in rr_in.days]

    try:
        baseline_replay = calculate(
            roof_m2=building.roof_m2,
            factor=building.factor,
            demand_l_day=building.demand_l_day,
            capacity_l=building.existing_tank_l,
            opening_l=min(payload.opening_l, building.existing_tank_l),
            rainfall=rain_days,
        )
        selected_replay = calculate(
            roof_m2=building.roof_m2,
            factor=building.factor,
            demand_l_day=building.demand_l_day,
            capacity_l=payload.capacity_l,
            opening_l=payload.opening_l,
            rainfall=rain_days,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"field": "capacity_l", "message": str(exc)}],
        ) from exc

    inc_used = selected_replay.totals.used_l - baseline_replay.totals.used_l
    factor_confirmed = (
        payload.factor_confirmed if payload.factor_confirmed is not None else building.factor_confirmed
    )
    rec = evaluate_recommendation(
        totals=selected_replay.totals,
        incremental_used_l=inc_used,
        factor=building.factor,
        factor_confirmed=factor_confirmed,
        baseline_totals=baseline_replay.totals,
    )

    rainfall_run = RainfallRun(
        building_id=building.id,
        source=rr_in.source,
        model=rr_in.model,
        latitude=rr_in.latitude,
        longitude=rr_in.longitude,
        start_date=rr_in.start_date,
        end_date=rr_in.end_date,
        fetched_at=rr_in.fetched_at,
        sha256=rr_in.sha256,
        day_count=rr_in.day_count,
        complete_year=rr_in.complete_year,
        missing_date_count=rr_in.missing_date_count,
        series_json=[{"date": d.date, "rainfall_mm": d.rainfall_mm} for d in rr_in.days],
    )
    db.add(rainfall_run)
    db.flush()

    # Deactivate prior plans before marking the newly chosen plan active
    db.execute(
        update(Plan).where(Plan.building_id == building.id, Plan.is_active.is_(True)).values(is_active=False)
    )

    monthly_rows = aggregate_monthly(selected_replay.daily)
    plan = Plan(
        building_id=building.id,
        rainfall_run_id=rainfall_run.id,
        quote_id=payload.quote_id,
        capacity_l=payload.capacity_l,
        opening_l=payload.opening_l,
        baseline_capacity_l=building.existing_tank_l,
        incremental_used_l=round(inc_used, 2),
        totals_json=asdict(selected_replay.totals),
        monthly_json=monthly_rows,
        recommendation_json=asdict(rec),
        assumption=selected_replay.assumption,
        is_active=True,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    db.refresh(rainfall_run)
    return _to_plan_response(plan, rainfall_run)


@router.get(
    "",
    response_model=list[PlanResponse],
    summary="List saved plans for a building",
)
def list_plans(building_id: str, db: Session = Depends(get_db)) -> list[PlanResponse]:
    """Return saved plans for a building newest first."""
    get_building_or_404(building_id, db)
    rows = db.scalars(
        select(Plan).where(Plan.building_id == building_id).order_by(Plan.created_at.desc())
    ).all()
    results: list[PlanResponse] = []
    for plan in rows:
        rr = db.get(RainfallRun, plan.rainfall_run_id)
        if rr is not None:
            results.append(_to_plan_response(plan, rr))
    return results
