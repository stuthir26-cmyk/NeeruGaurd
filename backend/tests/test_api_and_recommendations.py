"""API and recommendation engine tests."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from rainfall import RainfallSeries, RainfallUpstreamError
from recommendation import evaluate_recommendation
from simulation import RainDay, SimulationTotals

client = TestClient(app)
SAMPLE_CSV_PATH = Path(__file__).resolve().parents[2] / "docs" / "sample_rainfall_2024.csv"


def test_health() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_rainfall_years_endpoint() -> None:
    res = client.get("/api/rainfall/years")
    assert res.status_code == 200
    data = res.json()
    assert data["min_year"] == 1940
    assert data["max_year"] >= 2025


def test_rainfall_upload_valid_and_invalid() -> None:
    res_ok = client.post(
        "/api/rainfall/upload",
        files={"file": ("sample_2024.csv", SAMPLE_CSV_PATH.read_bytes(), "text/csv")},
    )
    assert res_ok.status_code == 200
    body = res_ok.json()
    assert body["complete_year"] is True
    assert body["day_count"] == 366
    assert len(body["sha256"]) == 64

    bad_csv = b"date,rainfall_mm\n2024-01-01,-5\n2024-01-03,2\n"
    res_bad = client.post(
        "/api/rainfall/upload",
        files={"file": ("bad.csv", bad_csv, "text/csv")},
    )
    assert res_bad.status_code == 422
    detail = res_bad.json()["detail"]
    assert len(detail) == 2
    assert {e["field"] for e in detail} == {"rainfall_mm", "date"}


def test_rainfall_open_meteo_route_and_upstream_error() -> None:
    fake_days = [RainDay(date=f"2023-01-{i:02d}", rainfall_mm=1.0) for i in range(1, 32)]
    fake_series = RainfallSeries(
        source="open_meteo_era5",
        model="ERA5",
        latitude=12.9144,
        longitude=77.487,
        start_date="2023-01-01",
        end_date="2023-12-31",
        fetched_at="2026-11-28T00:00:00+00:00",
        sha256="a" * 64,
        day_count=len(fake_days),
        complete_year=True,
        missing_date_count=0,
        days=fake_days,
    )
    with patch("app.routes.rainfall.fetch_open_meteo_year", return_value=fake_series):
        res = client.get("/api/rainfall?year=2023&lat=12.9144&lon=77.487")
    assert res.status_code == 200
    assert res.json()["model"] == "ERA5"

    with patch("app.routes.rainfall.fetch_open_meteo_year", side_effect=RainfallUpstreamError("timeout")):
        res_err = client.get("/api/rainfall?year=2023&lat=12.9144&lon=77.487")
    assert res_err.status_code == 502


def test_simulate_endpoint_and_validation() -> None:
    res = client.post(
        "/api/simulate",
        json={
            "roof_m2": 100.0,
            "factor": 0.8,
            "demand_l_day": 0.0,
            "capacity_l": 1000.0,
            "opening_l": 0.0,
            "rainfall": [{"date": "2024-06-15", "rainfall_mm": 20.0}],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["totals"]["overflow_l"] == 600.0
    assert data["complete_year"] is False
    assert "collected before same-day demand" in data["assumption"]

    res_bad = client.post(
        "/api/simulate",
        json={
            "roof_m2": 100.0,
            "factor": 0.8,
            "demand_l_day": 500.0,
            "capacity_l": 1000.0,
            "opening_l": 1200.0,
            "rainfall": [{"date": "2024-06-15", "rainfall_mm": 20.0}],
        },
    )
    assert res_bad.status_code == 422


def test_compare_endpoint_and_inr_per_litre() -> None:
    start = date(2024, 6, 1)
    rainfall = [
        {"date": (start + timedelta(days=i)).isoformat(), "rainfall_mm": 40.0 if i % 4 == 0 else 0.0}
        for i in range(60)
    ]
    res = client.post(
        "/api/compare",
        json={
            "roof_m2": 100.0,
            "factor": 0.8,
            "factor_confirmed": False,
            "demand_l_day": 500.0,
            "baseline_capacity_l": 1000.0,
            "opening_l": 0.0,
            "rainfall": rainfall,
            "options": [
                {"capacity_l": 1000.0, "installed_inr": 18000.0},
                {"capacity_l": 2000.0, "installed_inr": 26000.0, "footprint_m2": 2.2},
                {"capacity_l": 5000.0},
            ],
        },
    )
    assert res.status_code == 200
    body = res.json()
    opts = body["options"]
    assert len(opts) == 3
    # Same capacity as baseline -> 0 gain -> inr_per_incremental_l must be None
    assert opts[0]["incremental_used_l"] == 0.0
    assert opts[0]["inr_per_incremental_l"] is None
    # 2,000 L has gain > 0 and quote -> positive inr_per_incremental_l
    assert opts[1]["incremental_used_l"] > 0
    assert opts[1]["inr_per_incremental_l"] is not None
    # 5,000 L has no quote -> None
    assert opts[2]["inr_per_incremental_l"] is None


def test_recommendation_rules_a_b_c_and_balanced() -> None:
    # Rule (a): overflow >= 25% of captured AND incremental gain >= 5000 L
    rec_a = evaluate_recommendation(
        totals=SimulationTotals(
            captured_l=40000.0,
            used_l=20000.0,
            overflow_l=15000.0,
            shortfall_l=5000.0,
            fully_covered_days=100,
            empty_days=50,
            end_storage_l=5000.0,
            demand_total_l=25000.0,
        ),
        incremental_used_l=6000.0,
        factor=0.8,
        factor_confirmed=False,
    )
    assert rec_a.rule == "a"
    assert "Compare more storage" in rec_a.text

    # Rule (b): shortfall >= 30% of demand total AND overflow < 25% of captured
    rec_b = evaluate_recommendation(
        totals=SimulationTotals(
            captured_l=10000.0,
            used_l=9000.0,
            overflow_l=1000.0,
            shortfall_l=40000.0,
            fully_covered_days=20,
            empty_days=300,
            end_storage_l=0.0,
            demand_total_l=49000.0,
        ),
        incremental_used_l=1000.0,
        factor=0.8,
        factor_confirmed=False,
    )
    assert rec_b.rule == "b"
    assert "More tank capacity alone" in rec_b.text

    # Rule (c): factor left at 0.8 and not confirmed, when (a) and (b) do not trigger
    rec_c = evaluate_recommendation(
        totals=SimulationTotals(
            captured_l=20000.0,
            used_l=18000.0,
            overflow_l=2000.0,
            shortfall_l=2000.0,
            fully_covered_days=300,
            empty_days=10,
            end_storage_l=0.0,
            demand_total_l=20000.0,
        ),
        incremental_used_l=1000.0,
        factor=0.8,
        factor_confirmed=False,
    )
    assert rec_c.rule == "c"
    assert "Inspect roof and gutter" in rec_c.text

    # Balanced: factor confirmed, low overflow, low shortfall
    rec_bal = evaluate_recommendation(
        totals=SimulationTotals(
            captured_l=20000.0,
            used_l=18000.0,
            overflow_l=2000.0,
            shortfall_l=2000.0,
            fully_covered_days=300,
            empty_days=10,
            end_storage_l=0.0,
            demand_total_l=20000.0,
        ),
        incremental_used_l=1000.0,
        factor=0.8,
        factor_confirmed=True,
    )
    assert rec_bal.rule == "balanced"
