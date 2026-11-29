"""Image validation, normalisation, hashing and storage."""

from __future__ import annotations

import contextlib
import hashlib
import io
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO", "BMP", "GIF", "TIFF"}
MODEL_MAX_SIDE = 1600
STORED_MAX_SIDE = 1280

_EXIF_IFD = 0x8769
_DATETIME_ORIGINAL = 36867
_DATETIME = 306


class ImageValidationError(ValueError):
    """Raised when uploaded bytes are not a usable image."""


@dataclass
class PreparedImage:
    image: Image.Image
    raw_bytes: bytes
    sha256: str
    dhash: str
    source_format: str
    exif: Image.Exif

    @property
    def width(self) -> int:
        return self.image.width

    @property
    def height(self) -> int:
        return self.image.height


def prepare_image(data: bytes, max_mb: float = 15.0) -> PreparedImage:
    """Validate raw bytes, apply EXIF orientation and compute hashes."""
    if not data:
        raise ImageValidationError("The uploaded file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise ImageValidationError(f"Image is larger than the {max_mb:g} MB limit.")

    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, SyntaxError) as error:
        raise ImageValidationError("The file is not a readable image.") from error

    source_format = (image.format or "").upper()
    if source_format not in SUPPORTED_FORMATS:
        raise ImageValidationError(f"Unsupported image format: {source_format or 'unknown'}.")

    exif = image.getexif()
    oriented = ImageOps.exif_transpose(image)
    if oriented.mode != "RGB":
        oriented = oriented.convert("RGB")

    return PreparedImage(
        image=oriented,
        raw_bytes=data,
        sha256=hashlib.sha256(data).hexdigest(),
        dhash=difference_hash(oriented),
        source_format=source_format,
        exif=exif,
    )


def difference_hash(image: Image.Image, hash_size: int = 8) -> str:
    """64-bit perceptual difference hash as 16 hex characters.

    Visually similar images (resized, recompressed, slightly edited) produce
    hashes with a small Hamming distance.
    """
    grey = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = grey.tobytes()
    bits = 0
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits = (bits << 1) | (pixels[offset + col] > pixels[offset + col + 1])
    return f"{bits:0{hash_size * hash_size // 4}x}"


def hamming_distance(first: str, second: str) -> int:
    if not first or not second or len(first) != len(second):
        return 64
    return bin(int(first, 16) ^ int(second, 16)).count("1")


def _resized(image: Image.Image, max_side: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return copy


def encode_jpeg(image: Image.Image, max_side: int = MODEL_MAX_SIDE, quality: int = 88) -> bytes:
    buffer = io.BytesIO()
    _resized(image, max_side).save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def save_image(prepared: PreparedImage, directory: Path) -> Path:
    """Store a resized JPEG named by content hash, so identical uploads share one file."""
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{prepared.sha256}.jpg"
    if not path.exists():
        path.write_bytes(encode_jpeg(prepared.image, STORED_MAX_SIDE, quality=85))
    return path


def exif_datetime(exif: Image.Exif) -> datetime | None:
    """Return the capture time recorded by the camera, if any."""
    candidates = []
    with contextlib.suppress(KeyError, AttributeError):
        candidates.append(exif.get_ifd(_EXIF_IFD).get(_DATETIME_ORIGINAL))
    candidates.append(exif.get(_DATETIME))
    for value in candidates:
        if not value:
            continue
        try:
            return datetime.strptime(str(value).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
        except ValueError:
            continue
    return None
