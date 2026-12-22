"""Maintenance task CRUD, idempotency, and append-only task_events routes (PRD F5)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_building_or_404, require_building_token
from app.db import get_db
from app.models import Building, Task, TaskEvent
from app.schemas import TaskCreate, TaskEventResponse, TaskPatch, TaskResponse, TaskStatus
from app.services.alerts import get_contact_or_404, send_task_alerts

router = APIRouter(prefix="/api/buildings/{building_id}/tasks", tags=["tasks"])

USER_REPORTED_COMPLETION = "user-reported completion"


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a maintenance task (idempotent via Idempotency-Key)",
)
def create_task(
    payload: TaskCreate,
    response: Response,
    building: Building = Depends(require_building_token),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Create an open maintenance task and write a 'created' task_event."""
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None

    if clean_key is not None:
        existing = db.scalar(
            select(Task).where(Task.building_id == building.id, Task.idempotency_key == clean_key)
        )
        if existing is not None:
            response.status_code = status.HTTP_200_OK
            return TaskResponse.model_validate(existing)

    contact = get_contact_or_404(payload.contact_id, building.id, db) if payload.contact_id else None
    now = datetime.now(timezone.utc)
    task = Task(
        building_id=building.id,
        issue_type=payload.issue_type,
        issue=payload.issue.strip(),
        assignee=payload.assignee.strip(),
        due_date=payload.due_date,
        status="open",
        note=payload.note.strip() if payload.note else None,
        evidence=None,
        completed_at=None,
        photo_ref=None,
        idempotency_key=clean_key,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if clean_key is not None:
            existing = db.scalar(
                select(Task).where(Task.building_id == building.id, Task.idempotency_key == clean_key)
            )
            if existing is not None:
                response.status_code = status.HTTP_200_OK
                return TaskResponse.model_validate(existing)
        raise

    db.add(
        TaskEvent(
            task_id=task.id,
            building_id=building.id,
            event_type="created",
            from_status=None,
            to_status="open",
            note=task.note,
            evidence=None,
            actor=task.assignee,
            created_at=now,
        )
    )
    # The fault is saved before anything is sent, so a provider problem never loses the report.
    db.commit()
    if contact is not None:
        send_task_alerts(db, building, task, contact)
    db.refresh(task)
    return TaskResponse.model_validate(task)


@router.get(
    "",
    response_model=list[TaskResponse],
    summary="List maintenance tasks with optional status, assignee, and due filters",
)
def list_tasks(
    building_id: str,
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    assignee: str | None = Query(default=None),
    due_before: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    """List maintenance tasks for a building."""
    get_building_or_404(building_id, db)
    stmt = select(Task).where(Task.building_id == building_id)
    if status_filter is not None:
        stmt = stmt.where(Task.status == status_filter)
    if assignee is not None and assignee.strip():
        stmt = stmt.where(Task.assignee == assignee.strip())
    if due_before is not None and due_before.strip():
        stmt = stmt.where(Task.due_date <= due_before.strip())
    rows = db.scalars(stmt.order_by(Task.due_date.asc(), Task.created_at.desc())).all()
    return [TaskResponse.model_validate(r) for r in rows]


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update or complete a maintenance task (JSON body) and append task_event",
)
def patch_task(
    task_id: str,
    payload: TaskPatch,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> TaskResponse:
    """Update a maintenance task using a JSON body and record an audit event."""
    task = db.get(Task, task_id)
    if task is None or task.building_id != building.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "task_id", "message": f"Task '{task_id}' not found for this building"}],
        )

    old_status = task.status
    now = datetime.now(timezone.utc)
    updated_fields = payload.model_fields_set - {"actor"}

    if "issue_type" in updated_fields and payload.issue_type is not None:
        task.issue_type = payload.issue_type
    if "issue" in updated_fields and payload.issue is not None:
        task.issue = payload.issue.strip()
    if "assignee" in updated_fields and payload.assignee is not None:
        task.assignee = payload.assignee.strip()
    if "due_date" in updated_fields and payload.due_date is not None:
        task.due_date = payload.due_date
    if "note" in updated_fields:
        task.note = payload.note.strip() if payload.note else None

    if "status" in updated_fields and payload.status is not None:
        task.status = payload.status
        if payload.status == "done":
            if old_status != "done" or task.completed_at is None:
                task.completed_at = now
            task.evidence = USER_REPORTED_COMPLETION
        else:
            task.completed_at = None
            task.evidence = None

    task.updated_at = now
    status_changed = old_status != task.status
    db.add(
        TaskEvent(
            task_id=task.id,
            building_id=building.id,
            event_type="status_changed" if status_changed else "updated",
            from_status=old_status,
            to_status=task.status,
            note=payload.note.strip() if payload.note else task.note,
            evidence=task.evidence,
            actor=payload.actor.strip() if payload.actor else task.assignee,
            created_at=now,
        )
    )
    db.commit()
    db.refresh(task)
    return TaskResponse.model_validate(task)


@router.get(
    "/{task_id}/events",
    response_model=list[TaskEventResponse],
    summary="List append-only audit events for a maintenance task",
)
def list_task_events(
    building_id: str,
    task_id: str,
    db: Session = Depends(get_db),
) -> list[TaskEventResponse]:
    """Return the chronological task_events audit trail for a task."""
    get_building_or_404(building_id, db)
    task = db.get(Task, task_id)
    if task is None or task.building_id != building_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "task_id", "message": f"Task '{task_id}' not found for this building"}],
        )
    events = db.scalars(
        select(TaskEvent)
        .where(TaskEvent.task_id == task_id, TaskEvent.building_id == building_id)
        .order_by(TaskEvent.created_at.asc())
    ).all()
    return [TaskEventResponse.model_validate(e) for e in events]
