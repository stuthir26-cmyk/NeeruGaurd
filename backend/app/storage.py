"""Private photo storage interface and EXIF/location stripping (PRD F5 & F9)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import get_settings

ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}


class PhotoValidationError(Exception):
    """Raised when an uploaded photo fails type, size, or decode validation."""

    def __init__(self, field: str, message: str, status_code: int = 422) -> None:
        self.field = field
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class PhotoStorage(Protocol):
    """Abstract storage interface ready for private object storage (S3/GCS/R2) later."""

    def save(self, key: str, data: bytes) -> str:
        """Persist raw bytes under an opaque key and return the storage key."""

    def read(self, key: str) -> bytes:
        """Read raw bytes for an opaque storage key."""

    def delete(self, key: str) -> None:
        """Delete stored bytes if present."""


class LocalPrivatePhotoStorage:
    """Stores photos in a local private directory never exposed over HTTP static routes."""

    def __init__(self, base_dir: str | Path) -> None:
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        target = (self.base_dir / key).resolve()
        if self.base_dir not in target.parents and target != self.base_dir:
            raise ValueError("Invalid storage key path")
        return target

    def save(self, key: str, data: bytes) -> str:
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def read(self, key: str) -> bytes:
        target = self._resolve_key(key)
        return target.read_bytes()

    def delete(self, key: str) -> None:
        target = self._resolve_key(key)
        if target.exists():
            target.unlink()


def get_photo_storage() -> PhotoStorage:
    """Return the configured photo storage backend."""
    return LocalPrivatePhotoStorage(get_settings().private_photos_dir)


def sanitize_photo(raw_bytes: bytes, *, max_bytes: int) -> tuple[bytes, str, str]:
    """Validate JPEG/PNG/WebP image within size limit and strip all EXIF/GPS metadata."""
    if not raw_bytes:
        raise PhotoValidationError("file", "Uploaded file is empty", status_code=422)
    if len(raw_bytes) > max_bytes:
        raise PhotoValidationError(
            "file",
            f"Photo exceeds maximum allowed size of {max_bytes} bytes (5 MB)",
            status_code=413,
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_FORMATS:
                raise PhotoValidationError(
                    "file",
                    "Only JPEG, PNG, and WebP images are accepted",
                    status_code=415,
                )
            # Apply EXIF orientation to pixels before dropping all EXIF/GPS tags
            transposed = ImageOps.exif_transpose(img)
            content_type, ext = ALLOWED_FORMATS[img_format]

            if img_format == "JPEG" and transposed.mode not in ("RGB", "L"):
                transposed = transposed.convert("RGB")

            # Rebuild image pixel buffer cleanly so no EXIF, GPS, or ancillary chunks remain
            # (frombytes copies raw pixels only; Image.getdata is deprecated in Pillow 12+)
            clean = Image.frombytes(transposed.mode, transposed.size, transposed.tobytes())
            if transposed.mode == "P" and transposed.getpalette() is not None:
                clean.putpalette(transposed.getpalette())

            out = io.BytesIO()
            save_kwargs: dict[str, object] = {"format": img_format}
            if img_format in ("JPEG", "WEBP"):
                save_kwargs["quality"] = 85
            clean.save(out, **save_kwargs)
            return out.getvalue(), content_type, ext
    except PhotoValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise PhotoValidationError("file", f"Invalid or corrupted image file: {exc}", status_code=422) from exc
