"""Water-use records and paired dedicated-meter volume routes (PRD F6 & F9)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_building_token
from app.db import get_db
from app.models import Building, Record
from app.schemas import EvidenceClass, MeterVolumeResponse, RecordCreate, RecordResponse
from app.services.meter import compute_meter_volumes

router = APIRouter(prefix="/api/buildings/{building_id}", tags=["records"])


@router.post(
    "/records",
    response_model=RecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an evidence-labelled water-use or meter-reading record",
)
def create_record(
    payload: RecordCreate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> RecordResponse:
    """Persist a reported_use, dedicated_meter, or utility_meter record."""
    record = Record(
        building_id=building.id,
        evidence_class=payload.evidence_class,
        value_l=payload.value_l,
        units=payload.units,
        meter_id=payload.meter_id,
        recorded_date=payload.recorded_date,
        period_start=payload.period_start,
        period_end=payload.period_end,
        note=payload.note.strip() if payload.note else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return RecordResponse.model_validate(record)


@router.get(
    "/records",
    response_model=list[RecordResponse],
    summary="List evidence-labelled records for a building (requires X-Building-Token)",
)
def list_records(
    evidence_class: EvidenceClass | None = Query(default=None),
    date_from: str | None = Query(default=None, alias="from"),
    date_to: str | None = Query(default=None, alias="to"),
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> list[RecordResponse]:
    """Return records filtered by evidence class and date range."""
    stmt = select(Record).where(Record.building_id == building.id)
    if evidence_class is not None:
        stmt = stmt.where(Record.evidence_class == evidence_class)
    if date_from is not None and date_from.strip():
        stmt = stmt.where(Record.recorded_date >= date_from.strip())
    if date_to is not None and date_to.strip():
        stmt = stmt.where(Record.recorded_date <= date_to.strip())
    rows = db.scalars(stmt.order_by(Record.recorded_date.desc(), Record.created_at.desc())).all()
    return [RecordResponse.model_validate(r) for r in rows]


@router.get(
    "/meter-volume",
    response_model=MeterVolumeResponse,
    summary="Compute paired dedicated-meter volume between consecutive readings",
)
def get_meter_volume(
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> MeterVolumeResponse:
    """Compute volume differences per dedicated_meter meter_id; utility_meter rows are ignored."""
    rows = db.scalars(select(Record).where(Record.building_id == building.id)).all()
    return compute_meter_volumes(building.id, rows)
