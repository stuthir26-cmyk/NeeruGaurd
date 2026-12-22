"""Keep real SMS and call keys out of every test."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def no_real_alert_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("FAST2SMS_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER", "MAX_ALERTS_PER_DAY"):
        monkeypatch.delenv(name, raising=False)
