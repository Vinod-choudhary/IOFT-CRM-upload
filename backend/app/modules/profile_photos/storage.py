import logging
import os
import re
import warnings
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from app.core.config import settings


logger = logging.getLogger(__name__)

MAX_IMAGE_PIXELS = 40_000_000
PHOTO_FORMATS = {
    ".jpg": ("image/jpeg", "JPEG"),
    ".jpeg": ("image/jpeg", "JPEG"),
    ".png": ("image/png", "PNG"),
    ".webp": ("image/webp", "WEBP"),
}
PHOTO_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}\.(jpg|jpeg|png|webp)$")


def max_photo_size_bytes() -> int:
    if settings.PROFILE_PHOTO_MAX_SIZE_MB < 1:
        raise ValueError("PROFILE_PHOTO_MAX_SIZE_MB must be at least 1.")
    return settings.PROFILE_PHOTO_MAX_SIZE_MB * 1024 * 1024


def accepted_photo_mime_types() -> list[str]:
    return sorted({mime_type for mime_type, _ in PHOTO_FORMATS.values()})


def _extension_for_upload(filename: str) -> str:
    if (
        not filename
        or len(filename) > 255
        or "/" in filename
        or "\\" in filename
        or filename in {".", ".."}
    ):
        raise HTTPException(status_code=422, detail="A valid image filename is required.")
    extension = Path(filename).suffix.lower()
    if extension not in PHOTO_FORMATS:
        raise HTTPException(
            status_code=415,
            detail="Use a JPG, JPEG, PNG, or WEBP image.",
        )
    return extension


def validate_photo(
    filename: str,
    content_type: str | None,
    content: bytes,
) -> tuple[str, str]:
    extension = _extension_for_upload(filename)
    expected_mime_type, expected_format = PHOTO_FORMATS[extension]

    if not content:
        raise HTTPException(status_code=422, detail="The uploaded image is empty.")
    if len(content) > max_photo_size_bytes():
        raise HTTPException(
            status_code=413,
            detail=(
                "Profile photographs cannot exceed "
                f"{settings.PROFILE_PHOTO_MAX_SIZE_MB} MB."
            ),
        )
    actual_mime_type = (content_type or "").split(";", 1)[0].strip().lower()
    if actual_mime_type != expected_mime_type:
        raise HTTPException(
            status_code=415,
            detail="The image content type does not match the file extension.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format != expected_format:
                    raise HTTPException(
                        status_code=415,
                        detail="The image signature does not match its file extension.",
                    )
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        status_code=413,
                        detail="The image dimensions are too large.",
                    )
                image.verify()

            with Image.open(BytesIO(content)) as image:
                image.load()
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=422,
            detail="The uploaded image is corrupted or unsupported.",
        ) from exc

    return extension, expected_mime_type


def _storage_root() -> Path:
    root = Path(settings.PROFILE_PHOTO_STORAGE_DIR).expanduser()
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[4] / root
    root = root.resolve()
    public_root = (Path(__file__).resolve().parents[4] / "frontend").resolve()
    try:
        root.relative_to(public_root)
    except ValueError:
        return root
    raise ValueError("Profile photographs must be stored outside the frontend directory.")


def photo_path(storage_key: str) -> Path:
    if not PHOTO_KEY_PATTERN.fullmatch(storage_key):
        raise HTTPException(
            status_code=500,
            detail="The profile photograph storage reference is invalid.",
        )

    root = _storage_root()
    path = (root / storage_key).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail="The profile photograph storage reference is invalid.",
        ) from exc
    return path


def store_photo(content: bytes, extension: str) -> tuple[str, Path]:
    storage_key = f"{uuid4().hex}{extension}"
    path = photo_path(storage_key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            path.parent.chmod(0o700)
        with path.open("xb") as stored_file:
            stored_file.write(content)
        if os.name != "nt":
            path.chmod(0o600)
    except OSError as exc:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not clean up a failed profile photo write.")
        logger.exception("Could not store a profile photograph.")
        raise HTTPException(
            status_code=500,
            detail="The profile photograph could not be stored.",
        ) from exc
    return storage_key, path


def delete_stored_photo(storage_key: str) -> None:
    path = photo_path(storage_key)
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.exception("Could not remove a profile photograph.")
        raise HTTPException(
            status_code=500,
            detail="Profile photograph file cleanup failed.",
        ) from exc
