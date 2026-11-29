"""Identification backends."""

from __future__ import annotations

from ecotracker.config import Settings
from ecotracker.conservation import IUCNRegistry
from ecotracker.detection.base import DetectionContext, DetectionError, Detector
from ecotracker.detection.demo import DEMO_NOTE, DemoDetector
from ecotracker.detection.gemini import GeminiDetector, parse_identification_text

__all__ = [
    "DEMO_NOTE",
    "DemoDetector",
    "DetectionContext",
    "DetectionError",
    "Detector",
    "GeminiDetector",
    "build_detector",
    "parse_identification_text",
]


def build_detector(settings: Settings, registry: IUCNRegistry,
                   api_key: str | None = None) -> Detector:
    """Create the detector chosen by settings. An explicit api_key overrides the env key."""
    key = api_key or settings.gemini_api_key
    mode = settings.detector
    if mode == "auto":
        mode = "gemini" if key else "demo"
    if mode == "gemini":
        if not key:
            raise ValueError("ECOTRACKER_DETECTOR is 'gemini' but no Gemini API key is set.")
        return GeminiDetector(api_key=key, model=settings.gemini_model)
    if mode == "demo":
        return DemoDetector(registry)
    raise ValueError(f"Unknown detector '{settings.detector}'. Use auto, gemini or demo.")
