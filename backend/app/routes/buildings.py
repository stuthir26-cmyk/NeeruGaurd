"""Building profile CRUD, PATCH version history, and cascade delete routes (PRD F1 & F9)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import generate_access_token, get_building_or_404, hash_token, require_building_token
from app.db import get_db
from app.models import Building, BuildingVersion, Photo
from app.schemas import (
    BuildingCreate,
    BuildingCreateResponse,
    BuildingPatch,
    BuildingResponse,
    BuildingSummaryResponse,
    BuildingVersionResponse,
)
from app.storage import get_photo_storage

router = APIRouter(prefix="/api/buildings", tags=["buildings"])


@router.post(
    "",
    response_model=BuildingCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a building profile and issue its access token",
)
def create_building(payload: BuildingCreate, db: Session = Depends(get_db)) -> BuildingCreateResponse:
    """Create a building profile, record version 1, and return the one-time access token."""
    raw_token = generate_access_token()
    now = datetime.now(timezone.utc)
    building = Building(
        name=payload.name.strip(),
        building_type=payload.building_type,
        locality=payload.locality.strip(),
        roof_m2=payload.roof_m2,
        factor=payload.factor,
        factor_confirmed=payload.factor_confirmed,
        existing_tank_l=payload.existing_tank_l,
        footprint_m2=payload.footprint_m2,
        occupants=payload.occupants,
        demand_l_day=payload.demand_l_day,
        budget_inr=payload.budget_inr,
        latitude=payload.latitude,
        longitude=payload.longitude,
        access_token_hash=hash_token(raw_token),
        is_synthetic=payload.is_synthetic,
        created_at=now,
        updated_at=now,
    )
    db.add(building)
    db.flush()

    initial_snapshot: dict[str, Any] = {
        "name": {"old": None, "new": building.name},
        "building_type": {"old": None, "new": building.building_type},
        "locality": {"old": None, "new": building.locality},
        "roof_m2": {"old": None, "new": building.roof_m2},
        "factor": {"old": None, "new": building.factor},
        "existing_tank_l": {"old": None, "new": building.existing_tank_l},
        "footprint_m2": {"old": None, "new": building.footprint_m2},
        "occupants": {"old": None, "new": building.occupants},
        "demand_l_day": {"old": None, "new": building.demand_l_day},
    }
    db.add(
        BuildingVersion(
            building_id=building.id,
            version_number=1,
            changed_by=payload.updated_by,
            changed_at=now,
            changed_fields=initial_snapshot,
        )
    )
    db.commit()
    db.refresh(building)

    return BuildingCreateResponse(
        **BuildingResponse.model_validate(building).model_dump(),
        access_token=raw_token,
    )


@router.get(
    "",
    response_model=list[BuildingSummaryResponse],
    summary="List registered buildings for the building switcher",
)
def list_buildings(db: Session = Depends(get_db)) -> list[BuildingSummaryResponse]:
    """Return building summaries without exposing access tokens or private records."""
    rows = db.scalars(select(Building).order_by(Building.created_at.desc())).all()
    return [BuildingSummaryResponse.model_validate(row) for row in rows]


@router.get(
    "/{building_id}",
    response_model=BuildingResponse,
    summary="Get a building profile",
)
def get_building(building_id: str, db: Session = Depends(get_db)) -> BuildingResponse:
    """Return the full profile for a single building."""
    building = get_building_or_404(building_id, db)
    return BuildingResponse.model_validate(building)


@router.patch(
    "/{building_id}",
    response_model=BuildingResponse,
    summary="Update a building profile and append a building_versions row",
)
def patch_building(
    payload: BuildingPatch,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> BuildingResponse:
    """Apply partial updates to a building profile and log changed fields."""
    changed_fields: dict[str, Any] = {}
    updatable = payload.model_fields_set - {"updated_by"}
    for field_name in sorted(updatable):
        new_val = getattr(payload, field_name)
        if isinstance(new_val, str):
            new_val = new_val.strip()
        old_val = getattr(building, field_name)
        if old_val != new_val:
            changed_fields[field_name] = {"old": old_val, "new": new_val}
            setattr(building, field_name, new_val)

    if changed_fields:
        now = datetime.now(timezone.utc)
        building.updated_at = now
        max_ver = db.scalar(
            select(func.max(BuildingVersion.version_number)).where(
                BuildingVersion.building_id == building.id
            )
        )
        next_ver = (max_ver or 0) + 1
        db.add(
            BuildingVersion(
                building_id=building.id,
                version_number=next_ver,
                changed_by=payload.updated_by,
                changed_at=now,
                changed_fields=changed_fields,
            )
        )
        db.commit()
        db.refresh(building)

    return BuildingResponse.model_validate(building)


@router.get(
    "/{building_id}/versions",
    response_model=list[BuildingVersionResponse],
    summary="List building profile edit history",
)
def list_building_versions(
    building_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[BuildingVersionResponse]:
    """Return chronological edit history for a building."""
    get_building_or_404(building_id, db)
    rows = db.scalars(
        select(BuildingVersion)
        .where(BuildingVersion.building_id == building_id)
        .order_by(BuildingVersion.version_number.asc())
        .limit(limit)
    ).all()
    return [BuildingVersionResponse.model_validate(r) for r in rows]


@router.delete(
    "/{building_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a building and cascade-remove all pilot records and photos",
)
def delete_building(
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Cascade delete a building, its plans, tasks, records, and stored photo blobs."""
    photos = db.scalars(select(Photo).where(Photo.building_id == building.id)).all()
    storage = get_photo_storage()
    for photo in photos:
        storage.delete(photo.storage_key)

    building_id = building.id
    db.delete(building)
    db.commit()
    return {"deleted": True, "building_id": building_id}
