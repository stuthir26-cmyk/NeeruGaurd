"""Backend configuration loaded from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Application settings with safe defaults for local development."""

    cors_origins: tuple[str, ...]
    open_meteo_base_url: str
    open_meteo_timeout_s: float
    max_csv_bytes: int
    timezone: str
    min_historical_year: int


def get_settings() -> Settings:
    """Load settings from environment variables."""
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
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
    )
