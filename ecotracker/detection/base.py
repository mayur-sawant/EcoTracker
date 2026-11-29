"""Detector interface shared by every identification backend."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from ecotracker.schemas import SpeciesIdentification


class DetectionError(RuntimeError):
    """Raised when a detector cannot produce an identification."""


@dataclass(frozen=True)
class DetectionContext:
    """Optional hints that help the model disambiguate look-alike species."""

    latitude: float | None = None
    longitude: float | None = None
    observed_at: datetime | None = None

    def describe(self) -> str:
        hints = []
        if self.latitude is not None and self.longitude is not None:
            hints.append(
                f"The photo was taken near latitude {self.latitude:.4f}, "
                f"longitude {self.longitude:.4f}."
            )
        if self.observed_at is not None:
            hints.append(f"It was taken in {self.observed_at:%B %Y}.")
        return " ".join(hints)


@runtime_checkable
class Detector(Protocol):
    @property
    def name(self) -> str:
        """Stable identifier, used as part of the cache key."""
        ...

    def identify(
        self,
        image_bytes: bytes,
        mime_type: str,
        context: DetectionContext | None = None,
    ) -> SpeciesIdentification: ...
