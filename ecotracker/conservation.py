"""IUCN Red List registry with multi-strategy species matching."""

from __future__ import annotations

import difflib
import logging
from pathlib import Path

import pandas as pd

from ecotracker.iucn import CATEGORIES, normalize_status
from ecotracker.schemas import ConservationInfo

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {"Scientific_Name", "Common_Name", "Conservation_Status", "Global_Population"}


def _clean(text: str | None) -> str:
    return " ".join((text or "").lower().replace("_", " ").split())


def _binomial(scientific_name: str) -> str:
    """'Panthera tigris tigris' becomes 'panthera tigris'."""
    return " ".join(_clean(scientific_name).split()[:2])


class IUCNRegistry:
    """In-memory index over the IUCN CSV.

    Lookup order, from strictest to loosest:
    1. exact scientific name
    2. exact common name
    3. binomial: a subspecies name resolves to its species row
    4. fuzzy match on scientific or common names
    5. the detector's own status estimate, clearly labelled as an estimate
    """

    def __init__(self, csv_path: Path, fuzzy_cutoff: float = 0.85):
        self.csv_path = Path(csv_path)
        if not self.csv_path.exists():
            raise FileNotFoundError(f"IUCN dataset not found: {self.csv_path}")
        self.fuzzy_cutoff = fuzzy_cutoff

        frame = pd.read_csv(self.csv_path)
        missing = REQUIRED_COLUMNS - set(frame.columns)
        if missing:
            raise ValueError(f"IUCN dataset is missing columns: {sorted(missing)}")
        if "Taxonomic_Class" not in frame.columns:
            frame["Taxonomic_Class"] = "Unknown"

        frame["Status_Code"] = [normalize_status(s).code for s in frame["Conservation_Status"]]
        frame["Population"] = pd.to_numeric(frame["Global_Population"], errors="coerce").astype(
            "Int64"
        )
        self._frame = frame.reset_index(drop=True)

        self._by_scientific: dict[str, int] = {}
        self._by_common: dict[str, int] = {}
        for index, row in self._frame.iterrows():
            self._by_scientific.setdefault(_clean(row["Scientific_Name"]), index)
            self._by_common.setdefault(_clean(row["Common_Name"]), index)
        logger.info("Loaded %d IUCN records from %s", len(self._frame), self.csv_path.name)

    @property
    def dataframe(self) -> pd.DataFrame:
        return self._frame.copy()

    def __len__(self) -> int:
        return len(self._frame)

    def _info(self, index: int, match_type: str, score: float) -> ConservationInfo:
        row = self._frame.iloc[index]
        category = CATEGORIES[row["Status_Code"]]
        population = row["Population"]
        return ConservationInfo(
            status=category.label,
            status_code=category.code,
            population=None if pd.isna(population) else int(population),
            match_type=match_type,
            matched_scientific_name=row["Scientific_Name"],
            matched_common_name=row["Common_Name"],
            match_score=round(score, 3),
        )

    def taxonomic_class(self, scientific_name: str) -> str | None:
        index = self._by_scientific.get(_clean(scientific_name))
        return None if index is None else str(self._frame.iloc[index]["Taxonomic_Class"])

    def _fuzzy_scientific(self, query: str) -> tuple[int, float] | None:
        """Tolerate spelling slips in the species epithet, but never change genus.

        Different species in one genus often have similar names (Phoenicopterus
        roseus and Phoenicopterus ruber), so the epithet must be a close match too.
        """
        parts = query.split()
        if len(parts) < 2:
            return None
        genus, epithet = parts[0], parts[1]
        best: tuple[int, float] | None = None
        for name, index in self._by_scientific.items():
            name_parts = name.split()
            if len(name_parts) < 2 or name_parts[0] != genus:
                continue
            epithet_score = difflib.SequenceMatcher(None, epithet, name_parts[1]).ratio()
            if epithet_score < 0.8:
                continue
            score = difflib.SequenceMatcher(None, " ".join(parts[:2]), name).ratio()
            if score >= self.fuzzy_cutoff and (best is None or score > best[1]):
                best = (index, score)
        return best

    def _fuzzy_common(self, query: str) -> tuple[int, float] | None:
        if not query:
            return None
        cutoff = max(self.fuzzy_cutoff, 0.9)
        matches = difflib.get_close_matches(query, self._by_common.keys(), n=1, cutoff=cutoff)
        if not matches:
            return None
        return self._by_common[matches[0]], difflib.SequenceMatcher(None, query, matches[0]).ratio()

    def lookup(
        self,
        scientific_name: str | None = None,
        common_name: str | None = None,
        estimated_status: str | None = None,
    ) -> ConservationInfo:
        scientific = _clean(scientific_name)
        common = _clean(common_name)
        if scientific == "unknown":
            scientific = ""
        if common == "unknown":
            common = ""

        if scientific in self._by_scientific:
            return self._info(self._by_scientific[scientific], "exact", 1.0)
        if common in self._by_common:
            return self._info(self._by_common[common], "exact", 1.0)

        if scientific and len(scientific.split()) > 2:
            species = _binomial(scientific)
            if species in self._by_scientific:
                return self._info(self._by_scientific[species], "binomial", 0.95)

        candidates = [
            hit
            for hit in (
                self._fuzzy_scientific(scientific),
                self._fuzzy_common(common),
            )
            if hit is not None
        ]
        if candidates:
            index, score = max(candidates, key=lambda hit: hit[1])
            return self._info(index, "fuzzy", score)

        estimate = normalize_status(estimated_status)
        if estimate.code != "NE":
            return ConservationInfo(
                status=estimate.label,
                status_code=estimate.code,
                match_type="ai_estimate",
            )
        return ConservationInfo()

    def search(
        self,
        query: str = "",
        status_codes: list[str] | None = None,
        classes: list[str] | None = None,
    ) -> pd.DataFrame:
        frame = self._frame
        if query:
            needle = query.strip().lower()
            mask = frame["Scientific_Name"].str.lower().str.contains(needle, regex=False) | frame[
                "Common_Name"
            ].str.lower().str.contains(needle, regex=False)
            frame = frame[mask]
        if status_codes:
            frame = frame[frame["Status_Code"].isin(status_codes)]
        if classes:
            frame = frame[frame["Taxonomic_Class"].isin(classes)]
        return frame.copy()
