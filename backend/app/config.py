"""Backend configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Application settings with safe defaults for local development."""

    cors_origins: tuple[str, ...]
    open_meteo_base_url: str
    open_meteo_timeout_s: float
    max_csv_bytes: int
    timezone: str
    min_historical_year: int
    database_url: str
    private_photos_dir: str
    max_photo_bytes: int
    site_cache_dir: str
    nominatim_base_url: str
    fast2sms_api_key: str
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_from_number: str
    alert_timeout_s: float
    max_alerts_per_day: int


def get_settings() -> Settings:
    """Load settings from environment variables."""
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    default_photos_dir = str(Path(__file__).resolve().parents[1] / "private_photos")
    return Settings(
        cors_origins=origins,
        open_meteo_base_url=os.getenv(
            "OPEN_METEO_BASE_URL",
            "https://archive-api.open-meteo.com/v1/archive",
        ),
        open_meteo_timeout_s=float(os.getenv("OPEN_METEO_TIMEOUT_S", "20.0")),
        max_csv_bytes=int(os.getenv("MAX_CSV_BYTES", str(1024 * 1024))),
        timezone=os.getenv("RAINFALL_TIMEZONE", "Asia/Kolkata"),
        min_historical_year=int(os.getenv("MIN_HISTORICAL_YEAR", "1940")),
        database_url=os.getenv("DATABASE_URL", "sqlite:///neeruguard.sqlite3"),
        private_photos_dir=os.getenv("PRIVATE_PHOTOS_DIR", default_photos_dir),
        max_photo_bytes=int(os.getenv("MAX_PHOTO_BYTES", str(5 * 1024 * 1024))),
        site_cache_dir=os.getenv("SITE_CACHE_DIR", str(Path(__file__).resolve().parents[1] / ".site_cache")),
        nominatim_base_url=os.getenv("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"),
        fast2sms_api_key=os.getenv("FAST2SMS_API_KEY", "").strip(),
        twilio_account_sid=os.getenv("TWILIO_ACCOUNT_SID", "").strip(),
        twilio_auth_token=os.getenv("TWILIO_AUTH_TOKEN", "").strip(),
        twilio_from_number=os.getenv("TWILIO_FROM_NUMBER", "").strip(),
        alert_timeout_s=float(os.getenv("ALERT_TIMEOUT_S", "10.0")),
        max_alerts_per_day=int(os.getenv("MAX_ALERTS_PER_DAY", "20")),
    )
