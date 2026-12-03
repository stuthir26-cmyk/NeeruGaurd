"""Private consented task photo upload with EXIF stripping (PRD F5 & F9)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.auth import require_building_token
from app.config import get_settings
from app.db import get_db
from app.models import Building, Photo, Task, TaskEvent
from app.schemas import PhotoUploadResponse
from app.storage import PhotoValidationError, get_photo_storage, sanitize_photo

router = APIRouter(prefix="/api/buildings/{building_id}/tasks/{task_id}/photo", tags=["photos"])


@router.post(
    "",
    response_model=PhotoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a consented JPEG/PNG/WebP task photo with EXIF location stripped",
)
async def upload_task_photo(
    task_id: str,
    consent: bool = Form(..., description="Explicit user consent required before storing a photo"),
    file: UploadFile = File(..., description="JPEG, PNG, or WebP photo up to 5 MB"),
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> PhotoUploadResponse:
    """Validate consent, type, and size, strip EXIF metadata, and save to private storage."""
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"field": "consent", "message": "Explicit consent is required before storing a photo"}],
        )

    task = db.get(Task, task_id)
    if task is None or task.building_id != building.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "task_id", "message": f"Task '{task_id}' not found for this building"}],
        )

    if file.content_type and file.content_type.lower() not in {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "application/octet-stream",
    }:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=[{"field": "file", "message": "Only JPEG, PNG, and WebP images are accepted"}],
        )

    settings = get_settings()
    raw_bytes = await file.read(settings.max_photo_bytes + 1)

    try:
        clean_bytes, content_type, ext = sanitize_photo(raw_bytes, max_bytes=settings.max_photo_bytes)
    except PhotoValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=[{"field": exc.field, "message": exc.message}],
        ) from exc

    photo_id = str(uuid.uuid4())
    storage_key = f"{building.id}/{task.id}/{photo_id}{ext}"
    storage = get_photo_storage()
    storage.save(storage_key, clean_bytes)

    now = datetime.now(timezone.utc)
    photo = Photo(
        id=photo_id,
        building_id=building.id,
        task_id=task.id,
        storage_key=storage_key,
        content_type=content_type,
        size_bytes=len(clean_bytes),
        consent_given=True,
        exif_stripped=True,
        created_at=now,
    )
    db.add(photo)
    task.photo_ref = photo.id
    task.updated_at = now

    db.add(
        TaskEvent(
            task_id=task.id,
            building_id=building.id,
            event_type="photo_attached",
            from_status=task.status,
            to_status=task.status,
            note=f"Photo {photo.id} stored privately ({content_type}, EXIF stripped)",
            evidence=task.evidence,
            actor=task.assignee,
            created_at=now,
        )
    )
    db.commit()
    db.refresh(photo)
    return PhotoUploadResponse.model_validate(photo)
