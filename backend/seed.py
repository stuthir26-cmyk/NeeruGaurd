"""Seed script creating synthetic 'Kengeri Hostel A' for pilot demos and QA."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.auth import hash_token
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.models import (
    Building,
    BuildingVersion,
    Plan,
    Quote,
    RainfallRun,
    Record,
    Task,
    TaskEvent,
)
from app.routes.plans import aggregate_monthly
from rainfall import parse_rainfall_csv
from recommendation import evaluate_recommendation
from simulation import calculate

SEED_BUILDING_ID = "kengeri-hostel-a"
SEED_BUILDING_TOKEN = "neeruguard-demo-kengeri-hostel-a"
SAMPLE_CSV_PATH = Path(__file__).resolve().parents[1] / "docs" / "sample_rainfall_2024.csv"


def seed_kengeri_hostel_a(database_url: str | None = None) -> dict[str, str]:
    """Create synthetic Kengeri Hostel A with 3 quotes, 2 tasks, 4 records, and 1 active plan."""
    url = database_url or get_settings().database_url
    engine = get_engine(url)
    Base.metadata.create_all(bind=engine)
    session_factory = get_session_factory(url)

    with session_factory() as db:
        existing = db.scalar(select(Building).where(Building.id == SEED_BUILDING_ID))
        if existing is not None:
            return {"building_id": existing.id, "access_token": SEED_BUILDING_TOKEN, "status": "already_seeded"}

        now = datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc)
        building = Building(
            id=SEED_BUILDING_ID,
            name="Kengeri Hostel A",
            building_type="hostel",
            locality="Kengeri, Bengaluru",
            roof_m2=100.0,
            factor=0.8,
            factor_confirmed=False,
            existing_tank_l=1000.0,
            footprint_m2=3.0,
            occupants=20,
            demand_l_day=500.0,
            budget_inr=50000.0,
            latitude=12.9144,
            longitude=77.4870,
            access_token_hash=hash_token(SEED_BUILDING_TOKEN),
            is_synthetic=True,
            created_at=now,
            updated_at=now,
        )
        db.add(building)
        db.flush()

        db.add(
            BuildingVersion(
                building_id=building.id,
                version_number=1,
                changed_by="seed",
                changed_at=now,
                changed_fields={"seeded": {"old": None, "new": "Kengeri Hostel A (synthetic)"}},
            )
        )

        # Three quotes
        q1 = Quote(
            building_id=building.id,
            capacity_l=1000.0,
            installed_inr=18000.0,
            footprint_m2=1.2,
            supplier_note="Existing 1,000 L HDPE tank reference",
            observed_at="2026-11-15",
            created_at=now,
        )
        q2 = Quote(
            building_id=building.id,
            capacity_l=2000.0,
            installed_inr=26000.0,
            footprint_m2=2.2,
            supplier_note="Kengeri local syntax dealer quote",
            observed_at="2026-11-20",
            created_at=now,
        )
        q3 = Quote(
            building_id=building.id,
            capacity_l=5000.0,
            installed_inr=47000.0,
            footprint_m2=4.5,
            supplier_note="Modular tank quote excluding civil platform",
            observed_at="2026-11-20",
            created_at=now,
        )
        db.add_all([q1, q2, q3])
        db.flush()

        # Active 2,000 L plan computed via simulation.calculate on sample_rainfall_2024.csv
        if SAMPLE_CSV_PATH.exists():
            series = parse_rainfall_csv(SAMPLE_CSV_PATH.read_bytes())
            rr = RainfallRun(
                building_id=building.id,
                source="synthetic_sample",
                model=series.model,
                latitude=building.latitude,
                longitude=building.longitude,
                start_date=series.start_date,
                end_date=series.end_date,
                fetched_at=series.fetched_at,
                sha256=series.sha256,
                day_count=series.day_count,
                complete_year=series.complete_year,
                missing_date_count=series.missing_date_count,
                series_json=[{"date": d.date, "rainfall_mm": d.rainfall_mm} for d in series.days],
                created_at=now,
            )
            db.add(rr)
            db.flush()

            base_replay = calculate(
                roof_m2=building.roof_m2,
                factor=building.factor,
                demand_l_day=building.demand_l_day,
                capacity_l=building.existing_tank_l,
                opening_l=0.0,
                rainfall=series.days,
            )
            plan_replay = calculate(
                roof_m2=building.roof_m2,
                factor=building.factor,
                demand_l_day=building.demand_l_day,
                capacity_l=2000.0,
                opening_l=0.0,
                rainfall=series.days,
            )
            inc_used = plan_replay.totals.used_l - base_replay.totals.used_l
            rec = evaluate_recommendation(
                totals=plan_replay.totals,
                incremental_used_l=inc_used,
                factor=building.factor,
                factor_confirmed=building.factor_confirmed,
                baseline_totals=base_replay.totals,
            )
            db.add(
                Plan(
                    building_id=building.id,
                    rainfall_run_id=rr.id,
                    quote_id=q2.id,
                    capacity_l=2000.0,
                    opening_l=0.0,
                    baseline_capacity_l=building.existing_tank_l,
                    incremental_used_l=round(inc_used, 2),
                    totals_json=asdict(plan_replay.totals),
                    monthly_json=aggregate_monthly(plan_replay.daily),
                    recommendation_json=asdict(rec),
                    assumption=plan_replay.assumption,
                    is_active=True,
                    created_at=now,
                )
            )

        # Two tasks
        t1 = Task(
            building_id=building.id,
            issue_type="filter_cleaning",
            issue="First-flush filter clogged with leaves",
            assignee="Caretaker",
            due_date="2026-12-02",
            status="open",
            note="Check mesh screen before next rain",
            created_at=now,
            updated_at=now,
        )
        done_time = datetime(2026, 11, 24, 9, 40, tzinfo=timezone.utc)
        t2 = Task(
            building_id=building.id,
            issue_type="blocked_gutter",
            issue="Gutter cleared",
            assignee="Caretaker",
            due_date="2026-11-24",
            status="done",
            note="Leaves removed",
            evidence="user-reported completion",
            completed_at=done_time,
            created_at=datetime(2026, 11, 22, 10, 0, tzinfo=timezone.utc),
            updated_at=done_time,
        )
        db.add_all([t1, t2])
        db.flush()

        db.add_all([
            TaskEvent(
                task_id=t1.id,
                building_id=building.id,
                event_type="created",
                from_status=None,
                to_status="open",
                note=t1.note,
                actor="Caretaker",
                created_at=now,
            ),
            TaskEvent(
                task_id=t2.id,
                building_id=building.id,
                event_type="created",
                from_status=None,
                to_status="open",
                note="Pre-monsoon gutter check",
                actor="Caretaker",
                created_at=datetime(2026, 11, 22, 10, 0, tzinfo=timezone.utc),
            ),
            TaskEvent(
                task_id=t2.id,
                building_id=building.id,
                event_type="status_changed",
                from_status="open",
                to_status="done",
                note="Leaves removed",
                evidence="user-reported completion",
                actor="Caretaker",
                created_at=done_time,
            ),
        ])

        # Four records (2 user-reported, 2 paired dedicated meter readings)
        db.add_all([
            Record(
                building_id=building.id,
                evidence_class="reported_use",
                value_l=1200.0,
                units="L",
                meter_id=None,
                recorded_date="2026-11-20",
                period_start="2026-11-20",
                period_end="2026-11-20",
                note="Cleaning and floor wash",
                created_at=now,
            ),
            Record(
                building_id=building.id,
                evidence_class="reported_use",
                value_l=850.0,
                units="L",
                meter_id=None,
                recorded_date="2026-11-27",
                period_start="2026-11-27",
                period_end="2026-11-27",
                note="Toilet flushing",
                created_at=now,
            ),
            Record(
                building_id=building.id,
                evidence_class="dedicated_meter",
                value_l=10000.0,
                units="L",
                meter_id="RM-01",
                recorded_date="2026-11-15",
                period_start="2026-11-15",
                period_end="2026-11-15",
                note="Initial dedicated rainwater meter reading",
                created_at=now,
            ),
            Record(
                building_id=building.id,
                evidence_class="dedicated_meter",
                value_l=11350.0,
                units="L",
                meter_id="RM-01",
                recorded_date="2026-11-27",
                period_start="2026-11-15",
                period_end="2026-11-27",
                note="Follow-up dedicated rainwater meter reading",
                created_at=now,
            ),
        ])

        db.commit()

    return {"building_id": SEED_BUILDING_ID, "access_token": SEED_BUILDING_TOKEN, "status": "seeded"}


if __name__ == "__main__":
    result = seed_kengeri_hostel_a()
    print(f"Seed result: {result}")
