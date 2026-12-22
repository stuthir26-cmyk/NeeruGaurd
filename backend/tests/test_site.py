"""Automatic roof area, rainfall and tank size. No test here uses the network."""

from __future__ import annotations

import io
import json
import math
import os
import time
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import footprints
from app.db import Base, dispose_engines, get_engine
from app.main import create_app
from app.routes import site
from footprints import Footprint, FootprintUpstreamError, footprints_near, metres_per_degree, polygons_area_m2
from rainfall import RainfallUpstreamError, fetch_site_rainfall
from simulation import RainDay, calculate
from sizing import MIN_TURNS_PER_YEAR, estimate_tank

LAT, LON = 12.9237, 77.4987


def square(east_m: float, north_m: float, side_m: float) -> list[list[tuple[float, float]]]:
    """A square roof whose south-west corner is offset from (LAT, LON)."""
    kx, ky = metres_per_degree(LAT)
    corners = [(0, 0), (side_m, 0), (side_m, side_m), (0, side_m), (0, 0)]
    return [[(LON + (east_m + x) / kx, LAT + (north_m + y) / ky) for x, y in corners]]


def footprint(fid: str, polygon: list, dataset: str = "Google Open Buildings") -> Footprint:
    return Footprint(
        id=fid, dataset=dataset, from_satellite=dataset != "OpenStreetMap", confidence=0.8, name=None,
        num_floors=None, area_m2=round(polygons_area_m2([polygon]), 1), polygons=[polygon], release="2026-12-16.0",
    )


HERE = footprint("here", square(-5, -5, 10))
NEXT_DOOR = footprint("next-door", square(20, 0, 20), "OpenStreetMap")


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    url = f"sqlite:///{(tmp_path / 'site.sqlite3').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SITE_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(footprints, "_download_tile", lambda box, cache_dir: [HERE, NEXT_DOOR])
    site._rain_cache.clear()
    site._place_cache.clear()
    dispose_engines()
    Base.metadata.create_all(bind=get_engine(url))
    yield TestClient(create_app())
    dispose_engines()


def new_building(client: TestClient) -> tuple[str, dict[str, str]]:
    body = client.post("/api/buildings", json={
        "name": "Block", "building_type": "hostel", "locality": "Kengeri", "roof_m2": 50, "existing_tank_l": 1000,
        "occupants": 20, "demand_l_day": 500, "latitude": LAT, "longitude": LON,
    }).json()
    return body["id"], {"X-Building-Token": body["access_token"]}


# ---- roof area ----

def test_area_matches_a_known_square_and_counts_overlap_once() -> None:
    assert polygons_area_m2([square(0, 0, 20)]) == pytest.approx(400, rel=1e-3)
    assert polygons_area_m2([square(0, 0, 20), square(10, 0, 20)]) == pytest.approx(600, rel=1e-3)


def test_area_leaves_out_a_courtyard() -> None:
    assert polygons_area_m2([[square(0, 0, 20)[0], square(5, 5, 10)[0]]]) == pytest.approx(300, rel=1e-3)


def test_metres_per_degree_matches_wgs84() -> None:
    kx, ky = metres_per_degree(0.0)
    assert kx == pytest.approx(111319.5, abs=2)
    assert ky == pytest.approx(110574.3, abs=2)


def test_footprints_detects_building_under_the_point(client: TestClient) -> None:
    body = client.get("/api/site/footprints", params={"lat": LAT, "lon": LON}).json()
    assert body["detected_id"] == "here"
    assert [f["id"] for f in body["footprints"]] == ["here", "next-door"]
    assert body["footprints"][0]["area_m2"] == pytest.approx(100, rel=1e-3)
    assert "OpenStreetMap" in body["attribution"]


def test_nothing_is_picked_when_no_building_is_close(client: TestClient) -> None:
    _, ky = metres_per_degree(LAT)
    body = client.get("/api/site/footprints", params={"lat": LAT - 60 / ky, "lon": LON}).json()
    assert body["detected_id"] is None
    assert len(body["footprints"]) == 2


def test_saved_tile_is_used_offline_even_when_old(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client.get("/api/site/footprints", params={"lat": LAT, "lon": LON})
    for tile in (tmp_path / "cache" / "tiles").iterdir():
        os.utime(tile, (0, time.time() - footprints.REFRESH_AFTER_S - 10))

    def offline(box: object, cache_dir: Path) -> list[Footprint]:
        raise FootprintUpstreamError("offline")

    monkeypatch.setattr(footprints, "_download_tile", offline)
    assert client.get("/api/site/footprints", params={"lat": LAT, "lon": LON}).json()["detected_id"] == "here"
    assert client.get("/api/site/footprints", params={"lat": 13.5, "lon": 77.0}).status_code == 502


def test_save_detected_roof_updates_area_history_and_outline(client: TestClient) -> None:
    bid, auth = new_building(client)
    payload = {"latitude": LAT, "longitude": LON, "footprint_ids": ["here", "next-door"], "locality": "RV College"}
    assert client.put(f"/api/buildings/{bid}/roof", json=payload).status_code == 401
    res = client.put(f"/api/buildings/{bid}/roof", json=payload, headers=auth)
    assert res.status_code == 200, res.text
    assert res.json()["roof_m2"] == pytest.approx(500, rel=1e-3)

    assert res.json()["locality"] == "RV College"
    outline = client.get(f"/api/buildings/{bid}/roof").json()
    assert {p["dataset"] for p in outline["parts"]} == {"Google Open Buildings", "OpenStreetMap"}
    last = client.get(f"/api/buildings/{bid}/versions").json()[-1]
    assert last["changed_fields"]["roof_m2"]["old"] == 50
    assert last["changed_fields"]["roof_source"]["new"] == "Google Open Buildings, OpenStreetMap"


def test_outline_is_hidden_after_the_area_is_edited(client: TestClient) -> None:
    bid, auth = new_building(client)
    assert client.get(f"/api/buildings/{bid}/roof").json() is None
    client.put(f"/api/buildings/{bid}/roof", json={"latitude": LAT, "longitude": LON, "footprint_ids": ["here"]}, headers=auth)
    assert client.get(f"/api/buildings/{bid}/roof").json() is not None
    client.patch(f"/api/buildings/{bid}", json={"roof_m2": 70}, headers=auth)
    assert client.get(f"/api/buildings/{bid}/roof").json() is None


def test_drawn_roof_is_measured_by_the_server(client: TestClient) -> None:
    bid, auth = new_building(client)
    ring = square(0, 0, 15)[0][:-1]
    res = client.put(f"/api/buildings/{bid}/roof", json={"latitude": LAT, "longitude": LON, "drawn": [ring]}, headers=auth)
    assert res.json()["roof_m2"] == pytest.approx(225, rel=1e-3)


@pytest.mark.parametrize("bad", [
    {"footprint_ids": ["somewhere-else"]}, {}, {"drawn": [[[LON, LAT], [LON, LAT]]]},
    {"drawn": [[[LON, LAT], [LON, LAT], [LON, LAT]]]},
])
def test_bad_roof_is_rejected(client: TestClient, bad: dict) -> None:
    bid, auth = new_building(client)
    res = client.put(f"/api/buildings/{bid}/roof", json={"latitude": LAT, "longitude": LON, **bad}, headers=auth)
    assert res.status_code == 422
    assert client.get(f"/api/buildings/{bid}").json()["roof_m2"] == 50


# ---- rainfall ----

def era5(start: date, end: date, missing_tail: int = 5, mm: float = 2.0) -> dict:
    n = (end - start).days + 1
    return {"daily": {
        "time": [(start + timedelta(days=i)).isoformat() for i in range(n)],
        "precipitation_sum": [mm] * (n - missing_tail) + [None] * missing_tail,
    }}


def answer(payload: object) -> object:
    return patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(payload).encode()))


def test_site_rainfall_splits_history_from_this_year() -> None:
    today = date(2026, 12, 22)
    with answer(era5(date(2015, 1, 1), today)) as call:
        rain = fetch_site_rainfall(lat=LAT, lon=LON, today=today)
    assert "start_date=2015-01-01" in call.call_args.args[0].full_url
    assert (rain.history[0].date, rain.history[-1].date) == ("2016-01-01", "2025-12-31")
    assert (rain.current[0].date, rain.current[-1].date) == ("2026-01-01", "2026-12-17")


def test_early_january_uses_the_last_finished_year() -> None:
    today = date(2027, 1, 3)
    with answer(era5(date(2016, 1, 1), today)):
        rain = fetch_site_rainfall(lat=LAT, lon=LON, today=today)
    assert (rain.history[0].date, rain.history[-1].date) == ("2016-01-01", "2025-12-31")
    assert rain.current[-1].date == "2026-12-29"


def test_a_gap_in_the_middle_is_an_error() -> None:
    today = date(2026, 12, 22)
    payload = era5(date(2015, 1, 1), today)
    payload["daily"]["precipitation_sum"][100] = None
    with answer(payload), pytest.raises(RainfallUpstreamError):
        fetch_site_rainfall(lat=LAT, lon=LON, today=today)


def test_rainfall_endpoint_reports_totals_and_reuses_the_answer(client: TestClient) -> None:
    today = site.datetime.now(site.timezone(timedelta(hours=5, minutes=30))).date()
    with answer(era5(date(today.year - 11, 1, 1), today, missing_tail=0)) as call:
        body = client.get("/api/site/rainfall", params={"lat": LAT, "lon": LON}).json()
        client.get("/api/site/rainfall", params={"lat": LAT + 0.001, "lon": LON})
    assert call.call_count == 1
    assert len(body["years"]) == 10
    assert body["average_year_mm"] == pytest.approx(730.5, abs=1)
    assert body["latest_year"]["complete_year"] is True
    assert body["current"]["last_30_days_mm"] == 60
    assert body["current"]["as_of"] == today.isoformat()


def test_rainfall_endpoint_when_offline(client: TestClient) -> None:
    with patch("urllib.request.urlopen", side_effect=TimeoutError("slow")):
        assert client.get("/api/site/rainfall", params={"lat": LAT, "lon": LON}).status_code == 502


# ---- tank size ----

def wet_and_dry(years: int = 4) -> list[RainDay]:
    """20 mm every third day from June to October, dry otherwise."""
    day, out = date(2021, 1, 1), []
    while day < date(2021 + years, 1, 1):
        out.append(RainDay(day.isoformat(), 20.0 if 6 <= day.month <= 10 and day.toordinal() % 3 == 0 else 0.0))
        day += timedelta(days=1)
    return out


def test_recommendation_is_the_last_size_worth_adding() -> None:
    rain = wet_and_dry()
    result = estimate_tank(roof_m2=100, factor=0.8, demand_l_day=500, existing_tank_l=1000, rainfall=rain)
    sizes = [o.capacity_l for o in result.options]
    i = sizes.index(result.recommended_l)
    assert all(o.turns_per_year >= MIN_TURNS_PER_YEAR for o in result.options[: i + 1])
    assert result.options[i + 1].turns_per_year < MIN_TURNS_PER_YEAR
    assert result.extra_needed_l == result.recommended_l - 1000
    direct = calculate(roof_m2=100, factor=0.8, demand_l_day=500, capacity_l=result.recommended_l, rainfall=rain).totals
    assert result.options[i].used_l_year == pytest.approx(direct.used_l / (len(rain) / 365.25), abs=0.1)


def test_bigger_roof_and_demand_never_shrink_the_tank() -> None:
    rain = wet_and_dry()
    sizes = [
        estimate_tank(roof_m2=100 * k, factor=0.8, demand_l_day=500 * k, existing_tank_l=0, rainfall=rain).recommended_l
        for k in (1, 2, 5, 10)
    ]
    assert sizes == sorted(sizes) and sizes[-1] > sizes[0]


def test_no_tank_is_suggested_without_demand() -> None:
    result = estimate_tank(roof_m2=100, factor=0.8, demand_l_day=0, existing_tank_l=1000, rainfall=wet_and_dry())
    assert result.recommended_l == 0 and result.extra_needed_l == 0
    assert all(math.isfinite(o.turns_per_year) for o in result.options)


# ---- place search ----

def test_place_search_is_cached(client: TestClient) -> None:
    rows = [{"display_name": "RV College of Engineering", "lat": "12.92", "lon": "77.50"}]
    with answer(rows) as call:
        first = client.get("/api/site/places", params={"q": "RV College", "lat": LAT, "lon": LON}).json()
        client.get("/api/site/places", params={"q": "rv  college", "lat": LAT, "lon": LON})
    assert "viewbox=77.00%2C13.42%2C78.00%2C12.42" in call.call_args.args[0].full_url
    assert first == [{"name": "RV College of Engineering", "latitude": 12.92, "longitude": 77.5}]
    assert call.call_count == 1
