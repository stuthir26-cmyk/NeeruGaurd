"""Per-building access token authentication for pilot records (PRD F9)."""

from __future__ import annotations

import hashlib
import secrets

from fastapi import Depends, Header, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Building


def hash_token(raw_token: str) -> str:
    """Return a deterministic SHA-256 hex digest of an access token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_access_token() -> str:
    """Generate a high-entropy URL-safe building access token."""
    return secrets.token_urlsafe(24)


def get_building_or_404(building_id: str, db: Session) -> Building:
    """Fetch a building by ID or raise 404."""
    building = db.get(Building, building_id)
    if building is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=[{"field": "building_id", "message": f"Building '{building_id}' not found"}],
        )
    return building


def require_building_token(
    building_id: str = Path(...),
    x_building_token: str | None = Header(default=None, alias="X-Building-Token"),
    db: Session = Depends(get_db),
) -> Building:
    """Validate the X-Building-Token header against the target building."""
    building = get_building_or_404(building_id, db)
    if not x_building_token or not x_building_token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=[{"field": "X-Building-Token", "message": "Missing X-Building-Token header"}],
        )
    expected_hash = building.access_token_hash
    provided_hash = hash_token(x_building_token.strip())
    if not secrets.compare_digest(provided_hash, expected_hash):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=[{"field": "X-Building-Token", "message": "Invalid X-Building-Token for this building"}],
        )
    return building
