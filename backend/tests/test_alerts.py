"""Fault alerts by SMS and call. The providers are faked, so nothing is ever sent."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import dispose_engines
from app.main import create_app
from app.schemas import normalize_indian_mobile
from app.services import alerts as service
from seed import SEED_BUILDING_ID, SEED_BUILDING_TOKEN, seed_kengeri_hostel_a

BASE = f"/api/buildings/{SEED_BUILDING_ID}"
AUTH = {"X-Building-Token": SEED_BUILDING_TOKEN}
PLUMBER = {"name": "Ramesh", "role": "Plumber", "phone": "90000 00001", "issue_types": ["no_water", "leak"], "consent": True}
FAULT = {"issue_type": "no_water", "issue": "No water in 2nd floor washroom", "assignee": "Ramesh", "due_date": "2026-12-29"}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'alerts.sqlite3').as_posix()}")
    dispose_engines()
    seed_kengeri_hostel_a()
    with TestClient(create_app()) as test_client:
        yield test_client
    dispose_engines()


@pytest.fixture()
def sent(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Record provider requests and answer as the provider does on success."""
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        calls.append({"url": url, **kwargs})
        body = {"return": True, "request_id": "r1", "message": ["ok"]} if "fast2sms" in url else {"sid": "X1"}
        return httpx.Response(200, json=body)

    monkeypatch.setattr(service.httpx, "post", fake_post)
    return calls


def use_twilio(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC1")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "secret")
    monkeypatch.setenv("TWILIO_FROM_NUMBER", "+15005550006")


def add_contact(client: TestClient, **changes: Any) -> dict[str, Any]:
    res = client.post(f"{BASE}/contacts", headers=AUTH, json={**PLUMBER, **changes})
    assert res.status_code == 201, res.text
    return res.json()


def report(client: TestClient, contact_id: str | None, key: str | None = None, **changes: Any) -> httpx.Response:
    headers = {**AUTH, **({"Idempotency-Key": key} if key else {})}
    return client.post(f"{BASE}/tasks", headers=headers, json={**FAULT, "contact_id": contact_id, **changes})


def alerts(client: TestClient) -> list[dict[str, Any]]:
    return client.get(f"{BASE}/alerts", headers=AUTH).json()


def test_reporting_a_fault_texts_the_plumber(
    client: TestClient, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAST2SMS_API_KEY", "key")
    contact = add_contact(client)
    assert contact["phone"] == "+919000000001"

    assert report(client, contact["id"]).status_code == 201
    assert len(sent) == 1
    assert sent[0]["headers"] == {"Authorization": "key"}
    assert sent[0]["json"] == {
        "route": "q",
        "numbers": "9000000001",
        "message": "NeeruGuard: No water at Kengeri Hostel A. No water in 2nd floor washroom. Fix by 29 Dec.",
    }
    [alert] = alerts(client)
    assert (alert["channel"], alert["status"], alert["provider"]) == ("sms", "accepted", "fast2sms")


def test_retried_report_does_not_alert_twice(
    client: TestClient, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAST2SMS_API_KEY", "key")
    contact = add_contact(client)
    report(client, contact["id"], key="same")
    assert report(client, contact["id"], key="same").status_code == 200
    assert len(sent) == 1


def test_twilio_sends_sms_and_call_and_escapes_the_spoken_text(
    client: TestClient, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    use_twilio(monkeypatch)
    contact = add_contact(client, channel="both")
    report(client, contact["id"], issue="Tap <1> & 2 leaking")
    assert [c["url"].rsplit("/", 1)[1] for c in sent] == ["Messages.json", "Calls.json"]
    assert sent[1]["data"]["To"] == "+919000000001"
    assert "Tap &lt;1&gt; &amp; 2 leaking" in sent[1]["data"]["Twiml"]
    assert [a["status"] for a in alerts(client)] == ["accepted", "accepted"]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (httpx.Response(400, json={"return": False, "status_code": 416, "message": "Insufficient wallet balance"}), "Insufficient wallet balance"),
        (httpx.Response(200, json={"return": False, "message": ["Invalid numbers"]}), "Invalid numbers"),
        (httpx.Response(200, text="<html>"), "The message service gave an unexpected answer"),
        (httpx.ConnectTimeout("slow"), "Could not reach the message service"),
    ],
)
def test_provider_trouble_keeps_the_task_and_shows_why(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, answer: httpx.Response | Exception, reason: str
) -> None:
    def fake_post(*_args: Any, **_kwargs: Any) -> httpx.Response:
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setenv("FAST2SMS_API_KEY", "key")
    monkeypatch.setattr(service.httpx, "post", fake_post)
    contact = add_contact(client)
    task = report(client, contact["id"])
    assert task.status_code == 201
    [alert] = alerts(client)
    assert (alert["status"], alert["error"]) == ("failed", reason)

    # The person can try again from the task.
    again = client.post(f"{BASE}/tasks/{task.json()['id']}/alerts", headers=AUTH, json={"contact_id": contact["id"]})
    assert again.status_code == 201
    assert len(alerts(client)) == 2


def test_without_keys_nothing_is_sent_and_it_says_so(client: TestClient, sent: list[dict[str, Any]]) -> None:
    assert client.get("/api/alert-setup").json() == {"sms": None, "call": None}
    report(client, add_contact(client)["id"])
    assert sent == []
    assert alerts(client)[0]["status"] == "not_configured"


def test_daily_limit_stops_sending(
    client: TestClient, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAST2SMS_API_KEY", "key")
    monkeypatch.setenv("MAX_ALERTS_PER_DAY", "2")
    contact = add_contact(client)
    for _ in range(3):
        report(client, contact["id"])
    assert len(sent) == 2
    assert [a["status"] for a in alerts(client)] == ["accepted", "accepted", "limit_reached"]


def test_tasks_without_a_contact_alert_nobody(client: TestClient, sent: list[dict[str, Any]]) -> None:
    assert report(client, None).status_code == 201
    assert alerts(client) == []
    assert report(client, "missing").status_code == 404


def test_contacts_need_the_access_code_consent_and_a_unique_number(client: TestClient) -> None:
    contact = add_contact(client)
    assert client.get(f"{BASE}/contacts").status_code == 401
    assert client.get(f"{BASE}/alerts").status_code == 401
    assert client.post(f"{BASE}/contacts", json=PLUMBER).status_code == 401
    assert client.post(f"{BASE}/contacts", headers=AUTH, json=PLUMBER).status_code == 409
    no_consent = client.post(f"{BASE}/contacts", headers=AUTH, json={**PLUMBER, "phone": "9000000002", "consent": False})
    assert no_consent.status_code == 422
    # The task list is readable without the code, so it must not leak the number.
    report(client, contact["id"])
    assert "9000000001" not in client.get(f"{BASE}/tasks").text


def test_removing_a_contact_keeps_the_alert_history(client: TestClient) -> None:
    contact = add_contact(client)
    report(client, contact["id"])
    assert client.delete(f"{BASE}/contacts/{contact['id']}", headers=AUTH).status_code == 204
    assert client.get(f"{BASE}/contacts", headers=AUTH).json() == []
    [alert] = alerts(client)
    assert (alert["contact_id"], alert["contact_name"]) == (None, "Ramesh")
    assert client.delete(BASE, headers=AUTH).status_code == 200


def test_long_message_is_cut_to_one_sms(client: TestClient) -> None:
    contact = add_contact(client)
    report(client, contact["id"], issue="water " * 80)
    report(client, contact["id"], issue="ನೀರು ಬರುತ್ತಿಲ್ಲ " * 30)
    english, kannada = (a["message"] for a in alerts(client))
    assert len(english) <= 160 and english.endswith("... Fix by 29 Dec.")
    assert len(kannada) <= 134


@pytest.mark.parametrize("value", ["9000000001", "09000000001", "+91 90000-00001", "919000000001"])
def test_phone_formats(value: str) -> None:
    assert normalize_indian_mobile(value) == "+919000000001"


@pytest.mark.parametrize("value", ["12345", "5000000001", "+14155550100", "90000000012", ""])
def test_bad_phone_numbers(value: str) -> None:
    with pytest.raises(ValueError):
        normalize_indian_mobile(value)


def test_daily_limit_holds_when_faults_arrive_together(
    client: TestClient, sent: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAST2SMS_API_KEY", "key")
    monkeypatch.setenv("MAX_ALERTS_PER_DAY", "1")
    contact = add_contact(client)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: report(client, contact["id"]).status_code, range(8)))
    assert results == [201] * 8
    assert len(sent) <= 1
