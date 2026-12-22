"""Contacts to alert about faults, and the SMS and call attempts made for each task."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_building_token
from app.config import get_settings
from app.db import get_db
from app.models import Alert, Building, Contact, Task
from app.schemas import AlertCreate, AlertResponse, AlertSetupResponse, ContactCreate, ContactResponse
from app.services.alerts import alert_setup, get_contact_or_404, send_task_alerts

router = APIRouter(prefix="/api", tags=["alerts"])


@router.get("/alert-setup", response_model=AlertSetupResponse, summary="Show whether SMS and calls are set up")
def get_alert_setup() -> AlertSetupResponse:
    """Return provider names only, never keys."""
    return AlertSetupResponse(**alert_setup(get_settings()))


@router.get("/buildings/{building_id}/contacts", response_model=list[ContactResponse], summary="List contacts")
def list_contacts(
    building: Building = Depends(require_building_token), db: Session = Depends(get_db)
) -> list[ContactResponse]:
    """List the people registered for this building."""
    rows = db.scalars(select(Contact).where(Contact.building_id == building.id).order_by(Contact.created_at)).all()
    return [ContactResponse.model_validate(r) for r in rows]


@router.post(
    "/buildings/{building_id}/contacts",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a person to alert",
)
def create_contact(
    payload: ContactCreate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> ContactResponse:
    """Register a contact once per phone number."""
    contact = Contact(building_id=building.id, **payload.model_dump(exclude={"consent"}))
    db.add(contact)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=[{"field": "phone", "message": "This number is already registered for the building"}],
        ) from exc
    return ContactResponse.model_validate(contact)


@router.delete(
    "/buildings/{building_id}/contacts/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a contact and their phone number",
)
def delete_contact(
    contact_id: str,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> None:
    """Delete the contact; past alerts keep the name but never held the number."""
    db.delete(get_contact_or_404(contact_id, building.id, db))
    db.commit()


@router.get("/buildings/{building_id}/alerts", response_model=list[AlertResponse], summary="List alerts")
def list_alerts(
    building: Building = Depends(require_building_token), db: Session = Depends(get_db)
) -> list[AlertResponse]:
    """List every SMS and call attempt for the building, oldest first."""
    rows = db.scalars(select(Alert).where(Alert.building_id == building.id).order_by(Alert.created_at)).all()
    return [AlertResponse.model_validate(r) for r in rows]


@router.post(
    "/buildings/{building_id}/tasks/{task_id}/alerts",
    response_model=list[AlertResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Alert a contact about an existing task, or try again",
)
def alert_for_task(
    task_id: str,
    payload: AlertCreate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> list[AlertResponse]:
    """Send now and return the outcome of each channel."""
    task = db.get(Task, task_id)
    if task is None or task.building_id != building.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "task_id", "message": f"Task '{task_id}' not found for this building"}],
        )
    contact = get_contact_or_404(payload.contact_id, building.id, db)
    return [AlertResponse.model_validate(a) for a in send_task_alerts(db, building, task, contact)]
