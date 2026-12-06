"""Unit tests for rainfall retrieval, provenance, and CSV validation."""

from __future__ import annotations

import io
import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest

from rainfall import (
    RainfallUpstreamError,
    RainfallValidationError,
    allowed_year_range,
    fetch_open_meteo_year,
    parse_rainfall_csv,
)

SAMPLE_CSV_PATH = Path(__file__).resolve().parents[2] / "docs" / "sample_rainfall_2024.csv"


def test_allowed_year_range_uses_current_date() -> None:
    assert allowed_year_range(today=date(2026, 11, 28)) == (1940, 2025)
    assert allowed_year_range(today=date(2027, 1, 5)) == (1940, 2026)


def test_parse_bundled_sample_csv_2024() -> None:
    raw = SAMPLE_CSV_PATH.read_bytes()
    series = parse_rainfall_csv(raw)
    assert series.source == "uploaded_csv"
    assert series.day_count == 366
    assert series.complete_year is True
    assert series.missing_date_count == 0
    assert series.start_date == "2024-01-01"
    assert series.end_date == "2024-12-31"
    assert len(series.sha256) == 64


def test_parse_incomplete_contiguous_csv_flags_complete_year_false() -> None:
    csv_text = "date,rainfall_mm\n2024-01-01,0.0\n2024-01-02,4.5\n2024-01-03,1.0\n"
    series = parse_rainfall_csv(csv_text.encode("utf-8"))
    assert series.day_count == 3
    assert series.complete_year is False
    assert series.missing_date_count == 363


def test_parse_csv_collects_every_bad_row_type() -> None:
    csv_text = "\n".join(
        [
            "date,rainfall_mm",
            "2024-01-01,5.0",
            "not-a-date,2.0",
            "2024-01-02,-3.5",
            "2024-01-03,abc",
            "2024-01-01,1.0",
            "2024-01-05,4.0",  # gap after 2024-01-03 (missing 2024-01-04)
        ]
    )
    with pytest.raises(RainfallValidationError) as exc_info:
        parse_rainfall_csv(csv_text.encode("utf-8"))

    errors = exc_info.value.errors
    assert exc_info.value.status_code == 422
    messages = [e.message for e in errors]
    assert any("Invalid ISO date" in m for m in messages)
    assert any("non-negative" in m for m in messages)
    assert any("Non-numeric" in m for m in messages)
    assert any("Duplicate date" in m for m in messages)
    assert any("Gap of 1 missing date" in m for m in messages)


def test_parse_csv_rejects_oversized_file() -> None:
    with pytest.raises(RainfallValidationError) as exc_info:
        parse_rainfall_csv(b"x" * 200, max_bytes=100)
    assert exc_info.value.errors[0].field == "file"


class _FakeHTTPResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def test_open_meteo_fetch_success_and_provenance() -> None:
    from datetime import timedelta

    start = date(2023, 1, 1)
    times = [(start + timedelta(days=i)).isoformat() for i in range(365)]
    precip = [2.0 if i % 10 == 0 else 0.0 for i in range(365)]
    fake_payload = json.dumps({"daily": {"time": times, "precipitation_sum": precip}}).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(fake_payload)):
        series = fetch_open_meteo_year(year=2023, lat=12.9144, lon=77.4870, today=date(2026, 11, 28))

    assert series.source == "open_meteo_era5"
    assert series.model == "ERA5"
    assert series.latitude == 12.9144
    assert series.longitude == 77.4870
    assert series.day_count == 365
    assert series.complete_year is True
    assert len(series.sha256) == 64


def test_open_meteo_rejects_missing_days() -> None:
    fake_payload = json.dumps(
        {"daily": {"time": ["2023-01-01", "2023-01-02"], "precipitation_sum": [0.0, 1.0]}}
    ).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(fake_payload)):
        with pytest.raises(RainfallUpstreamError, match="Gaps are never filled"):
            fetch_open_meteo_year(year=2023, lat=12.9144, lon=77.4870, today=date(2026, 11, 28))
