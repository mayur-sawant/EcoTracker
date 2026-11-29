"""Application settings loaded from environment variables and an optional .env file."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    return float(raw) if raw is not None else default


class Settings(BaseModel):
    """Runtime configuration. Every field can be overridden with an environment variable."""

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    detector: str = Field(default="auto", description="auto, gemini or demo")

    storage_dir: Path = PROJECT_ROOT / "storage"
    iucn_csv: Path = PROJECT_ROOT / "data" / "iucn_red_list.csv"
    database_url: str | None = None

    alert_min_status: str = "VU"
    alert_webhook_url: str | None = None

    fuzzy_match_cutoff: float = 0.85
    duplicate_hash_distance: int = 6
    max_image_mb: float = 15.0

    api_token: str | None = None

    @property
    def images_dir(self) -> Path:
        return self.storage_dir / "images"

    @property
    def logs_dir(self) -> Path:
        return self.storage_dir / "logs"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "ecotracker.log"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.storage_dir / 'ecotracker.db').as_posix()}"

    @property
    def resolved_detector(self) -> str:
        """The detector actually used: 'auto' picks Gemini when a key exists, else demo."""
        if self.detector == "auto":
            return "gemini" if self.gemini_api_key else "demo"
        return self.detector

    def ensure_dirs(self) -> None:
        for directory in (self.storage_dir, self.images_dir, self.logs_dir):
            directory.mkdir(parents=True, exist_ok=True)


def load_settings(**overrides) -> Settings:
    """Build settings from the environment, with keyword overrides taking priority."""
    values = {
        "gemini_api_key": _env("GEMINI_API_KEY") or _env("GOOGLE_API_KEY"),
        "gemini_model": _env("ECOTRACKER_GEMINI_MODEL", "gemini-2.5-flash"),
        "detector": (_env("ECOTRACKER_DETECTOR", "auto") or "auto").lower(),
        "storage_dir": Path(_env("ECOTRACKER_STORAGE_DIR", str(PROJECT_ROOT / "storage"))),
        "iucn_csv": Path(
            _env("ECOTRACKER_IUCN_CSV", str(PROJECT_ROOT / "data" / "iucn_red_list.csv"))
        ),
        "database_url": _env("DATABASE_URL"),
        "alert_min_status": (_env("ECOTRACKER_ALERT_MIN_STATUS", "VU") or "VU").upper(),
        "alert_webhook_url": _env("ECOTRACKER_ALERT_WEBHOOK_URL"),
        "fuzzy_match_cutoff": _env_float("ECOTRACKER_FUZZY_CUTOFF", 0.85),
        "duplicate_hash_distance": int(_env_float("ECOTRACKER_DUPLICATE_DISTANCE", 6)),
        "max_image_mb": _env_float("ECOTRACKER_MAX_IMAGE_MB", 15.0),
        "api_token": _env("ECOTRACKER_API_TOKEN"),
    }
    values.update({key: value for key, value in overrides.items() if value is not None})
    settings = Settings(**values)
    settings.ensure_dirs()
    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
