"""Text or call a registered contact when a fault is reported.

SMS goes through Fast2SMS when its key is set, otherwise Twilio. Calls go through Twilio.
Keys come from environment variables; see "Alerts by SMS or call" in the README.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any
from xml.sax.saxutils import escape

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import Alert, Building, Contact, Task

logger = logging.getLogger(__name__)

FAST2SMS_URL = "https://www.fast2sms.com/dev/bulkV2"
TWILIO_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/{resource}.json"

ISSUE_LABELS = {
    "no_water": "No water",
    "blocked_gutter": "Blocked gutter",
    "filter_cleaning": "Filter cleaning",
    "leak": "Leak",
    "other": "Fault",
}


class AlertError(Exception):
    """The provider refused the alert or could not be reached."""


def get_contact_or_404(contact_id: str, building_id: str, db: Session) -> Contact:
    """Fetch a contact that belongs to this building or raise 404."""
    contact = db.get(Contact, contact_id)
    if contact is None or contact.building_id != building_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "contact_id", "message": "This contact is not registered for the building"}],
        )
    return contact


def alert_setup(settings: Settings) -> dict[str, str | None]:
    """Name the provider that handles each channel, or None when its keys are missing."""
    twilio = all((settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from_number))
    return {
        "sms": "fast2sms" if settings.fast2sms_api_key else "twilio" if twilio else None,
        "call": "twilio" if twilio else None,
    }


def build_message(building: Building, task: Task) -> str:
    """Describe the fault in one SMS (two parts for non-English text, which fits fewer letters)."""
    head = f"NeeruGuard: {ISSUE_LABELS.get(task.issue_type, 'Fault')} at {' '.join(building.name.split())[:50]}. "
    due = date.fromisoformat(task.due_date)
    tail = f". Fix by {due.day} {due:%b}."
    issue = " ".join(task.issue.split()).rstrip(".")
    limit = 160 if (head + issue).isascii() else 134
    room = limit - len(head) - len(tail)
    if len(issue) > room:
        issue = issue[: room - 2].rstrip() + ".."
    return f"{head}{issue}{tail}"


def _post(url: str, settings: Settings, **kwargs: Any) -> dict[str, Any]:
    try:
        response = httpx.post(url, timeout=settings.alert_timeout_s, **kwargs)
    except httpx.HTTPError as exc:
        raise AlertError("Could not reach the message service") from exc
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        body = {}
    if response.is_error or body.get("return") is False:
        reason = body.get("message") or f"The message service answered {response.status_code}"
        if isinstance(reason, list):
            reason = "; ".join(str(part) for part in reason)
        raise AlertError(str(reason)[:300])
    return body


def _send_fast2sms(settings: Settings, phone: str, message: str) -> str | None:
    body = _post(
        FAST2SMS_URL,
        settings,
        headers={"Authorization": settings.fast2sms_api_key},
        json={"route": "q", "message": message, "numbers": phone.removeprefix("+91")},
    )
    if body.get("return") is not True:
        raise AlertError("The message service gave an unexpected answer")
    return body.get("request_id")


def _send_twilio(settings: Settings, channel: str, phone: str, message: str) -> str | None:
    data = {"To": phone, "From": settings.twilio_from_number}
    if channel == "call":
        say = f'<Say language="en-IN">{escape(message)}</Say>'
        data["Twiml"] = f'<Response>{say}<Pause length="1"/>{say}</Response>'
    else:
        data["Body"] = message
    body = _post(
        TWILIO_URL.format(sid=settings.twilio_account_sid, resource="Calls" if channel == "call" else "Messages"),
        settings,
        auth=(settings.twilio_account_sid, settings.twilio_auth_token),
        data=data,
    )
    if not body.get("sid"):
        raise AlertError("The message service gave an unexpected answer")
    return body["sid"]


def _alerts_in_last_day(db: Session, building_id: str) -> int:
    stmt = select(func.count()).select_from(Alert).where(
        Alert.building_id == building_id,
        Alert.status.in_(("sending", "accepted")),
        Alert.created_at >= datetime.now(timezone.utc) - timedelta(days=1),
    )
    return db.scalar(stmt) or 0


def send_task_alerts(db: Session, building: Building, task: Task, contact: Contact) -> list[Alert]:
    """Alert the contact on their channel(s) and keep the outcome. Never raises for provider trouble."""
    settings = get_settings()
    setup = alert_setup(settings)
    message = build_message(building, task)
    alerts: list[Alert] = []
    for channel in ("sms", "call") if contact.channel == "both" else (contact.channel,):
        provider = setup[channel]
        alert = Alert(
            building_id=building.id,
            task_id=task.id,
            contact_id=contact.id,
            contact_name=contact.name,
            channel=channel,
            status="sending",
            provider=provider,
            message=message,
        )
        if provider is None:
            alert.status = "not_configured"
        db.add(alert)
        db.commit()
        # Anyone holding the access code can report faults, so cap what they can spend in a day.
        # This alert is already saved and counted, so requests arriving together cannot pass the cap.
        if alert.status == "sending" and _alerts_in_last_day(db, building.id) > settings.max_alerts_per_day:
            alert.status = "limit_reached"
            db.commit()
        if alert.status == "sending":
            try:
                if provider == "fast2sms":
                    alert.provider_ref = _send_fast2sms(settings, contact.phone, message)
                else:
                    alert.provider_ref = _send_twilio(settings, channel, contact.phone, message)
                alert.status = "accepted"
            except AlertError as exc:
                logger.warning("Alert %s was not sent: %s", alert.id, exc)
                alert.status = "failed"
                alert.error = str(exc)
            db.commit()
        alerts.append(alert)
    return alerts
