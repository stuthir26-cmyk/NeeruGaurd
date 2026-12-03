"""One-off migration script moving legacy prototype `items` JSON rows into typed tables.

Usage:
    python migrate_legacy_items.py
    python migrate_legacy_items.py --database-url sqlite:///neeruguard.sqlite3
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.auth import generate_access_token, hash_token
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.models import Building, BuildingVersion, Quote, Record, Task, TaskEvent


@dataclass(frozen=True)
class LegacyMigrationSummary:
    """Counts of migrated rows from legacy `items` table."""

    buildings: int = 0
    quotes: int = 0
    tasks: int = 0
    task_events: int = 0
    records: int = 0
    skipped: int = 0


def _parse_dt(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return datetime.now(timezone.utc)


def _positive_or_none(val: Any) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if num > 0 else None


def migrate_items_table(database_url: str | None = None) -> LegacyMigrationSummary:
    """Migrate rows from legacy `items(id, kind, building_id, payload, created_at)` if present."""
    url = database_url or get_settings().database_url
    engine = get_engine(url)
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    if "items" not in inspector.get_table_names():
        return LegacyMigrationSummary()

    session_factory = get_session_factory(url)
    counts = {"buildings": 0, "quotes": 0, "tasks": 0, "task_events": 0, "records": 0, "skipped": 0}

    with session_factory() as db:
        rows = db.execute(
            text("SELECT id, kind, building_id, payload, created_at FROM items ORDER BY created_at ASC")
        ).mappings().all()

        by_kind: dict[str, list[tuple[str, str | None, dict[str, Any], datetime]]] = {
            "building": [],
            "quote": [],
            "task": [],
            "task_event": [],
            "record": [],
        }
        for row in rows:
            kind = str(row["kind"])
            payload = row["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            if not isinstance(payload, dict) or kind not in by_kind:
                counts["skipped"] += 1
                continue
            by_kind[kind].append((str(row["id"]), row["building_id"], payload, _parse_dt(row["created_at"])))

        _migrate_buildings(db, by_kind["building"], counts)
        db.flush()
        _migrate_quotes(db, by_kind["quote"], counts)
        _migrate_tasks(db, by_kind["task"], counts)
        db.flush()
        _migrate_task_events(db, by_kind["task_event"], counts)
        _migrate_records(db, by_kind["record"], counts)
        db.commit()

    return LegacyMigrationSummary(**counts)


def _migrate_buildings(
    db: Session,
    rows: list[tuple[str, str | None, dict[str, Any], datetime]],
    counts: dict[str, int],
) -> None:
    for item_id, _b_id, p, created_at in rows:
        if db.get(Building, item_id) is not None:
            counts["skipped"] += 1
            continue
        building = Building(
            id=item_id,
            name=str(p.get("name") or "Migrated Building"),
            building_type=str(p.get("building_type") or p.get("type") or "hostel"),
            locality=str(p.get("locality") or "Kengeri, Bengaluru"),
            roof_m2=max(float(p.get("roof_m2") or 100.0), 1.0),
            factor=min(max(float(p.get("factor", 0.8)), 0.0), 1.0),
            factor_confirmed=bool(p.get("factor_confirmed", False)),
            existing_tank_l=max(float(p.get("existing_tank_l") or 1000.0), 0.0),
            footprint_m2=_positive_or_none(p.get("footprint_m2")),
            occupants=max(int(p.get("occupants") or 1), 1),
            demand_l_day=max(float(p.get("demand_l_day") or 0.0), 0.0),
            budget_inr=float(p["budget_inr"]) if p.get("budget_inr") is not None else None,
            latitude=float(p.get("latitude", 12.9144)),
            longitude=float(p.get("longitude", 77.4870)),
            access_token_hash=hash_token(generate_access_token()),
            is_synthetic=bool(p.get("is_synthetic", False)),
            created_at=created_at,
            updated_at=created_at,
        )
        db.add(building)
        db.flush()
        db.add(
            BuildingVersion(
                building_id=building.id,
                version_number=1,
                changed_by="legacy_migration",
                changed_at=created_at,
                changed_fields={"migrated_from_items": {"old": None, "new": item_id}},
            )
        )
        counts["buildings"] += 1


def _migrate_quotes(
    db: Session,
    rows: list[tuple[str, str | None, dict[str, Any], datetime]],
    counts: dict[str, int],
) -> None:
    for item_id, building_id, p, created_at in rows:
        target_bid = building_id or p.get("building_id")
        if not target_bid or db.get(Building, target_bid) is None or db.get(Quote, item_id) is not None:
            counts["skipped"] += 1
            continue
        db.add(
            Quote(
                id=item_id,
                building_id=str(target_bid),
                capacity_l=max(float(p.get("capacity_l") or 1000.0), 1.0),
                installed_inr=max(float(p.get("installed_inr") or 0.0), 0.0),
                footprint_m2=_positive_or_none(p.get("footprint_m2")),
                supplier_note=p.get("supplier_note"),
                observed_at=p.get("observed_at") or created_at.date().isoformat(),
                created_at=created_at,
            )
        )
        counts["quotes"] += 1


def _migrate_tasks(
    db: Session,
    rows: list[tuple[str, str | None, dict[str, Any], datetime]],
    counts: dict[str, int],
) -> None:
    valid_types = {"blocked_gutter", "filter_cleaning", "leak", "other"}
    valid_statuses = {"open", "in_progress", "done"}
    for item_id, building_id, p, created_at in rows:
        target_bid = building_id or p.get("building_id")
        if not target_bid or db.get(Building, target_bid) is None or db.get(Task, item_id) is not None:
            counts["skipped"] += 1
            continue
        issue_type = str(p.get("issue_type") or "other")
        if issue_type not in valid_types:
            issue_type = "other"
        raw_status = str(p.get("status") or "open")
        status_val = raw_status if raw_status in valid_statuses else "open"
        completed_at = _parse_dt(p.get("completed_at")) if status_val == "done" else None
        db.add(
            Task(
                id=item_id,
                building_id=str(target_bid),
                issue_type=issue_type,
                issue=str(p.get("issue") or "Inspection"),
                assignee=str(p.get("assignee") or "Caretaker"),
                due_date=str(p.get("due_date") or created_at.date().isoformat())[:10],
                status=status_val,
                note=p.get("note"),
                evidence="user-reported completion" if status_val == "done" else None,
                completed_at=completed_at,
                photo_ref=p.get("photo_ref"),
                created_at=created_at,
                updated_at=completed_at or created_at,
            )
        )
        counts["tasks"] += 1


def _migrate_task_events(
    db: Session,
    rows: list[tuple[str, str | None, dict[str, Any], datetime]],
    counts: dict[str, int],
) -> None:
    for item_id, building_id, p, created_at in rows:
        task_id = p.get("task_id")
        target_bid = building_id or p.get("building_id")
        if (
            not task_id
            or not target_bid
            or db.get(Task, str(task_id)) is None
            or db.get(TaskEvent, item_id) is not None
        ):
            counts["skipped"] += 1
            continue
        db.add(
            TaskEvent(
                id=item_id,
                task_id=str(task_id),
                building_id=str(target_bid),
                event_type=str(p.get("event_type") or "status_changed"),
                from_status=p.get("from_status"),
                to_status=str(p.get("to_status") or p.get("status") or "done"),
                note=p.get("note"),
                evidence=p.get("evidence"),
                actor=p.get("actor"),
                created_at=created_at,
            )
        )
        counts["task_events"] += 1


def _migrate_records(
    db: Session,
    rows: list[tuple[str, str | None, dict[str, Any], datetime]],
    counts: dict[str, int],
) -> None:
    valid_classes = {"reported_use", "dedicated_meter", "utility_meter"}
    for item_id, building_id, p, created_at in rows:
        target_bid = building_id or p.get("building_id")
        if not target_bid or db.get(Building, target_bid) is None or db.get(Record, item_id) is not None:
            counts["skipped"] += 1
            continue
        ev_class = str(p.get("evidence_class") or p.get("category") or "reported_use")
        if ev_class not in valid_classes:
            ev_class = "reported_use"
        db.add(
            Record(
                id=item_id,
                building_id=str(target_bid),
                evidence_class=ev_class,
                value_l=max(float(p.get("value_l") or p.get("litres") or 0.0), 0.0),
                units="L",
                meter_id=p.get("meter_id"),
                recorded_date=str(p.get("recorded_date") or p.get("date") or created_at.date().isoformat())[:10],
                period_start=p.get("period_start"),
                period_end=p.get("period_end"),
                note=p.get("note"),
                created_at=created_at,
            )
        )
        counts["records"] += 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate legacy `items` rows into typed NeeruGuard tables.")
    parser.add_argument("--database-url", default=None, help="Override DATABASE_URL")
    args = parser.parse_args()
    summary = migrate_items_table(args.database_url)
    print(f"Legacy migration complete: {summary}")


if __name__ == "__main__":
    main()
