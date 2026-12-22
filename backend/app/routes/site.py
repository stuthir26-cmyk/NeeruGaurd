"""Automatic site data: roof outlines from satellite imagery, rainfall and tank size."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_building_or_404, require_building_token
from app.config import get_settings
from app.db import get_db
from app.models import Building, BuildingVersion, RoofOutline
from app.schemas import (
    BuildingResponse,
    CurrentRainSchema,
    FootprintSchema,
    FootprintsResponse,
    PlaceSchema,
    RainDaySchema,
    RainfallSeriesResponse,
    RoofOutlineResponse,
    RoofPart,
    RoofUpdate,
    SiteRainfallResponse,
    SizeResultSchema,
    SizingRequest,
    SizingResponse,
    YearTotalSchema,
)
from footprints import ATTRIBUTION, FootprintUpstreamError, footprints_near, polygons_area_m2
from rainfall import RainfallUpstreamError, SiteRainfall, compute_series_sha256, fetch_site_rainfall
from sizing import estimate_tank

router = APIRouter(prefix="/api", tags=["site"])

SEARCH_RADIUS_M = 200.0
PICK_WITHIN_M = 15.0  # phone GPS and map pins are often a few metres off the roof

_rain_cache: OrderedDict[tuple[float, float, str], SiteRainfall] = OrderedDict()
_place_cache: OrderedDict[str, list[PlaceSchema]] = OrderedDict()
_place_lock = threading.Lock()
_last_place_call = 0.0


def _remember(cache: OrderedDict, key: object, value: object, limit: int = 200) -> None:
    cache[key] = value
    while len(cache) > limit:
        cache.popitem(last=False)


def _near(lat: float, lon: float) -> list:
    try:
        return footprints_near(lat, lon, SEARCH_RADIUS_M, Path(get_settings().site_cache_dir))
    except FootprintUpstreamError as exc:
        raise HTTPException(status_code=502, detail="Building outlines could not be loaded. Check the internet connection.") from exc


def _site_rain(lat: float, lon: float) -> SiteRainfall:
    settings = get_settings()
    # ERA5 cells are about 25 km wide, so nearby buildings share one request per day.
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    key = (round(lat, 2), round(lon, 2), today.isoformat())
    if key not in _rain_cache:
        try:
            rain = fetch_site_rainfall(
                lat=key[0], lon=key[1], today=today, tz_name=settings.timezone,
                base_url=settings.open_meteo_base_url, timeout_s=settings.open_meteo_timeout_s,
            )
        except RainfallUpstreamError as exc:
            raise HTTPException(status_code=502, detail="Rainfall could not be loaded. Check the internet connection.") from exc
        _remember(_rain_cache, key, rain)
    return _rain_cache[key]


@router.get("/site/footprints", response_model=FootprintsResponse)
def get_footprints(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
) -> FootprintsResponse:
    """Detect the building at a point and list its neighbours."""
    found = _near(lat, lon)
    detected = found[0][0].id if found and found[0][1] <= PICK_WITHIN_M else None
    return FootprintsResponse(
        latitude=lat,
        longitude=lon,
        attribution=ATTRIBUTION,
        detected_id=detected,
        footprints=[FootprintSchema(**asdict(f), distance_m=round(d, 1)) for f, d in found],
    )


@router.get("/site/places", response_model=list[PlaceSchema])
def search_places(
    q: str = Query(..., min_length=3, max_length=200),
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
) -> list[PlaceSchema]:
    """Find a place by name with OpenStreetMap Nominatim (at most one call a second).

    Results near ``lat``/``lon`` come first; places elsewhere in India are still found.
    """
    global _last_place_call
    key = f"{' '.join(q.lower().split())}|{lat:.1f}|{lon:.1f}"
    with _place_lock:
        if key in _place_cache:
            return _place_cache[key]
        time.sleep(max(0.0, 1.0 - (time.monotonic() - _last_place_call)))
        params = urllib.parse.urlencode({
            "q": q, "format": "jsonv2", "limit": 5, "countrycodes": "in",
            "viewbox": f"{lon - 0.5:.2f},{lat + 0.5:.2f},{lon + 0.5:.2f},{lat - 0.5:.2f}",
        })
        req = urllib.request.Request(
            f"{get_settings().nominatim_base_url}/search?{params}", headers={"User-Agent": "NeeruGuard/0.1.0"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                rows = json.loads(resp.read().decode("utf-8"))
            places = [
                PlaceSchema(name=r["display_name"], latitude=float(r["lat"]), longitude=float(r["lon"])) for r in rows
            ]
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(status_code=502, detail="Place search is not available. Tap the map instead.") from exc
        finally:
            _last_place_call = time.monotonic()
        _remember(_place_cache, key, places)
        return places


@router.get("/site/rainfall", response_model=SiteRainfallResponse)
def get_site_rainfall(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
) -> SiteRainfallResponse:
    """Return ten years of totals, this year so far, and the latest complete year by day."""
    rain = _site_rain(lat, lon)
    totals: dict[int, float] = {}
    for day in rain.history:
        year = int(day.date[:4])
        totals[year] = totals.get(year, 0.0) + day.rainfall_mm
    latest = [d for d in rain.history if d.date.startswith(str(max(totals)))]

    current = None
    if rain.current:
        as_of = rain.current[-1].date
        same_dates = sum(d.rainfall_mm for d in rain.history if d.date[5:] <= as_of[5:])
        month_ago = (date.fromisoformat(as_of) - timedelta(days=30)).isoformat()
        current = CurrentRainSchema(
            as_of=as_of,
            year_to_date_mm=round(sum(d.rainfall_mm for d in rain.current), 1),
            usual_to_date_mm=round(same_dates / len(totals), 1),
            last_30_days_mm=round(sum(d.rainfall_mm for d in [*rain.history, *rain.current] if d.date > month_ago), 1),
        )
    return SiteRainfallResponse(
        average_year_mm=round(sum(totals.values()) / len(totals), 1),
        years=[YearTotalSchema(year=y, rainfall_mm=round(mm, 1)) for y, mm in sorted(totals.items())],
        current=current,
        latest_year=RainfallSeriesResponse(
            source="open_meteo_era5",
            model="ERA5",
            latitude=rain.latitude,
            longitude=rain.longitude,
            start_date=latest[0].date,
            end_date=latest[-1].date,
            fetched_at=rain.fetched_at,
            sha256=compute_series_sha256(latest),
            day_count=len(latest),
            complete_year=True,
            missing_date_count=0,
            days=[RainDaySchema(date=d.date, rainfall_mm=d.rainfall_mm) for d in latest],
        ),
    )


@router.post("/site/sizing", response_model=SizingResponse)
def get_sizing(payload: SizingRequest) -> SizingResponse:
    """Estimate the tank size from ten years of rainfall at the place."""
    rain = _site_rain(payload.latitude, payload.longitude)
    result = estimate_tank(
        roof_m2=payload.roof_m2,
        factor=payload.factor,
        demand_l_day=payload.demand_l_day,
        existing_tank_l=payload.existing_tank_l,
        rainfall=rain.history,
    )
    fields = asdict(result)
    fields["options"] = [SizeResultSchema(**o) for o in fields["options"]]
    return SizingResponse(
        **fields, first_year=int(rain.history[0].date[:4]), last_year=int(rain.history[-1].date[:4])
    )


@router.get("/buildings/{building_id}/roof", response_model=RoofOutlineResponse | None)
def get_roof(building_id: str, db: Session = Depends(get_db)) -> RoofOutlineResponse | None:
    """Return the outline behind the current roof area, or null if it was never detected."""
    building = get_building_or_404(building_id, db)
    row = db.scalar(
        select(RoofOutline).where(RoofOutline.building_id == building_id).order_by(RoofOutline.created_at.desc()).limit(1)
    )
    # A later edit of the roof area through the API makes the saved outline out of date.
    if row is None or abs(row.area_m2 - building.roof_m2) > 0.05:
        return None
    return RoofOutlineResponse(
        area_m2=row.area_m2, parts=[RoofPart(**p) for p in row.parts_json], created_at=row.created_at
    )


@router.put("/buildings/{building_id}/roof", response_model=BuildingResponse)
def set_roof(
    payload: RoofUpdate,
    building: Building = Depends(require_building_token),
    db: Session = Depends(get_db),
) -> BuildingResponse:
    """Save the chosen outlines; the server works out the area and updates the building."""
    parts: list[RoofPart] = []
    if payload.footprint_ids:
        known = {f.id: f for f, _ in _near(payload.latitude, payload.longitude)}
        for footprint_id in dict.fromkeys(payload.footprint_ids):
            f = known.get(footprint_id)
            if f is None:
                raise HTTPException(
                    status_code=422,
                    detail=[{"field": "footprint_ids", "message": "A chosen outline is not near this place"}],
                )
            parts.append(RoofPart(
                dataset=f.dataset, source_id=f.id, release=f.release, confidence=f.confidence,
                area_m2=f.area_m2, polygons=f.polygons,
            ))
    for ring in payload.drawn:
        closed = ring if ring[0] == ring[-1] else [*ring, ring[0]]
        parts.append(RoofPart(dataset="drawn_on_map", area_m2=round(polygons_area_m2([[closed]]), 1), polygons=[[closed]]))

    area = round(polygons_area_m2([polygon for part in parts for polygon in part.polygons]), 1)
    if area < 1.0:
        raise HTTPException(status_code=422, detail=[{"field": "drawn", "message": "The outline is too small"}])

    now = datetime.now(timezone.utc)
    new = {"roof_m2": area, "latitude": payload.latitude, "longitude": payload.longitude}
    if payload.locality:
        new["locality"] = payload.locality.strip()
    changed = {k: {"old": getattr(building, k), "new": v} for k, v in new.items() if getattr(building, k) != v}
    changed["roof_source"] = {"old": None, "new": ", ".join(sorted({p.dataset for p in parts}))}
    for field, value in new.items():
        setattr(building, field, value)
    building.updated_at = now
    last = db.scalar(select(func.max(BuildingVersion.version_number)).where(BuildingVersion.building_id == building.id))
    db.add(BuildingVersion(
        building_id=building.id, version_number=(last or 0) + 1, changed_by=payload.updated_by,
        changed_at=now, changed_fields=changed,
    ))
    db.add(RoofOutline(
        building_id=building.id, area_m2=area, parts_json=[p.model_dump(mode="json") for p in parts], created_at=now
    ))
    db.commit()
    db.refresh(building)
    return BuildingResponse.model_validate(building)
