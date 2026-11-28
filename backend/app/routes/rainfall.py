"""FastAPI routes for rainfall retrieval, year bounds, and CSV upload."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.schemas import RainDaySchema, RainfallSeriesResponse, YearRangeResponse
from rainfall import (
    RainfallUpstreamError,
    RainfallValidationError,
    allowed_year_range,
    fetch_open_meteo_year,
    parse_rainfall_csv,
)

router = APIRouter(prefix="/api/rainfall", tags=["rainfall"])


@router.get("/years", response_model=YearRangeResponse)
def get_rainfall_years() -> YearRangeResponse:
    """Return the allowed historical year range (1940 to last full year)."""
    settings = get_settings()
    min_year, max_year = allowed_year_range(
        min_year=settings.min_historical_year,
        tz_name=settings.timezone,
    )
    return YearRangeResponse(min_year=min_year, max_year=max_year)


@router.get("", response_model=RainfallSeriesResponse)
def get_historical_rainfall(
    year: int = Query(..., description="Historical calendar year (1940 to last full year)"),
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitude"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Longitude"),
) -> RainfallSeriesResponse:
    """Fetch a complete historical year from Open-Meteo ERA5 with provenance metadata."""
    settings = get_settings()
    try:
        series = fetch_open_meteo_year(
            year=year,
            lat=lat,
            lon=lon,
            base_url=settings.open_meteo_base_url,
            timeout_s=settings.open_meteo_timeout_s,
            min_year=settings.min_historical_year,
            tz_name=settings.timezone,
        )
    except RainfallValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=[asdict(e) for e in exc.errors],
        ) from exc
    except RainfallUpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return RainfallSeriesResponse(
        source=series.source,
        model=series.model,
        latitude=series.latitude,
        longitude=series.longitude,
        start_date=series.start_date,
        end_date=series.end_date,
        fetched_at=series.fetched_at,
        sha256=series.sha256,
        day_count=series.day_count,
        complete_year=series.complete_year,
        missing_date_count=series.missing_date_count,
        days=[RainDaySchema(date=d.date, rainfall_mm=d.rainfall_mm) for d in series.days],
    )


@router.post("/upload", response_model=RainfallSeriesResponse)
async def upload_rainfall_csv(file: UploadFile = File(...)) -> RainfallSeriesResponse | JSONResponse:
    """Validate an uploaded `date,rainfall_mm` CSV and return per-row errors in 422."""
    settings = get_settings()
    raw_bytes = await file.read(settings.max_csv_bytes + 1)
    try:
        series = parse_rainfall_csv(raw_bytes, max_bytes=settings.max_csv_bytes)
    except RainfallValidationError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": [asdict(e) for e in exc.errors]},
        )

    return RainfallSeriesResponse(
        source=series.source,
        model=series.model,
        latitude=series.latitude,
        longitude=series.longitude,
        start_date=series.start_date,
        end_date=series.end_date,
        fetched_at=series.fetched_at,
        sha256=series.sha256,
        day_count=series.day_count,
        complete_year=series.complete_year,
        missing_date_count=series.missing_date_count,
        days=[RainDaySchema(date=d.date, rainfall_mm=d.rainfall_mm) for d in series.days],
    )
