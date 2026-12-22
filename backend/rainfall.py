"""Rainfall data retrieval (Open-Meteo ERA5), CSV validation, and provenance."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Sequence
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from simulation import RainDay, is_complete_calendar_year


@dataclass(frozen=True)
class RowError:
    """Structured per-row validation error for CSV uploads."""

    row: int
    field: str
    message: str


class RainfallValidationError(Exception):
    """Raised when rainfall input fails validation."""

    def __init__(self, errors: list[RowError], status_code: int = 422) -> None:
        self.errors = errors
        self.status_code = status_code
        summary = "; ".join(f"Row {e.row} ({e.field}): {e.message}" for e in errors[:5])
        super().__init__(summary or "Rainfall validation failed")


class RainfallUpstreamError(Exception):
    """Raised when the Open-Meteo archive API cannot be reached or returns invalid data."""


@dataclass(frozen=True)
class RainfallSeries:
    """Validated rainfall series with full provenance metadata."""

    source: str
    model: str
    latitude: float | None
    longitude: float | None
    start_date: str
    end_date: str
    fetched_at: str
    sha256: str
    day_count: int
    complete_year: bool
    missing_date_count: int
    days: list[RainDay]


def allowed_year_range(
    *,
    min_year: int = 1940,
    tz_name: str = "Asia/Kolkata",
    today: date | None = None,
) -> tuple[int, int]:
    """Return (min_year, max_year) where max_year is last full calendar year."""
    if today is not None:
        current = today
    else:
        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            tz = timezone(timedelta(hours=5, minutes=30)) if tz_name == "Asia/Kolkata" else timezone.utc
        current = datetime.now(tz).date()
    return min_year, current.year - 1


def compute_series_sha256(days: Sequence[RainDay]) -> str:
    """Compute a deterministic SHA-256 hex digest for a rainfall series."""
    hasher = hashlib.sha256()
    for day in days:
        hasher.update(f"{day.date}:{day.rainfall_mm:.4f}\n".encode("utf-8"))
    return hasher.hexdigest()


def _expected_days_in_year(year: int) -> int:
    return 366 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 365


def fetch_open_meteo_year(
    *,
    year: int,
    lat: float,
    lon: float,
    base_url: str = "https://archive-api.open-meteo.com/v1/archive",
    timeout_s: float = 20.0,
    min_year: int = 1940,
    tz_name: str = "Asia/Kolkata",
    today: date | None = None,
) -> RainfallSeries:
    """Fetch a complete historical year of daily precipitation_sum from Open-Meteo ERA5."""
    low_year, high_year = allowed_year_range(min_year=min_year, tz_name=tz_name, today=today)
    if year < low_year or year > high_year:
        raise RainfallValidationError(
            [RowError(row=0, field="year", message=f"Year must be between {low_year} and {high_year}")],
            status_code=400,
        )
    if not (-90.0 <= lat <= 90.0):
        raise RainfallValidationError(
            [RowError(row=0, field="lat", message="Latitude must be between -90 and 90")],
            status_code=400,
        )
    if not (-180.0 <= lon <= 180.0):
        raise RainfallValidationError(
            [RowError(row=0, field="lon", message="Longitude must be between -180 and 180")],
            status_code=400,
        )

    start_date = f"{year}-01-01"
    end_date = f"{year}-12-31"
    params = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "precipitation_sum",
            "timezone": tz_name,
            "models": "era5",
        }
    )
    url = f"{base_url}?{params}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "NeeruGuard/0.1.0"})

    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RainfallUpstreamError(f"Failed to fetch Open-Meteo rainfall: {exc}") from exc

    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise RainfallUpstreamError("Open-Meteo response missing 'daily' object")

    times = daily.get("time")
    precip = daily.get("precipitation_sum")
    if not isinstance(times, list) or not isinstance(precip, list) or len(times) != len(precip):
        raise RainfallUpstreamError("Open-Meteo response has malformed 'time' or 'precipitation_sum' arrays")

    expected_days = _expected_days_in_year(year)
    if len(times) != expected_days:
        raise RainfallUpstreamError(
            f"Open-Meteo returned {len(times)} days for {year}; expected {expected_days}. Gaps are never filled."
        )

    days: list[RainDay] = []
    for idx, (d_str, val) in enumerate(zip(times, precip)):
        if val is None or not isinstance(val, (int, float)) or math.isnan(float(val)) or float(val) < 0:
            raise RainfallUpstreamError(
                f"Open-Meteo returned invalid or missing precipitation on {d_str} (index {idx})."
            )
        days.append(RainDay(date=str(d_str), rainfall_mm=float(val)))

    if not is_complete_calendar_year([d.date for d in days]):
        raise RainfallUpstreamError(f"Open-Meteo dates for {year} are not a contiguous 1 Jan–31 Dec series.")

    return RainfallSeries(
        source="open_meteo_era5",
        model="ERA5",
        latitude=lat,
        longitude=lon,
        start_date=days[0].date,
        end_date=days[-1].date,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        sha256=compute_series_sha256(days),
        day_count=len(days),
        complete_year=True,
        missing_date_count=0,
        days=days,
    )


@dataclass(frozen=True)
class SiteRainfall:
    """Several complete years of daily rainfall plus the current year so far."""

    latitude: float
    longitude: float
    fetched_at: str
    history: list[RainDay]  # complete calendar years only
    current: list[RainDay]  # 1 Jan of this year up to the latest published day


def fetch_site_rainfall(
    *,
    lat: float,
    lon: float,
    years: int = 10,
    base_url: str = "https://archive-api.open-meteo.com/v1/archive",
    timeout_s: float = 20.0,
    tz_name: str = "Asia/Kolkata",
    today: date | None = None,
) -> SiteRainfall:
    """Fetch the last ``years`` complete years and this year so far in one ERA5 request.

    ERA5 is published about five days late, so the newest days come back empty. Those
    trailing days are dropped; an empty day anywhere else is an error, never filled.
    """
    _, last_year = allowed_year_range(tz_name=tz_name, today=today)
    first_year = last_year - years  # one spare, for early January (see below)
    end = today or datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    params = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": f"{first_year}-01-01",
            "end_date": end.isoformat(),
            "daily": "precipitation_sum",
            "timezone": tz_name,
            "models": "era5",
        }
    )
    req = urllib.request.Request(
        f"{base_url}?{params}", headers={"Accept": "application/json", "User-Agent": "NeeruGuard/0.1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RainfallUpstreamError(f"Failed to fetch Open-Meteo rainfall: {exc}") from exc

    daily = payload.get("daily") if isinstance(payload, dict) else None
    times = daily.get("time") if isinstance(daily, dict) else None
    precip = daily.get("precipitation_sum") if isinstance(daily, dict) else None
    if not isinstance(times, list) or not isinstance(precip, list) or len(times) != len(precip):
        raise RainfallUpstreamError("Open-Meteo response has malformed 'time' or 'precipitation_sum' arrays")

    values = list(zip(times, precip))
    while values and values[-1][1] is None:
        values.pop()
    days: list[RainDay] = []
    expected = date(first_year, 1, 1)
    for day, val in values:
        if day != expected.isoformat() or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
            raise RainfallUpstreamError(f"Open-Meteo returned invalid or missing rainfall around {expected.isoformat()}")
        days.append(RainDay(date=day, rainfall_mm=float(val)))
        expected += timedelta(days=1)

    # `expected` is now the first day without data. In early January last year may still
    # be waiting for its final days, so the split follows the data, not the calendar.
    split = f"{expected.year}-01-01"
    history = [d for d in days if f"{expected.year - years}-01-01" <= d.date < split]
    if not history:
        raise RainfallUpstreamError("Open-Meteo returned no complete year of rainfall")
    return SiteRainfall(
        latitude=lat,
        longitude=lon,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        history=history,
        current=[d for d in days if d.date >= split],
    )


def parse_rainfall_csv(raw_bytes: bytes, *, max_bytes: int = 1024 * 1024) -> RainfallSeries:
    """Parse and validate a `date,rainfall_mm` CSV, collecting every row error."""
    if len(raw_bytes) > max_bytes:
        raise RainfallValidationError(
            [RowError(row=0, field="file", message=f"CSV exceeds {max_bytes} bytes limit")]
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RainfallValidationError(
            [RowError(row=0, field="file", message=f"File must be UTF-8 encoded: {exc}")]
        ) from exc

    # Strip leading metadata comment lines (e.g. `# synthetic sample`) before header
    lines = text.splitlines()
    non_comment_lines = [
        (idx + 1, line) for idx, line in enumerate(lines) if line.strip() and not line.lstrip().startswith("#")
    ]
    if not non_comment_lines:
        raise RainfallValidationError(
            [RowError(row=1, field="file", message="CSV file is empty")]
        )

    header_row_num, header_line = non_comment_lines[0]
    header_fields = [h.strip() for h in next(csv.reader([header_line]))]
    if header_fields != ["date", "rainfall_mm"]:
        raise RainfallValidationError(
            [
                RowError(
                    row=header_row_num,
                    field="header",
                    message="CSV header must be exactly 'date,rainfall_mm'",
                )
            ]
        )

    errors: list[RowError] = []
    seen_dates: dict[date, int] = {}
    parsed_dates: list[tuple[int, date]] = []
    parsed_rows: list[tuple[int, date, float]] = []

    for row_num, raw_line in non_comment_lines[1:]:
        row_cells = [c.strip() for c in next(csv.reader([raw_line]))]
        if len(row_cells) != 2:
            errors.append(
                RowError(row=row_num, field="row", message="Expected exactly 2 columns: date,rainfall_mm")
            )
            continue

        date_str, rain_str = row_cells
        parsed_date: date | None = None
        rain_val: float | None = None
        try:
            parsed_date = date.fromisoformat(date_str)
        except ValueError:
            errors.append(
                RowError(row=row_num, field="date", message=f"Invalid ISO date '{date_str}' (expected YYYY-MM-DD)")
            )

        try:
            candidate_rain = float(rain_str)
            if not math.isfinite(candidate_rain) or candidate_rain < 0:
                errors.append(
                    RowError(
                        row=row_num,
                        field="rainfall_mm",
                        message=f"Rainfall must be a non-negative finite number, got '{rain_str}'",
                    )
                )
            else:
                rain_val = candidate_rain
        except ValueError:
            errors.append(
                RowError(
                    row=row_num,
                    field="rainfall_mm",
                    message=f"Non-numeric rainfall value '{rain_str}'",
                )
            )

        if parsed_date is not None:
            if parsed_date in seen_dates:
                errors.append(
                    RowError(
                        row=row_num,
                        field="date",
                        message=f"Duplicate date '{date_str}' (first seen at row {seen_dates[parsed_date]})",
                    )
                )
            else:
                seen_dates[parsed_date] = row_num
                parsed_dates.append((row_num, parsed_date))
                if rain_val is not None:
                    parsed_rows.append((row_num, parsed_date, rain_val))

    if not non_comment_lines[1:]:
        errors.append(RowError(row=header_row_num + 1, field="file", message="CSV contains no data rows"))

    # Check chronological order and calendar gaps across all valid non-duplicate dates
    for idx in range(1, len(parsed_dates)):
        prev_row, prev_date = parsed_dates[idx - 1]
        curr_row, curr_date = parsed_dates[idx]
        delta = (curr_date - prev_date).days
        if delta < 0:
            errors.append(
                RowError(
                    row=curr_row,
                    field="date",
                    message=f"Date '{curr_date.isoformat()}' is out of chronological order after '{prev_date.isoformat()}'",
                )
            )
        elif delta > 1:
            missing_count = delta - 1
            errors.append(
                RowError(
                    row=curr_row,
                    field="date",
                    message=f"Gap of {missing_count} missing date(s) between '{prev_date.isoformat()}' and '{curr_date.isoformat()}'",
                )
            )

    if errors:
        raise RainfallValidationError(errors)

    days = [RainDay(date=d.isoformat(), rainfall_mm=val) for _, d, val in parsed_rows]
    complete = is_complete_calendar_year([d.date for d in days])
    expected_year_days = _expected_days_in_year(parsed_rows[0][1].year)
    missing_date_count = 0 if complete else max(0, expected_year_days - len(days))

    return RainfallSeries(
        source="uploaded_csv",
        model="measured_csv",
        latitude=None,
        longitude=None,
        start_date=days[0].date,
        end_date=days[-1].date,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        sha256=compute_series_sha256(days),
        day_count=len(days),
        complete_year=complete,
        missing_date_count=missing_date_count,
        days=days,
    )
