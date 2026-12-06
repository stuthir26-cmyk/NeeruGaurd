"""CSV and PDF report export route with evidence separation and redaction (PRD F7)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_building_token
from app.db import get_db
from app.models import Building, Plan, Quote, RainfallRun, Record, Task, TaskEvent
from app.schemas import EvidenceClass
from app.services.export import ExportPayload, build_csv_export, build_pdf_export
from app.services.meter import compute_meter_volumes

router = APIRouter(prefix="/api/buildings/{building_id}/export", tags=["export"])


def _validate_optional_date(val: str | None, field_name: str) -> str | None:
    if val is None or not val.strip():
        return None
    cleaned = val.strip()
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"field": field_name, "message": f"{field_name} must be YYYY-MM-DD"}],
        ) from exc
    return cleaned


@router.get(
    "",
    summary="Export building profile, provenance, plan, quotes, task audit trail, and separated evidence records",
)
def export_building_report(
    format: Literal["csv", "pdf"] = Query(default="csv"),
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    include_names: bool = Query(default=False, description="Include assignee/actor names (admin only)"),
    evidence_class: EvidenceClass | None = Query(default=None),
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> Response:
    """Generate a CSV or PDF export with assignee redaction by default and no combined saved total."""
    clean_from = _validate_optional_date(date_from, "from")
    clean_to = _validate_optional_date(date_to, "to")

    quotes = list(
        db.scalars(select(Quote).where(Quote.building_id == building.id).order_by(Quote.capacity_l.asc())).all()
    )
    active_plan = db.scalar(
        select(Plan)
        .where(Plan.building_id == building.id)
        .order_by(Plan.is_active.desc(), Plan.created_at.desc())
        .limit(1)
    )
    rainfall_run = db.get(RainfallRun, active_plan.rainfall_run_id) if active_plan else None
    selected_quote = db.get(Quote, active_plan.quote_id) if (active_plan and active_plan.quote_id) else None

    task_stmt = select(Task).where(Task.building_id == building.id)
    if clean_from:
        task_stmt = task_stmt.where(Task.due_date >= clean_from)
    if clean_to:
        task_stmt = task_stmt.where(Task.due_date <= clean_to)
    tasks = list(db.scalars(task_stmt.order_by(Task.due_date.asc(), Task.created_at.asc())).all())
    task_ids = {t.id for t in tasks}

    all_events = db.scalars(
        select(TaskEvent).where(TaskEvent.building_id == building.id).order_by(TaskEvent.created_at.asc())
    ).all()
    task_events = [ev for ev in all_events if not task_ids or ev.task_id in task_ids]
    if not tasks:
        task_events = []

    rec_stmt = select(Record).where(Record.building_id == building.id)
    if evidence_class is not None:
        rec_stmt = rec_stmt.where(Record.evidence_class == evidence_class)
    if clean_from:
        rec_stmt = rec_stmt.where(Record.recorded_date >= clean_from)
    if clean_to:
        rec_stmt = rec_stmt.where(Record.recorded_date <= clean_to)
    records = list(db.scalars(rec_stmt.order_by(Record.recorded_date.asc(), Record.created_at.asc())).all())

    records_by_class: dict[str, list[Record]] = defaultdict(list)
    for rec in records:
        records_by_class[rec.evidence_class].append(rec)

    meter_volume = compute_meter_volumes(building.id, records_by_class.get("dedicated_meter", []))

    export_payload = ExportPayload(
        building=building,
        plan=active_plan,
        rainfall_run=rainfall_run,
        selected_quote=selected_quote,
        quotes=quotes,
        tasks=tasks,
        task_events=task_events,
        records_by_class=dict(records_by_class),
        meter_volume=meter_volume,
        date_from=clean_from,
        date_to=clean_to,
        include_names=include_names,
    )

    safe_slug = "".join(ch if ch.isalnum() else "-" for ch in building.name.lower()).strip("-") or building.id
    if format == "csv":
        csv_text = build_csv_export(export_payload)
        return Response(
            content=csv_text,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="neeruguard-{safe_slug}.csv"'},
        )

    pdf_bytes = build_pdf_export(export_payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="neeruguard-{safe_slug}.pdf"'},
    )
