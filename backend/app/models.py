"""Typed SQLAlchemy 2.x models for NeeruGuard persistence (PRD §7 & §9)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Building(Base):
    """Registered building profile and water-demand assumptions."""

    __tablename__ = "buildings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    building_type: Mapped[str] = mapped_column(String(32), nullable=False)
    locality: Mapped[str] = mapped_column(String(200), nullable=False)
    roof_m2: Mapped[float] = mapped_column(Float, nullable=False)
    factor: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    factor_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    existing_tank_l: Mapped[float] = mapped_column(Float, nullable=False)
    footprint_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    occupants: Mapped[int] = mapped_column(Integer, nullable=False)
    demand_l_day: Mapped[float] = mapped_column(Float, nullable=False)
    budget_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    access_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    versions: Mapped[list["BuildingVersion"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    quotes: Mapped[list["Quote"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    rainfall_runs: Mapped[list["RainfallRun"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    plans: Mapped[list["Plan"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    task_events: Mapped[list["TaskEvent"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    records: Mapped[list["Record"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    photos: Mapped[list["Photo"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )
    contacts: Mapped[list["Contact"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", passive_deletes=True
    )


class BuildingVersion(Base):
    """Audit trail of building profile edits (who, when, changed fields)."""

    __tablename__ = "building_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    changed_fields: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    building: Mapped["Building"] = relationship(back_populates="versions")


class RoofOutline(Base):
    """Roof outline behind a building's roof area, with where it came from."""

    __tablename__ = "roof_outlines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    area_m2: Mapped[float] = mapped_column(Float, nullable=False)
    parts_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Quote(Base):
    """Supplier tank quotation linked to a building."""

    __tablename__ = "quotes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    capacity_l: Mapped[float] = mapped_column(Float, nullable=False)
    installed_inr: Mapped[float] = mapped_column(Float, nullable=False)
    footprint_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    supplier_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="quotes")


class RainfallRun(Base):
    """Persisted rainfall series snapshot with provenance metadata (M2 -> M3 contract)."""

    __tablename__ = "rainfall_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    fetched_at: Mapped[str] = mapped_column(String(64), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    day_count: Mapped[int] = mapped_column(Integer, nullable=False)
    complete_year: Mapped[bool] = mapped_column(Boolean, nullable=False)
    missing_date_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    series_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="rainfall_runs")
    plans: Mapped[list["Plan"]] = relationship(
        back_populates="rainfall_run", cascade="all, delete-orphan", passive_deletes=True
    )


class Plan(Base):
    """Saved tank plan computed by the authoritative server simulation engine."""

    __tablename__ = "plans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rainfall_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("rainfall_runs.id", ondelete="CASCADE"), nullable=False
    )
    quote_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("quotes.id", ondelete="SET NULL"), nullable=True
    )
    capacity_l: Mapped[float] = mapped_column(Float, nullable=False)
    opening_l: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_capacity_l: Mapped[float] = mapped_column(Float, nullable=False)
    incremental_used_l: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    totals_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    monthly_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    recommendation_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    assumption: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="plans")
    rainfall_run: Mapped["RainfallRun"] = relationship(back_populates="plans")
    quote: Mapped["Quote | None"] = relationship()


class Task(Base):
    """Maintenance task assigned to a responsible person."""

    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("building_id", "idempotency_key", name="uq_tasks_building_idempotency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    issue_type: Mapped[str] = mapped_column(String(32), nullable=False)
    issue: Mapped[str] = mapped_column(Text, nullable=False)
    assignee: Mapped[str] = mapped_column(String(120), nullable=False)
    due_date: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    photo_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    building: Mapped["Building"] = relationship(back_populates="tasks")
    events: Mapped[list["TaskEvent"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", passive_deletes=True
    )
    photos: Mapped[list["Photo"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", passive_deletes=True
    )
    alerts: Mapped[list["Alert"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class TaskEvent(Base):
    """Append-only maintenance task audit event."""

    __tablename__ = "task_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    task: Mapped["Task"] = relationship(back_populates="events")
    building: Mapped["Building"] = relationship(back_populates="task_events")


class Record(Base):
    """Evidence-labelled water-use or meter-reading record."""

    __tablename__ = "records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_class: Mapped[str] = mapped_column(String(32), nullable=False)
    value_l: Mapped[float] = mapped_column(Float, nullable=False)
    units: Mapped[str] = mapped_column(String(8), nullable=False, default="L")
    meter_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    recorded_date: Mapped[str] = mapped_column(String(10), nullable=False)
    period_start: Mapped[str | None] = mapped_column(String(10), nullable=True)
    period_end: Mapped[str | None] = mapped_column(String(10), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="records")


class Photo(Base):
    """Private maintenance task photo metadata (never served publicly)."""

    __tablename__ = "photos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False)
    exif_stripped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="photos")
    task: Mapped["Task"] = relationship(back_populates="photos")


class Contact(Base):
    """Person (such as a plumber) who is texted or called when a fault is reported."""

    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("building_id", "phone", name="uq_contacts_building_phone"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(80), nullable=False)
    phone: Mapped[str] = mapped_column(String(16), nullable=False)
    channel: Mapped[str] = mapped_column(String(8), nullable=False, default="sms")
    issue_types: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    building: Mapped["Building"] = relationship(back_populates="contacts")


class Alert(Base):
    """One SMS or call attempt for a task. The phone number stays on the contact only."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    building_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contact_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True
    )
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    channel: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    provider_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
