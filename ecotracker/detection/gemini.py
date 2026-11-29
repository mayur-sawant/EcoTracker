"""Google Gemini detector using structured JSON output."""

from __future__ import annotations

import json
import logging
import re
import time

from pydantic import BaseModel, ValidationError

from ecotracker.detection.base import DetectionContext, DetectionError
from ecotracker.schemas import SpeciesIdentification

logger = logging.getLogger(__name__)

PROMPT = """You are an expert field biologist and wildlife identification assistant.

Identify the single most prominent wild or domestic animal (mammal, bird, reptile,
amphibian, fish or invertebrate) in the image, as precisely as the evidence allows,
down to species or subspecies when the image supports it.

Rules:
- confidence is your probability (0.0 to 1.0) that common_name and scientific_name are correct.
- Use accepted binomial scientific names, e.g. "Panthera tigris".
- taxonomic_class is the Linnaean class, e.g. Mammalia, Aves, Reptilia, Amphibia.
- individual_count is how many individuals of that species are visible.
- alternatives lists up to 3 other plausible species with their own confidence.
- estimated_iucn_status is your best knowledge of the IUCN Red List category,
  written as the full label, e.g. "Endangered" or "Least Concern".
- Keep description, habitat and diet to one or two sentences each.
- distinguishing_features lists the visible traits that support the identification.
- threats lists the main threats to the species in the wild.
- If there is no identifiable animal, set is_animal to false, names to "Unknown",
  confidence to 0 and leave the lists empty.
"""


class _Candidate(BaseModel):
    common_name: str
    scientific_name: str
    confidence: float


class _GeminiSchema(BaseModel):
    """Response schema sent to Gemini. Every field is required and has no default,
    because the Gemini schema format does not accept default values."""

    is_animal: bool
    common_name: str
    scientific_name: str
    confidence: float
    taxonomic_class: str
    individual_count: int
    description: str
    habitat: str
    diet: str
    distinguishing_features: list[str]
    threats: list[str]
    estimated_iucn_status: str
    alternatives: list[_Candidate]


_RETRYABLE_CODES = {408, 429, 500, 502, 503, 504}
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_identification_text(text: str) -> SpeciesIdentification:
    """Parse a model reply that is JSON, fenced JSON, or legacy 'Key: value' lines."""
    cleaned = _FENCE.sub("", (text or "").strip()).strip()
    if cleaned.startswith("{"):
        try:
            return SpeciesIdentification.model_validate(json.loads(cleaned))
        except (json.JSONDecodeError, ValidationError) as error:
            raise DetectionError(f"Model returned malformed JSON: {error}") from error

    fields: dict[str, str] = {}
    for line in cleaned.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip().lower().replace(" ", "_")] = value.strip()
    if "common_name" not in fields and "scientific_name" not in fields:
        raise DetectionError("Model reply did not contain an identification.")
    common = fields.get("common_name", "Unknown")
    return SpeciesIdentification(
        is_animal=common.lower() != "unknown",
        common_name=common,
        scientific_name=fields.get("scientific_name", "Unknown"),
        confidence=fields.get("confidence", 0),
    )


class GeminiDetector:
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash", max_retries: int = 2,
                 client=None):
        if not api_key and client is None:
            raise ValueError("A Gemini API key is required for the Gemini detector.")
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client
        self._model = model
        self._max_retries = max_retries

    @property
    def name(self) -> str:
        return f"gemini:{self._model}"

    def _config(self):
        from google.genai import types

        return types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_GeminiSchema,
            temperature=0.2,
        )

    def identify(self, image_bytes: bytes, mime_type: str,
                 context: DetectionContext | None = None) -> SpeciesIdentification:
        from google.genai import errors, types

        prompt = PROMPT
        if context is not None and context.describe():
            prompt += "\nContext: " + context.describe()
        contents = [types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt]

        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=contents, config=self._config()
                )
                return self._to_identification(response)
            except errors.APIError as error:
                last_error = error
                code = getattr(error, "code", None)
                if code not in _RETRYABLE_CODES or attempt == self._max_retries:
                    break
                delay = 2**attempt
                logger.warning("Gemini error %s, retrying in %ss", code, delay)
                time.sleep(delay)
            except DetectionError:
                raise
            except Exception as error:  # network failures and SDK surprises
                last_error = error
                break
        raise DetectionError(f"Gemini request failed: {last_error}") from last_error

    @staticmethod
    def _to_identification(response) -> SpeciesIdentification:
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, BaseModel):
            return SpeciesIdentification.model_validate(parsed.model_dump())
        text = getattr(response, "text", None)
        if not text:
            raise DetectionError("Gemini returned an empty response (it may have been blocked).")
        return parse_identification_text(text)
