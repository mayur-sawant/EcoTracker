from __future__ import annotations

import io
import random
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from ecotracker.config import PROJECT_ROOT, load_settings
from ecotracker.conservation import IUCNRegistry
from ecotracker.pipeline import EcoTrackerService
from ecotracker.schemas import SpeciesIdentification

IUCN_CSV = PROJECT_ROOT / "data" / "iucn_red_list.csv"


def make_image(color=(30, 120, 60), size=(320, 240), gps=None, fmt="JPEG",
               pattern: int = 0) -> bytes:
    """Build an in-memory image.

    A non-zero `pattern` seeds a set of large coloured blocks. Blocks scale with the
    image size, so a resized copy keeps the same structure, like a real photo would.
    """
    image = Image.new("RGB", size, color)
    if pattern:
        rng = random.Random(pattern)
        draw = ImageDraw.Draw(image)
        width, height = size
        for _ in range(10):
            x0, y0 = rng.random() * width * 0.8, rng.random() * height * 0.8
            x1 = x0 + (0.1 + rng.random() * 0.3) * width
            y1 = y0 + (0.1 + rng.random() * 0.3) * height
            draw.rectangle([x0, y0, x1, y1], fill=tuple(rng.randrange(256) for _ in range(3)))
    buffer = io.BytesIO()
    kwargs = {}
    if gps is not None:
        exif = Image.Exif()
        lat, lon = gps
        exif[0x8825] = {
            1: "N" if lat >= 0 else "S",
            2: _dms(abs(lat)),
            3: "E" if lon >= 0 else "W",
            4: _dms(abs(lon)),
        }
        kwargs["exif"] = exif.tobytes()
    image.save(buffer, format=fmt, **kwargs)
    return buffer.getvalue()


def _dms(value: float) -> tuple[float, float, float]:
    degrees = int(value)
    minutes_full = (value - degrees) * 60
    minutes = int(minutes_full)
    seconds = round((minutes_full - minutes) * 60, 4)
    return (float(degrees), float(minutes), seconds)


class FixedDetector:
    """Detector that always returns the given identification and counts calls."""

    def __init__(self, identification: SpeciesIdentification, name: str = "fixed"):
        self.identification = identification
        self._name = name
        self.calls = 0
        self.last_context = None

    @property
    def name(self) -> str:
        return self._name

    def identify(self, image_bytes, mime_type, context=None):
        self.calls += 1
        self.last_context = context
        return self.identification


@pytest.fixture(scope="session")
def registry() -> IUCNRegistry:
    return IUCNRegistry(IUCN_CSV)


@pytest.fixture
def settings(tmp_path: Path):
    loaded = load_settings(storage_dir=tmp_path / "storage", detector="demo",
                           database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    # Ignore any real key, webhook or token in the developer's environment.
    return loaded.model_copy(update={"gemini_api_key": None, "alert_webhook_url": None,
                                     "api_token": None, "alert_min_status": "VU"})


@pytest.fixture
def tiger() -> SpeciesIdentification:
    return SpeciesIdentification(
        common_name="Bengal Tiger", scientific_name="Panthera tigris tigris", confidence=0.93,
        taxonomic_class="Mammalia", individual_count=2, estimated_iucn_status="Endangered",
    )


@pytest.fixture
def make_service(settings, registry):
    def factory(detector=None, **overrides) -> EcoTrackerService:
        local = settings.model_copy(update=overrides) if overrides else settings
        return EcoTrackerService.create(settings=local, registry=registry, detector=detector)

    return factory
