"""Offline demo detector.

It does not look at image content. It picks a species from the IUCN dataset
deterministically from the image bytes, so the whole application can be explored,
demonstrated and tested without an API key. Results are clearly labelled.
"""

from __future__ import annotations

import hashlib

from ecotracker.conservation import IUCNRegistry
from ecotracker.detection.base import DetectionContext
from ecotracker.schemas import Candidate, SpeciesIdentification

DEMO_NOTE = "Demo mode: this result is simulated and not based on the image content."


class DemoDetector:
    def __init__(self, registry: IUCNRegistry):
        self._rows = registry.dataframe.to_dict("records")
        if not self._rows:
            raise ValueError("The demo detector needs a non-empty IUCN dataset.")

    @property
    def name(self) -> str:
        return "demo"

    def identify(self, image_bytes: bytes, mime_type: str,
                 context: DetectionContext | None = None) -> SpeciesIdentification:
        digest = hashlib.sha256(image_bytes).digest()
        count = len(self._rows)
        primary = self._rows[int.from_bytes(digest[:4], "big") % count]
        others = [self._rows[int.from_bytes(digest[i:i + 4], "big") % count] for i in (4, 8)]
        confidence = 0.55 + (digest[12] / 255) * 0.4
        return SpeciesIdentification(
            is_animal=True,
            common_name=primary["Common_Name"],
            scientific_name=primary["Scientific_Name"],
            confidence=round(confidence, 2),
            taxonomic_class=primary.get("Taxonomic_Class", "Unknown"),
            individual_count=1 + digest[13] % 3,
            description=DEMO_NOTE,
            estimated_iucn_status=primary["Conservation_Status"],
            alternatives=[
                Candidate(
                    common_name=row["Common_Name"],
                    scientific_name=row["Scientific_Name"],
                    confidence=round(confidence * 0.3, 2),
                )
                for row in others
                if row["Scientific_Name"] != primary["Scientific_Name"]
            ],
        )
