"""Pydantic v2 schemas for rainfall provenance, simulation, and comparison APIs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator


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
    footprint_m2: float | None = Field(default=None, ge=0.0)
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
