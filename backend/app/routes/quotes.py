"""Tank quotation persistence routes (PRD F4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_building_or_404, require_building_token
from app.db import get_db
from app.models import Building, Quote
from app.schemas import QuoteCreate, QuoteResponse

router = APIRouter(prefix="/api/buildings/{building_id}/quotes", tags=["quotes"])


@router.post(
    "",
    response_model=QuoteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a supplier tank quotation for a building",
)
def create_quote(
    payload: QuoteCreate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> QuoteResponse:
    """Persist a tank quotation; footprint_m2 remains null when omitted."""
    quote = Quote(
        building_id=building.id,
        capacity_l=payload.capacity_l,
        installed_inr=payload.installed_inr,
        footprint_m2=payload.footprint_m2,
        supplier_note=payload.supplier_note.strip() if payload.supplier_note else None,
        observed_at=payload.observed_at,
    )
    db.add(quote)
    db.commit()
    db.refresh(quote)
    return QuoteResponse.model_validate(quote)


@router.get(
    "",
    response_model=list[QuoteResponse],
    summary="List saved supplier quotations for a building",
)
def list_quotes(building_id: str, db: Session = Depends(get_db)) -> list[QuoteResponse]:
    """Return all saved quotations for a building ordered by capacity."""
    get_building_or_404(building_id, db)
    rows = db.scalars(
        select(Quote).where(Quote.building_id == building_id).order_by(Quote.capacity_l.asc())
    ).all()
    return [QuoteResponse.model_validate(r) for r in rows]
