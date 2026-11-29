"""Pydantic models shared by the detector, service layer, UI and REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clamp_confidence(value: float | int | str | None) -> float:
    """Accept 0-1, 0-100 or '87%' and return a float between 0 and 1."""
    if value is None:
        return 0.0
    if isinstance(value, str):
        value = value.strip().rstrip("%").strip() or 0
    number = float(value)
    if number > 1.0:
        number /= 100.0
    return max(0.0, min(1.0, number))


class Candidate(BaseModel):
    common_name: str
    scientific_name: str
    confidence: float = 0.0

    @field_validator("confidence", mode="before")
    @classmethod
    def _confidence(cls, value):
        return _clamp_confidence(value)


class SpeciesIdentification(BaseModel):
    """Structured answer from a detector.

    This model is also passed to Gemini as the response JSON schema, so it avoids
    numeric constraints that the schema converter does not support; validators
    clean the values instead.
    """

    is_animal: bool = True
    common_name: str = "Unknown"
    scientific_name: str = "Unknown"
    confidence: float = 0.0
    taxonomic_class: str = "Unknown"
    individual_count: int = 1
    description: str = ""
    habitat: str = ""
    diet: str = ""
    distinguishing_features: list[str] = Field(default_factory=list)
    threats: list[str] = Field(default_factory=list)
    estimated_iucn_status: str = ""
    alternatives: list[Candidate] = Field(default_factory=list)

    @field_validator("confidence", mode="before")
    @classmethod
    def _confidence(cls, value):
        return _clamp_confidence(value)

    @field_validator("individual_count", mode="before")
    @classmethod
    def _count(cls, value):
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return 1

    @property
    def is_known(self) -> bool:
        return self.is_animal and self.scientific_name.strip().lower() not in {"", "unknown"}


MatchType = Literal["exact", "binomial", "fuzzy", "ai_estimate", "none"]


class ConservationInfo(BaseModel):
    status: str = "Not Evaluated"
    status_code: str = "NE"
    population: int | None = None
    match_type: MatchType = "none"
    matched_scientific_name: str | None = None
    matched_common_name: str | None = None
    match_score: float = 0.0

    @property
    def is_official(self) -> bool:
        return self.match_type in {"exact", "binomial", "fuzzy"}


class SightingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    observed_at: datetime
    common_name: str
    scientific_name: str
    taxonomic_class: str
    confidence: float
    individual_count: int
    status: str
    status_code: str
    population: int | None
    match_type: str
    latitude: float | None
    longitude: float | None
    location_source: str
    observer: str | None
    notes: str | None
    image_path: str | None
    image_sha256: str
    duplicate_of_id: int | None
    verified: bool
    detector: str
    details: dict


class SightingUpdate(BaseModel):
    common_name: str | None = None
    scientific_name: str | None = None
    notes: str | None = None
    observer: str | None = None
    verified: bool | None = None
    latitude: float | None = None
    longitude: float | None = None
    individual_count: int | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sighting_id: int
    created_at: datetime
    level: str
    message: str
    acknowledged: bool
    delivered: bool


class IdentificationResult(BaseModel):
    """Everything the pipeline produced for one image."""

    identification: SpeciesIdentification
    conservation: ConservationInfo
    sighting: SightingOut | None = None
    alert: AlertOut | None = None
    from_cache: bool = False
    detector: str
    latitude: float | None = None
    longitude: float | None = None
    location_source: str = "none"
    observed_at: datetime
    duplicate_of_id: int | None = None
    warnings: list[str] = Field(default_factory=list)
