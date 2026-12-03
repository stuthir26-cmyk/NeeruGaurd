"""Comprehensive tests for Member 3 persistence, tasks, meters, photos, export, auth, seed, and migration."""

from __future__ import annotations

import io
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.db import Base, dispose_engines, get_engine
from app.main import create_app
from migrate_legacy_items import migrate_items_table
from seed import SEED_BUILDING_ID, SEED_BUILDING_TOKEN, seed_kengeri_hostel_a

SAMPLE_CSV_PATH = Path(__file__).resolve().parents[2] / "docs" / "sample_rainfall_2024.csv"


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path | str]:
    db_path = tmp_path / "test_neeruguard.sqlite3"
    photos_dir = tmp_path / "private_photos"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("PRIVATE_PHOTOS_DIR", str(photos_dir))
    dispose_engines()
    Base.metadata.create_all(bind=get_engine(db_url))
    yield {"db_path": db_path, "db_url": db_url, "photos_dir": photos_dir}
    dispose_engines()


def _create_sample_building(client: TestClient) -> tuple[str, str]:
    res = client.post(
        "/api/buildings",
        json={
            "name": "Test Hostel",
            "building_type": "hostel",
            "locality": "Kengeri, Bengaluru",
            "roof_m2": 100.0,
            "factor": 0.8,
            "existing_tank_l": 1000.0,
            "occupants": 20,
            "demand_l_day": 500.0,
            "latitude": 12.9144,
            "longitude": 77.4870,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["footprint_m2"] is None  # null when omitted, never 0
    return body["id"], body["access_token"]


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (40, 40), color=(20, 120, 130))
    exif = Image.Exif()
    exif[0x010F] = "TestCamera"  # Make
    exif[0x0110] = "FieldPhone"  # Model
    exif[0x8825] = {1: "N", 2: (12.0, 54.0, 0.0), 3: "E", 4: (77.0, 29.0, 0.0)}  # GPSInfo IFD
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def test_building_patch_version_history_and_restart_persistence(
    isolated_env: dict[str, Path | str],
) -> None:
    app1 = create_app()
    client1 = TestClient(app1)
    building_id, token = _create_sample_building(client1)

    # footprint_m2 = 0 must be rejected (null when omitted, never 0)
    bad_patch = client1.patch(
        f"/api/buildings/{building_id}",
        headers={"X-Building-Token": token},
        json={"footprint_m2": 0},
    )
    assert bad_patch.status_code == 422
    assert bad_patch.json()["detail"][0]["field"] == "footprint_m2"

    patch_res = client1.patch(
        f"/api/buildings/{building_id}",
        headers={"X-Building-Token": token},
        json={"demand_l_day": 650.0, "footprint_m2": 3.5, "updated_by": "manager_ananya"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["demand_l_day"] == 650.0
    assert patch_res.json()["footprint_m2"] == 3.5

    # Simulate server restart by disposing engines and creating a fresh FastAPI app
    dispose_engines()
    client2 = TestClient(create_app())
    get_res = client2.get(f"/api/buildings/{building_id}")
    assert get_res.status_code == 200
    assert get_res.json()["demand_l_day"] == 650.0

    versions_res = client2.get(f"/api/buildings/{building_id}/versions")
    assert versions_res.status_code == 200
    versions = versions_res.json()
    assert len(versions) == 2
    assert versions[1]["version_number"] == 2
    assert versions[1]["changed_by"] == "manager_ananya"
    assert versions[1]["changed_fields"]["demand_l_day"] == {"old": 500.0, "new": 650.0}


def test_quotes_and_saved_plan_with_rainfall_run(
    isolated_env: dict[str, Path | str],
) -> None:
    client = TestClient(create_app())
    building_id, token = _create_sample_building(client)
    headers = {"X-Building-Token": token}

    q_res = client.post(
        f"/api/buildings/{building_id}/quotes",
        headers=headers,
        json={
            "capacity_l": 2000.0,
            "installed_inr": 26000.0,
            "supplier_note": "Kengeri local vendor",
            "observed_at": "2026-11-20",
        },
    )
    assert q_res.status_code == 201
    quote = q_res.json()
    assert quote["footprint_m2"] is None
    assert quote["supplier_note"] == "Kengeri local vendor"
    assert quote["observed_at"] == "2026-11-20"

    upload_res = client.post(
        "/api/rainfall/upload",
        files={"file": ("sample.csv", SAMPLE_CSV_PATH.read_bytes(), "text/csv")},
    )
    assert upload_res.status_code == 200
    rainfall_payload = upload_res.json()

    plan_res = client.post(
        f"/api/buildings/{building_id}/plans",
        headers=headers,
        json={
            "capacity_l": 2000.0,
            "opening_l": 0.0,
            "quote_id": quote["id"],
            "rainfall_run": rainfall_payload,
        },
    )
    assert plan_res.status_code == 201, plan_res.text
    plan = plan_res.json()
    assert plan["capacity_l"] == 2000.0
    assert plan["totals"]["used_l"] > 0
    assert len(plan["monthly"]) == 12
    assert plan["rainfall_run"]["sha256"] == rainfall_payload["sha256"]

    plans_list = client.get(f"/api/buildings/{building_id}/plans").json()
    assert len(plans_list) == 1
    assert plans_list[0]["id"] == plan["id"]


def test_tasks_idempotency_json_patch_and_task_events(
    isolated_env: dict[str, Path | str],
) -> None:
    client = TestClient(create_app())
    building_id, token = _create_sample_building(client)
    headers = {"X-Building-Token": token, "Idempotency-Key": "offline-retry-key-1"}

    payload = {
        "issue_type": "filter_cleaning",
        "issue": "First-flush filter clogged",
        "assignee": "Suresh Caretaker",
        "due_date": "2026-12-02",
        "note": "Initial report",
    }
    res1 = client.post(f"/api/buildings/{building_id}/tasks", headers=headers, json=payload)
    res2 = client.post(f"/api/buildings/{building_id}/tasks", headers=headers, json=payload)
    assert res1.status_code == 201
    assert res2.status_code == 200
    assert res1.json()["id"] == res2.json()["id"]

    task_id = res1.json()["id"]
    tasks = client.get(f"/api/buildings/{building_id}/tasks").json()
    assert len(tasks) == 1

    # Move to in_progress then done via JSON body
    p1 = client.patch(
        f"/api/buildings/{building_id}/tasks/{task_id}",
        headers={"X-Building-Token": token},
        json={"status": "in_progress", "note": "Opened housing", "actor": "Suresh Caretaker"},
    )
    assert p1.status_code == 200
    assert p1.json()["status"] == "in_progress"
    assert p1.json()["evidence"] is None

    p2 = client.patch(
        f"/api/buildings/{building_id}/tasks/{task_id}",
        headers={"X-Building-Token": token},
        json={"status": "done", "note": "Mesh washed", "actor": "Suresh Caretaker"},
    )
    assert p2.status_code == 200
    done_task = p2.json()
    assert done_task["status"] == "done"
    assert done_task["evidence"] == "user-reported completion"
    assert done_task["completed_at"] is not None

    events = client.get(f"/api/buildings/{building_id}/tasks/{task_id}/events").json()
    assert [e["event_type"] for e in events] == ["created", "status_changed", "status_changed"]
    assert [e["to_status"] for e in events] == ["open", "in_progress", "done"]
    assert events[-1]["evidence"] == "user-reported completion"


def test_records_meter_volume_and_utility_exclusion(
    isolated_env: dict[str, Path | str],
) -> None:
    client = TestClient(create_app())
    building_id, token = _create_sample_building(client)
    headers = {"X-Building-Token": token}

    entries = [
        {
            "evidence_class": "dedicated_meter",
            "value_l": 100.0,
            "units": "L",
            "meter_id": "RM-01",
            "recorded_date": "2026-11-01",
        },
        {
            "evidence_class": "dedicated_meter",
            "value_l": 350.0,
            "units": "L",
            "meter_id": "RM-01",
            "recorded_date": "2026-11-10",
            "period_start": "2026-11-01",
            "period_end": "2026-11-10",
        },
        {
            "evidence_class": "dedicated_meter",
            "value_l": 50.0,
            "units": "L",
            "meter_id": "RM-01",
            "recorded_date": "2026-11-20",
        },
        # Utility meter rows must NEVER be used to compute rainwater volume
        {
            "evidence_class": "utility_meter",
            "value_l": 1000.0,
            "units": "L",
            "meter_id": "BWSSB-MAIN",
            "recorded_date": "2026-11-01",
        },
        {
            "evidence_class": "utility_meter",
            "value_l": 5000.0,
            "units": "L",
            "meter_id": "BWSSB-MAIN",
            "recorded_date": "2026-11-20",
        },
    ]
    for item in entries:
        r = client.post(f"/api/buildings/{building_id}/records", headers=headers, json=item)
        assert r.status_code == 201, r.text

    mv_res = client.get(f"/api/buildings/{building_id}/meter-volume", headers=headers)
    assert mv_res.status_code == 200
    mv = mv_res.json()
    assert mv["status"] == "paired_readings_available"
    assert mv["total_measured_l"] == 250.0
    assert len(mv["meters"]) == 1
    intervals = mv["meters"][0]["intervals"]
    assert intervals[0]["status"] == "ok"
    assert intervals[0]["usable_volume_l"] == 250.0
    assert intervals[1]["status"] == "meter_reset_or_error"
    assert intervals[1]["flag"] == "meter reset or error"
    assert intervals[1]["usable_volume_l"] is None


def test_photo_upload_consent_validation_and_exif_stripping(
    isolated_env: dict[str, Path | str],
) -> None:
    client = TestClient(create_app())
    building_id, token = _create_sample_building(client)
    headers = {"X-Building-Token": token}

    t_res = client.post(
        f"/api/buildings/{building_id}/tasks",
        headers=headers,
        json={
            "issue_type": "leak",
            "issue": "Downpipe elbow drip",
            "assignee": "Plumber Ravi",
            "due_date": "2026-12-03",
        },
    )
    task_id = t_res.json()["id"]
    jpeg_bytes = _make_jpeg_with_exif()

    # Missing consent
    no_consent = client.post(
        f"/api/buildings/{building_id}/tasks/{task_id}/photo",
        headers=headers,
        data={"consent": "false"},
        files={"file": ("leak.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert no_consent.status_code == 422

    # Disallowed file type
    bad_type = client.post(
        f"/api/buildings/{building_id}/tasks/{task_id}/photo",
        headers=headers,
        data={"consent": "true"},
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert bad_type.status_code == 415

    # Exceeds 5 MB
    too_big = client.post(
        f"/api/buildings/{building_id}/tasks/{task_id}/photo",
        headers=headers,
        data={"consent": "true"},
        files={"file": ("huge.jpg", b"x" * (5 * 1024 * 1024 + 10), "image/jpeg")},
    )
    assert too_big.status_code == 413

    # Valid consented JPEG upload
    ok_res = client.post(
        f"/api/buildings/{building_id}/tasks/{task_id}/photo",
        headers=headers,
        data={"consent": "true"},
        files={"file": ("leak.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert ok_res.status_code == 201, ok_res.text
    photo_meta = ok_res.json()
    assert photo_meta["exif_stripped"] is True
    assert photo_meta["consent_given"] is True

    # Confirm stored private file has zero EXIF tags
    photos_dir = Path(isolated_env["photos_dir"])
    stored_files = list(photos_dir.rglob("*.jpg"))
    assert len(stored_files) == 1
    with Image.open(stored_files[0]) as saved_img:
        assert len(saved_img.getexif()) == 0
        assert "exif" not in saved_img.info


def test_export_redaction_pdf_auth_and_cascade_delete(
    isolated_env: dict[str, Path | str],
) -> None:
    client = TestClient(create_app())
    building_id, token = _create_sample_building(client)
    headers = {"X-Building-Token": token}

    # Auth enforcement on records & export
    assert client.get(f"/api/buildings/{building_id}/records").status_code == 401
    assert (
        client.get(
            f"/api/buildings/{building_id}/records",
            headers={"X-Building-Token": "wrong-token"},
        ).status_code
        == 403
    )

    client.post(
        f"/api/buildings/{building_id}/tasks",
        headers=headers,
        json={
            "issue_type": "other",
            "issue": "Inspect tank lid",
            "assignee": "Suresh PrivateName",
            "due_date": "2026-11-25",
        },
    )
    client.post(
        f"/api/buildings/{building_id}/records",
        headers=headers,
        json={
            "evidence_class": "reported_use",
            "value_l": 420.0,
            "units": "L",
            "recorded_date": "2026-11-25",
        },
    )

    # Default CSV export redacts names and separates evidence classes
    csv_redacted = client.get(f"/api/buildings/{building_id}/export?format=csv", headers=headers)
    assert csv_redacted.status_code == 200
    assert "Suresh PrivateName" not in csv_redacted.text
    assert "[REDACTED]" in csv_redacted.text
    assert "No combined water saved total" in csv_redacted.text

    # Admin export with include_names=true reveals names
    csv_admin = client.get(
        f"/api/buildings/{building_id}/export?format=csv&include_names=true", headers=headers
    )
    assert csv_admin.status_code == 200
    assert "Suresh PrivateName" in csv_admin.text

    # PDF export produces valid PDF bytes
    pdf_res = client.get(f"/api/buildings/{building_id}/export?format=pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    # Cascade delete removes building and records
    del_res = client.delete(f"/api/buildings/{building_id}", headers=headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/buildings/{building_id}").status_code == 404


def test_legacy_items_migration_and_seed_script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    legacy_db = tmp_path / "legacy.sqlite3"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        "CREATE TABLE items (id TEXT PRIMARY KEY, kind TEXT, building_id TEXT, payload TEXT, created_at TEXT)"
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
        (
            "b-legacy-1",
            "building",
            None,
            json.dumps({
                "name": "Legacy School",
                "type": "school",
                "locality": "Kengeri",
                "roof_m2": 150,
                "factor": 0.8,
                "existing_tank_l": 2000,
                "footprint_m2": 0,
                "occupants": 50,
                "demand_l_day": 800,
                "latitude": 12.91,
                "longitude": 77.48,
            }),
            "2026-11-01T10:00:00+00:00",
        ),
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
        (
            "q-legacy-1",
            "quote",
            "b-legacy-1",
            json.dumps({"capacity_l": 3000, "installed_inr": 35000, "footprint_m2": 0}),
            "2026-11-02T10:00:00+00:00",
        ),
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
        (
            "t-legacy-1",
            "task",
            "b-legacy-1",
            json.dumps({"issue": "Clean gutter", "assignee": "Staff", "status": "done"}),
            "2026-11-03T10:00:00+00:00",
        ),
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
        (
            "te-legacy-1",
            "task_event",
            "b-legacy-1",
            json.dumps({"task_id": "t-legacy-1", "status": "done", "note": "Done"}),
            "2026-11-03T11:00:00+00:00",
        ),
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, ?, ?, ?)",
        (
            "r-legacy-1",
            "record",
            "b-legacy-1",
            json.dumps({"category": "reported_use", "litres": 300}),
            "2026-11-04T10:00:00+00:00",
        ),
    )
    conn.commit()
    conn.close()

    legacy_url = f"sqlite:///{legacy_db.as_posix()}"
    summary1 = migrate_items_table(legacy_url)
    assert summary1.buildings == 1
    assert summary1.quotes == 1
    assert summary1.tasks == 1
    assert summary1.task_events == 1
    assert summary1.records == 1

    # Running a second time is idempotent
    summary2 = migrate_items_table(legacy_url)
    assert summary2.buildings == 0
    assert summary2.skipped == 5

    # Seed script populates Kengeri Hostel A cleanly
    seed_db_url = f"sqlite:///{(tmp_path / 'seeded.sqlite3').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", seed_db_url)
    dispose_engines()
    seed_res = seed_kengeri_hostel_a(seed_db_url)
    assert seed_res["building_id"] == SEED_BUILDING_ID

    client = TestClient(create_app())
    assert len(client.get(f"/api/buildings/{SEED_BUILDING_ID}/quotes").json()) == 3
    assert len(client.get(f"/api/buildings/{SEED_BUILDING_ID}/tasks").json()) == 2
    headers = {"X-Building-Token": SEED_BUILDING_TOKEN}
    assert len(client.get(f"/api/buildings/{SEED_BUILDING_ID}/records", headers=headers).json()) == 4
    mv = client.get(f"/api/buildings/{SEED_BUILDING_ID}/meter-volume", headers=headers).json()
    assert mv["total_measured_l"] == 1350.0
    dispose_engines()
