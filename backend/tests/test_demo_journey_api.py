"""Member 4 QA: the demo journey (docs/qa/demo_journey.md) run against the API on seeded Kengeri Hostel A.

This is the backend half of the release QA script. Each test step mirrors a numbered step in
demo_journey.md, so a failure here points straight at the step that broke.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import Base, dispose_engines, get_engine
from app.main import create_app
from seed import SEED_BUILDING_ID, SEED_BUILDING_TOKEN, seed_kengeri_hostel_a

SAMPLE_CSV_PATH = Path(__file__).resolve().parents[2] / "docs" / "sample_rainfall_2024.csv"
AUTH = {"X-Building-Token": SEED_BUILDING_TOKEN}
BASE = f"/api/buildings/{SEED_BUILDING_ID}"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'journey.sqlite3').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("PRIVATE_PHOTOS_DIR", str(tmp_path / "photos"))
    dispose_engines()
    Base.metadata.create_all(bind=get_engine(db_url))
    seed_kengeri_hostel_a(db_url)
    with TestClient(create_app()) as test_client:
        yield test_client
    dispose_engines()


def _load_sample_year(client: TestClient) -> dict:
    with SAMPLE_CSV_PATH.open("rb") as fh:
        res = client.post("/api/rainfall/upload", files={"file": ("sample.csv", fh, "text/csv")})
    assert res.status_code == 200, res.text
    return res.json()


def test_demo_journey_end_to_end(client: TestClient) -> None:
    # Step 1: select Kengeri Hostel A from the building list.
    buildings = client.get("/api/buildings").json()
    assert any(b["id"] == SEED_BUILDING_ID for b in buildings)
    profile = client.get(BASE).json()
    assert profile["name"] == "Kengeri Hostel A"
    roof, factor, demand = profile["roof_m2"], profile["factor"], profile["demand_l_day"]

    # Step 2: load a full rainfall year (the bundled sample, offline path).
    rain = _load_sample_year(client)
    assert rain["complete_year"] is True and rain["day_count"] == 366

    # Step 3: slider 1,000 -> 2,000 L on the same rainfall: all four outcomes change.
    sims = {}
    for cap in (1000.0, 2000.0):
        res = client.post(
            "/api/simulate",
            json={"roof_m2": roof, "factor": factor, "demand_l_day": demand, "capacity_l": cap, "rainfall": rain["days"]},
        )
        assert res.status_code == 200, res.text
        sims[cap] = res.json()["totals"]
    small, big = sims[1000.0], sims[2000.0]
    assert big["captured_l"] == pytest.approx(small["captured_l"])  # same rainfall, same capture
    assert big["used_l"] > small["used_l"]
    assert big["overflow_l"] < small["overflow_l"]
    assert big["fully_covered_days"] > small["fully_covered_days"]
    assert big["shortfall_l"] < small["shortfall_l"]

    # Step 4: compare the seeded quotes on the same series.
    quotes = client.get(f"{BASE}/quotes").json()
    assert len(quotes) >= 3
    cmp_res = client.post(
        "/api/compare",
        json={
            "roof_m2": roof,
            "factor": factor,
            "demand_l_day": demand,
            "baseline_capacity_l": profile["existing_tank_l"],
            "rainfall": rain["days"],
            "options": [
                {"capacity_l": q["capacity_l"], "installed_inr": q["installed_inr"], "footprint_m2": q["footprint_m2"]}
                for q in quotes
            ],
        },
    )
    assert cmp_res.status_code == 200, cmp_res.text
    compared = cmp_res.json()
    assert len(compared["options"]) == len(quotes)
    for opt in compared["options"]:
        assert set(opt["recommendation"]) >= {"rule", "text", "inputs"}
        if opt["incremental_used_l"] > 0:
            assert opt["inr_per_incremental_l"] is not None

    # Step 5: save a 2,000 L plan with a quote; the server computes the totals.
    quote_2000 = next(q for q in quotes if q["capacity_l"] == 2000.0)
    plan_res = client.post(
        f"{BASE}/plans",
        headers=AUTH,
        json={"capacity_l": 2000.0, "quote_id": quote_2000["id"], "rainfall_run": rain},
    )
    assert plan_res.status_code in (200, 201), plan_res.text
    plan = plan_res.json()
    assert plan["totals"]["used_l"] == pytest.approx(big["used_l"])

    # Step 6: assign a filter inspection.
    task_res = client.post(
        f"{BASE}/tasks",
        headers={**AUTH, "Idempotency-Key": "qa-journey-1"},
        json={"issue_type": "filter_cleaning", "issue": "Inspect first-flush filter", "assignee": "Caretaker", "due_date": "2026-12-10"},
    )
    assert task_res.status_code in (200, 201), task_res.text
    task = task_res.json()
    assert task["status"] == "open"

    # Step 7: mark it done with a note.
    done = client.patch(
        f"{BASE}/tasks/{task['id']}", headers=AUTH, json={"status": "done", "note": "Mesh cleaned", "actor": "Caretaker"}
    )
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "done" and done.json()["completed_at"]
    assert done.json()["evidence"] == "user-reported completion"
    events = client.get(f"{BASE}/tasks/{task['id']}/events", headers=AUTH).json()
    assert len(events) >= 2

    # Step 8: one reported-use entry and two dedicated-meter readings.
    for body in (
        {"evidence_class": "reported_use", "value_l": 400.0, "recorded_date": "2026-12-01", "note": "QA reported use"},
        {"evidence_class": "dedicated_meter", "value_l": 20000.0, "meter_id": "QA-M1", "recorded_date": "2026-12-01"},
        {"evidence_class": "dedicated_meter", "value_l": 20750.0, "meter_id": "QA-M1", "recorded_date": "2026-12-08"},
    ):
        res = client.post(f"{BASE}/records", headers=AUTH, json=body)
        assert res.status_code in (200, 201), res.text
    volume = client.get(f"{BASE}/meter-volume", headers=AUTH).json()
    assert "750" in str(volume)

    # Step 9: export; names redacted by default; no combined "saved" total.
    csv_res = client.get(f"{BASE}/export", headers=AUTH, params={"format": "csv"})
    assert csv_res.status_code == 200
    text = csv_res.text
    assert "Caretaker" not in text
    # The notice row may *say* no saved total is computed; no data row may carry one.
    data_keys = [row[1].lower() for row in csv.reader(io.StringIO(text)) if row and row[0] != "notice"]
    assert not any("saved" in key for key in data_keys)
    for label in ("reported_use", "dedicated_meter"):
        assert label in text
    pdf_res = client.get(f"{BASE}/export", headers=AUTH, params={"format": "pdf"})
    assert pdf_res.status_code == 200 and pdf_res.content[:4] == b"%PDF"


def test_writes_without_token_are_refused(client: TestClient) -> None:
    res = client.post(
        f"{BASE}/tasks",
        json={"issue_type": "leak", "issue": "x", "assignee": "y", "due_date": "2026-12-10"},
    )
    assert res.status_code in (401, 403)
