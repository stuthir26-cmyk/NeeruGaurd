"""Pydantic v2 schemas for rainfall, simulation, comparison, and persistence APIs."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _validate_iso_date(value: str, field_name: str) -> str:
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an ISO date YYYY-MM-DD") from exc
    return value


class FieldErrorSchema(BaseModel):
    """Consistent field-level error payload (M3 -> M1 contract)."""

    field: str
    message: str


class RainDaySchema(BaseModel):
    """Single day rainfall record."""

    date: str = Field(..., description="ISO date YYYY-MM-DD")
    rainfall_mm: float = Field(..., ge=0.0, description="Daily rainfall in mm")


class YearRangeResponse(BaseModel):
    """Allowed historical year range derived from current date."""

    min_year: int
    max_year: int


class RowErrorSchema(BaseModel):
    """Per-row CSV validation error."""

    row: int
    field: str
    message: str


class RainfallSeriesResponse(BaseModel):
    """Validated rainfall series with provenance metadata (M2 -> M3 rainfall_runs contract)."""

    source: str
    model: str
    latitude: float | None = None
    longitude: float | None = None
    start_date: str
    end_date: str
    fetched_at: str
    sha256: str
    day_count: int
    complete_year: bool
    missing_date_count: int
    days: list[RainDaySchema]


class SimulateRequest(BaseModel):
    """Request payload for POST /api/simulate."""

    roof_m2: float = Field(..., gt=0.0)
    factor: float = Field(..., ge=0.0, le=1.0)
    demand_l_day: float = Field(..., ge=0.0)
    capacity_l: float = Field(..., ge=0.0)
    opening_l: float = Field(default=0.0, ge=0.0)
    rainfall: list[RainDaySchema] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_opening_not_above_capacity(self) -> "SimulateRequest":
        if self.opening_l > self.capacity_l:
            raise ValueError("opening_l cannot exceed capacity_l")
        return self


class DailySimulationRowSchema(BaseModel):
    """Daily simulation row."""

    date: str
    rainfall_mm: float
    opening_l: float
    capture_l: float
    overflow_l: float
    available_l: float
    used_l: float
    end_storage_l: float
    shortfall_l: float
    fully_covered: bool
    empty: bool


class SimulationTotalsSchema(BaseModel):
    """Aggregated simulation totals."""

    captured_l: float
    used_l: float
    overflow_l: float
    shortfall_l: float
    fully_covered_days: int
    empty_days: int
    end_storage_l: float
    demand_total_l: float


class SimulateResponse(BaseModel):
    """Response payload for POST /api/simulate."""

    totals: SimulationTotalsSchema
    daily: list[DailySimulationRowSchema]
    complete_year: bool
    day_count: int
    assumption: str


class CandidateOptionInput(BaseModel):
    """Candidate tank option with optional supplier quote."""

    capacity_l: float = Field(..., ge=0.0)
    installed_inr: float | None = Field(default=None, ge=0.0)
    footprint_m2: float | None = Field(default=None, gt=0.0)
    supplier_note: str | None = None


class RecommendationSchema(BaseModel):
    """Recommendation rule result for 'Why this suggestion?'."""

    rule: str
    text: str
    inputs: dict[str, Any]


class CompareRequest(BaseModel):
    """Request payload for POST /api/compare."""

    roof_m2: float = Field(..., gt=0.0)
    factor: float = Field(..., ge=0.0, le=1.0)
    factor_confirmed: bool = False
    demand_l_day: float = Field(..., ge=0.0)
    baseline_capacity_l: float = Field(..., ge=0.0)
    opening_l: float = Field(default=0.0, ge=0.0)
    rainfall: list[RainDaySchema] = Field(..., min_length=1)
    options: list[CandidateOptionInput] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_opening(self) -> "CompareRequest":
        for opt in self.options:
            if self.opening_l > opt.capacity_l:
                raise ValueError(
                    f"opening_l ({self.opening_l}) cannot exceed candidate capacity_l ({opt.capacity_l})"
                )
        return self


class ComparedOptionResponse(BaseModel):
    """Comparison outcome for one candidate capacity."""

    capacity_l: float
    installed_inr: float | None = None
    footprint_m2: float | None = None
    supplier_note: str | None = None
    totals: SimulationTotalsSchema
    incremental_used_l: float
    inr_per_incremental_l: float | None = None
    recommendation: RecommendationSchema


class CompareResponse(BaseModel):
    """Response payload for POST /api/compare."""

    baseline_capacity_l: float
    baseline_totals: SimulationTotalsSchema
    options: list[ComparedOptionResponse]
    complete_year: bool
    day_count: int
    assumption: str
    recommendation: RecommendationSchema


# ---------------------------------------------------------------------------
# Member 3 schemas: Buildings, Versions, Quotes, Plans, Tasks, Records, Photos
# ---------------------------------------------------------------------------

BuildingType = Literal["hostel", "apartment", "school"]
IssueType = Literal["no_water", "blocked_gutter", "filter_cleaning", "leak", "other"]
AlertChannelChoice = Literal["sms", "call", "both"]
TaskStatus = Literal["open", "in_progress", "done"]
EvidenceClass = Literal["reported_use", "dedicated_meter", "utility_meter"]


class BuildingCreate(BaseModel):
    """Create a building profile (PRD F1)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Kengeri Hostel A",
                "building_type": "hostel",
                "locality": "Kengeri, Bengaluru",
                "roof_m2": 100.0,
                "factor": 0.8,
                "factor_confirmed": False,
                "existing_tank_l": 1000.0,
                "footprint_m2": 3.0,
                "occupants": 20,
                "demand_l_day": 500.0,
                "budget_inr": 50000.0,
                "latitude": 12.9144,
                "longitude": 77.4870,
                "is_synthetic": True,
            }
        }
    )

    name: str = Field(..., min_length=1, max_length=200)
    building_type: BuildingType
    locality: str = Field(..., min_length=1, max_length=200)
    roof_m2: float = Field(..., gt=0.0)
    factor: float = Field(default=0.8, ge=0.0, le=1.0)
    factor_confirmed: bool = False
    existing_tank_l: float = Field(..., ge=0.0)
    footprint_m2: float | None = Field(default=None, gt=0.0)
    occupants: int = Field(..., gt=0)
    demand_l_day: float = Field(..., ge=0.0)
    budget_inr: float | None = Field(default=None, ge=0.0)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    is_synthetic: bool = False
    updated_by: str = Field(default="building_manager", min_length=1, max_length=120)


class BuildingPatch(BaseModel):
    """Partial update to a building profile; writes a building_versions row."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "roof_m2": 120.0,
                "demand_l_day": 600.0,
                "footprint_m2": 3.5,
                "updated_by": "building_manager",
            }
        }
    )

    name: str | None = Field(default=None, min_length=1, max_length=200)
    building_type: BuildingType | None = None
    locality: str | None = Field(default=None, min_length=1, max_length=200)
    roof_m2: float | None = Field(default=None, gt=0.0)
    factor: float | None = Field(default=None, ge=0.0, le=1.0)
    factor_confirmed: bool | None = None
    existing_tank_l: float | None = Field(default=None, ge=0.0)
    footprint_m2: float | None = Field(default=None, gt=0.0)
    occupants: int | None = Field(default=None, gt=0)
    demand_l_day: float | None = Field(default=None, ge=0.0)
    budget_inr: float | None = Field(default=None, ge=0.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    updated_by: str = Field(default="building_manager", min_length=1, max_length=120)


class BuildingResponse(BaseModel):
    """Building profile representation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    building_type: BuildingType
    locality: str
    roof_m2: float
    factor: float
    factor_confirmed: bool
    existing_tank_l: float
    footprint_m2: float | None
    occupants: int
    demand_l_day: float
    budget_inr: float | None
    latitude: float
    longitude: float
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class BuildingCreateResponse(BuildingResponse):
    """Returned once on building creation with its per-building access token."""

    access_token: str


class BuildingSummaryResponse(BaseModel):
    """Compact building entry for the UI building switcher."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    building_type: BuildingType
    locality: str
    roof_m2: float
    existing_tank_l: float
    is_synthetic: bool
    updated_at: datetime


class BuildingVersionResponse(BaseModel):
    """Audit row for building profile edits."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    version_number: int
    changed_by: str
    changed_at: datetime
    changed_fields: dict[str, Any]


class QuoteCreate(BaseModel):
    """Supplier tank quotation for a building."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "capacity_l": 2000.0,
                "installed_inr": 26000.0,
                "footprint_m2": 2.2,
                "supplier_note": "Local syntax dealer quote incl. base plumbing",
                "observed_at": "2026-11-20",
            }
        }
    )

    capacity_l: float = Field(..., gt=0.0)
    installed_inr: float = Field(..., ge=0.0)
    footprint_m2: float | None = Field(default=None, gt=0.0)
    supplier_note: str | None = Field(default=None, max_length=500)
    observed_at: str | None = Field(default=None, max_length=40)

    @field_validator("observed_at")
    @classmethod
    def check_observed_at(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        # Accept YYYY-MM-DD or ISO datetime
        try:
            date.fromisoformat(value)
        except ValueError:
            try:
                datetime.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("observed_at must be ISO date YYYY-MM-DD or ISO datetime") from exc
        return value


class QuoteResponse(BaseModel):
    """Saved supplier tank quotation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    capacity_l: float
    installed_inr: float
    footprint_m2: float | None
    supplier_note: str | None
    observed_at: str | None
    created_at: datetime


class MonthlyBalanceSchema(BaseModel):
    """Monthly water balance rollup for chart and export."""

    month: str
    captured_l: float
    used_l: float
    overflow_l: float


class RainfallRunSummary(BaseModel):
    """Rainfall run provenance metadata stored with a saved plan."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    source: str
    model: str
    latitude: float | None
    longitude: float | None
    start_date: str
    end_date: str
    fetched_at: str
    sha256: str
    day_count: int
    complete_year: bool
    missing_date_count: int


class PlanCreate(BaseModel):
    """Save a selected tank option using the authoritative server calculation engine."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "capacity_l": 2000.0,
                "opening_l": 0.0,
                "quote_id": None,
                "factor_confirmed": False,
                "rainfall_run": {
                    "source": "uploaded_csv",
                    "model": "measured_csv",
                    "latitude": 12.9144,
                    "longitude": 77.4870,
                    "start_date": "2024-01-01",
                    "end_date": "2024-01-02",
                    "fetched_at": "2026-11-28T00:00:00+00:00",
                    "sha256": "0" * 64,
                    "day_count": 2,
                    "complete_year": False,
                    "missing_date_count": 364,
                    "days": [
                        {"date": "2024-01-01", "rainfall_mm": 0.0},
                        {"date": "2024-01-02", "rainfall_mm": 20.0},
                    ],
                },
            }
        }
    )

    capacity_l: float = Field(..., ge=0.0)
    opening_l: float = Field(default=0.0, ge=0.0)
    quote_id: str | None = None
    factor_confirmed: bool | None = None
    rainfall_run: RainfallSeriesResponse

    @model_validator(mode="after")
    def validate_plan_opening(self) -> "PlanCreate":
        if self.opening_l > self.capacity_l:
            raise ValueError("opening_l cannot exceed capacity_l")
        if not self.rainfall_run.days:
            raise ValueError("rainfall_run.days cannot be empty")
        return self


class PlanResponse(BaseModel):
    """Persisted tank plan with authoritative simulation results and provenance."""

    id: str
    building_id: str
    rainfall_run_id: str
    quote_id: str | None
    capacity_l: float
    opening_l: float
    baseline_capacity_l: float
    incremental_used_l: float
    totals: SimulationTotalsSchema
    monthly: list[MonthlyBalanceSchema]
    recommendation: RecommendationSchema
    assumption: str
    rainfall_run: RainfallRunSummary
    is_active: bool
    created_at: datetime


class TaskCreate(BaseModel):
    """Create a maintenance task (PRD F5)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "issue_type": "filter_cleaning",
                "issue": "First-flush filter clogged with leaves",
                "assignee": "Caretaker",
                "due_date": "2026-12-02",
                "note": "Check mesh screen before next rain",
            }
        }
    )

    issue_type: IssueType
    issue: str = Field(..., min_length=1, max_length=500)
    assignee: str = Field(..., min_length=1, max_length=120)
    due_date: str
    note: str | None = Field(default=None, max_length=1000)
    contact_id: str | None = Field(default=None, description="Registered contact to text or call right away")

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, value: str) -> str:
        return _validate_iso_date(value, "due_date")


class TaskPatch(BaseModel):
    """JSON body to update or complete a maintenance task."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "done",
                "note": "Leaves removed and filter flushed",
                "actor": "Caretaker",
            }
        }
    )

    status: TaskStatus | None = None
    note: str | None = Field(default=None, max_length=1000)
    assignee: str | None = Field(default=None, min_length=1, max_length=120)
    due_date: str | None = None
    issue_type: IssueType | None = None
    issue: str | None = Field(default=None, min_length=1, max_length=500)
    actor: str | None = Field(default=None, max_length=120)

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_iso_date(value, "due_date")


class TaskResponse(BaseModel):
    """Maintenance task response."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    issue_type: IssueType
    issue: str
    assignee: str
    due_date: str
    status: TaskStatus
    note: str | None
    evidence: str | None
    completed_at: datetime | None
    photo_ref: str | None
    created_at: datetime
    updated_at: datetime


class TaskEventResponse(BaseModel):
    """Append-only maintenance task audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    building_id: str
    event_type: str
    from_status: str | None
    to_status: str
    note: str | None
    evidence: str | None
    actor: str | None
    created_at: datetime


def normalize_indian_mobile(value: str) -> str:
    """Return +91XXXXXXXXXX for the usual ways people write an Indian mobile number."""
    digits = re.sub(r"[\s().-]", "", value)
    match = re.fullmatch(r"(?:\+?91|0)?([6-9][0-9]{9})", digits)
    if match is None:
        raise ValueError("Enter a 10-digit Indian mobile number")
    return f"+91{match.group(1)}"


class ContactCreate(BaseModel):
    """Register a person to alert when a fault is reported."""

    name: str = Field(..., min_length=1, max_length=120)
    role: str = Field(..., min_length=1, max_length=80)
    phone: str = Field(..., max_length=30)
    channel: AlertChannelChoice = "sms"
    issue_types: list[IssueType] = Field(..., min_length=1)
    consent: Literal[True] = Field(..., description="The person agreed to get fault alerts on this number")

    @field_validator("name", "role")
    @classmethod
    def check_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value.strip()

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        return normalize_indian_mobile(value)

    @field_validator("issue_types")
    @classmethod
    def drop_repeats(cls, value: list[IssueType]) -> list[IssueType]:
        return list(dict.fromkeys(value))


class ContactResponse(BaseModel):
    """Registered contact (needs the building access code, because it holds a phone number)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    name: str
    role: str
    phone: str
    channel: AlertChannelChoice
    issue_types: list[IssueType]
    created_at: datetime


class AlertCreate(BaseModel):
    """Alert a contact about an existing task."""

    contact_id: str


class AlertResponse(BaseModel):
    """One SMS or call attempt. 'accepted' means the provider took it, not that it was delivered."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    contact_id: str | None
    contact_name: str
    channel: Literal["sms", "call"]
    status: Literal["sending", "accepted", "failed", "not_configured", "limit_reached"]
    provider: str | None
    error: str | None
    message: str
    created_at: datetime


class AlertSetupResponse(BaseModel):
    """Which provider sends each kind of alert, or null when none is set up."""

    sms: str | None
    call: str | None


class RecordCreate(BaseModel):
    """Create an evidence-labelled water-use or meter-reading record (PRD F6)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "evidence_class": "dedicated_meter",
                "value_l": 11350.0,
                "units": "L",
                "meter_id": "RM-01",
                "recorded_date": "2026-11-27",
                "period_start": "2026-11-15",
                "period_end": "2026-11-27",
                "note": "Rainwater line reading after filter clean",
            }
        }
    )

    evidence_class: EvidenceClass
    value_l: float = Field(..., ge=0.0)
    units: Literal["L"] = "L"
    meter_id: str | None = Field(default=None, max_length=80)
    recorded_date: str
    period_start: str | None = None
    period_end: str | None = None
    note: str | None = Field(default=None, max_length=500)

    @field_validator("recorded_date")
    @classmethod
    def check_recorded_date(cls, value: str) -> str:
        return _validate_iso_date(value, "recorded_date")

    @field_validator("period_start", "period_end")
    @classmethod
    def check_optional_period_dates(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        return _validate_iso_date(value, "period_date")

    @model_validator(mode="after")
    def validate_period_and_meter(self) -> "RecordCreate":
        if self.meter_id is not None:
            cleaned = self.meter_id.strip()
            self.meter_id = cleaned or None
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("period_end cannot be earlier than period_start")
        return self


class RecordResponse(BaseModel):
    """Persisted water-use or meter record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    evidence_class: EvidenceClass
    value_l: float
    units: Literal["L"]
    meter_id: str | None
    recorded_date: str
    period_start: str | None
    period_end: str | None
    note: str | None
    created_at: datetime


class MeterReadingInterval(BaseModel):
    """Volume between two consecutive dedicated-meter readings."""

    meter_id: str
    from_date: str
    to_date: str
    from_value_l: float
    to_value_l: float
    difference_l: float
    usable_volume_l: float | None
    units: Literal["L"] = "L"
    status: Literal["ok", "meter_reset_or_error"]
    flag: str | None = None


class MeterSummary(BaseModel):
    """Paired reading summary for one dedicated rainwater meter_id."""

    meter_id: str
    reading_count: int
    valid_pair_count: int
    reset_or_error_count: int
    total_measured_l: float
    units: Literal["L"] = "L"
    intervals: list[MeterReadingInterval]


class MeterVolumeResponse(BaseModel):
    """Paired dedicated-meter volume calculation for a building."""

    building_id: str
    status: Literal["paired_readings_available", "no_paired_readings"]
    total_measured_l: float | None
    units: Literal["L"] = "L"
    meters: list[MeterSummary]
    utility_meter_excluded_note: str


class PhotoUploadResponse(BaseModel):
    """Metadata returned when a task photo is uploaded privately."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    building_id: str
    task_id: str
    content_type: str
    size_bytes: int
    consent_given: bool
    exif_stripped: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Site schemas: roof outlines, automatic rainfall, tank-size estimate
# ---------------------------------------------------------------------------

Position = tuple[float, float]  # [lon, lat]


class FootprintSchema(BaseModel):
    """One building outline near the chosen place."""

    id: str
    dataset: str
    from_satellite: bool
    confidence: float | None
    name: str | None
    num_floors: int | None
    area_m2: float
    distance_m: float
    polygons: list[list[list[Position]]]
    release: str


class FootprintsResponse(BaseModel):
    """Outlines near a place, nearest first, and the one that was picked automatically."""

    latitude: float
    longitude: float
    attribution: str
    detected_id: str | None
    footprints: list[FootprintSchema]


class PlaceSchema(BaseModel):
    """Search result for a place name."""

    name: str
    latitude: float
    longitude: float


class RoofPart(BaseModel):
    """One saved piece of a roof."""

    dataset: str
    source_id: str | None = None
    release: str | None = None
    confidence: float | None = None
    area_m2: float
    polygons: list[list[list[Position]]]


class RoofUpdate(BaseModel):
    """Choose detected outlines by id, or send outlines drawn on the map."""

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    footprint_ids: list[str] = Field(default_factory=list, max_length=50)
    drawn: list[list[Position]] = Field(default_factory=list, max_length=20)
    locality: str | None = Field(default=None, min_length=1, max_length=200)
    updated_by: str = Field(default="building_manager", min_length=1, max_length=120)

    @field_validator("drawn")
    @classmethod
    def check_drawn(cls, value: list[list[Position]]) -> list[list[Position]]:
        for ring in value:
            if not 3 <= len(ring) <= 200:
                raise ValueError("a drawn outline needs 3 to 200 corners")
            if any(not (-180 <= lon <= 180 and -90 <= lat <= 90) for lon, lat in ring):
                raise ValueError("a drawn corner is outside the map")
        return value

    @model_validator(mode="after")
    def check_any(self) -> "RoofUpdate":
        if not self.footprint_ids and not self.drawn:
            raise ValueError("choose or draw at least one roof outline")
        return self


class RoofOutlineResponse(BaseModel):
    """The outline behind a building's current roof area; null when never detected."""

    area_m2: float
    parts: list[RoofPart]
    created_at: datetime


class YearTotalSchema(BaseModel):
    """Rainfall total for one complete year."""

    year: int
    rainfall_mm: float


class CurrentRainSchema(BaseModel):
    """This year so far, compared with the same dates in the earlier years."""

    as_of: str
    year_to_date_mm: float
    usual_to_date_mm: float
    last_30_days_mm: float


class SiteRainfallResponse(BaseModel):
    """Automatic rainfall for a place."""

    average_year_mm: float
    years: list[YearTotalSchema]
    current: CurrentRainSchema | None
    latest_year: RainfallSeriesResponse


class SizingRequest(BaseModel):
    """Inputs for the automatic tank-size estimate."""

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    roof_m2: float = Field(..., gt=0.0)
    factor: float = Field(..., ge=0.0, le=1.0)
    demand_l_day: float = Field(..., ge=0.0)
    existing_tank_l: float = Field(..., ge=0.0)


class SizeResultSchema(BaseModel):
    """Average yearly outcome for one tank size."""

    capacity_l: float
    used_l_year: float
    overflow_l_year: float
    covered_days_year: float
    turns_per_year: float


class SizingResponse(BaseModel):
    """Suggested total storage with the years and figures behind it."""

    recommended_l: float
    extra_needed_l: float
    captured_l_year: float
    demand_l_year: float
    min_turns_per_year: float
    first_year: int
    last_year: int
    options: list[SizeResultSchema]
