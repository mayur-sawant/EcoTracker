"""Biodiversity indices and aggregate statistics over sightings."""

from __future__ import annotations

import math

import pandas as pd

from ecotracker.iucn import CATEGORIES


def species_abundance(frame: pd.DataFrame) -> pd.Series:
    """Individuals counted per species, largest first."""
    if frame.empty:
        return pd.Series(dtype="int64")
    counts = frame.groupby("scientific_name")["individual_count"].sum()
    return counts[counts > 0].sort_values(ascending=False)


def shannon_index(abundance: pd.Series) -> float:
    """Shannon-Wiener diversity H' = -Σ p·ln(p)."""
    total = float(abundance.sum())
    if total <= 0:
        return 0.0
    return -sum((n / total) * math.log(n / total) for n in abundance if n > 0)


def simpson_index(abundance: pd.Series) -> float:
    """Gini-Simpson diversity 1 - Σ p²: the chance two random individuals differ in species."""
    total = float(abundance.sum())
    if total <= 0:
        return 0.0
    return 1.0 - sum((n / total) ** 2 for n in abundance)


def pielou_evenness(abundance: pd.Series) -> float:
    """J = H' / ln(S): 1 means individuals are spread evenly across species."""
    richness = int((abundance > 0).sum())
    if richness <= 1:
        return 0.0
    return shannon_index(abundance) / math.log(richness)


def summarize(frame: pd.DataFrame) -> dict:
    """Headline numbers for the dashboard and the /stats endpoint."""
    if frame.empty:
        return {
            "total_sightings": 0, "total_individuals": 0, "species_richness": 0,
            "threatened_sightings": 0, "threatened_share": 0.0, "verified_share": 0.0,
            "shannon_index": 0.0, "simpson_index": 0.0, "pielou_evenness": 0.0,
            "mean_confidence": 0.0, "first_sighting": None, "last_sighting": None,
        }
    abundance = species_abundance(frame)
    threatened_codes = {code for code, c in CATEGORIES.items() if c.threatened}
    threatened = int(frame["status_code"].isin(threatened_codes).sum())
    return {
        "total_sightings": int(len(frame)),
        "total_individuals": int(frame["individual_count"].sum()),
        "species_richness": int(frame["scientific_name"].nunique()),
        "threatened_sightings": threatened,
        "threatened_share": round(threatened / len(frame), 4),
        "verified_share": round(float(frame["verified"].mean()), 4),
        "shannon_index": round(shannon_index(abundance), 4),
        "simpson_index": round(simpson_index(abundance), 4),
        "pielou_evenness": round(pielou_evenness(abundance), 4),
        "mean_confidence": round(float(frame["confidence"].mean()), 4),
        "first_sighting": frame["observed_at"].min().isoformat(),
        "last_sighting": frame["observed_at"].max().isoformat(),
    }


def status_distribution(frame: pd.DataFrame) -> pd.DataFrame:
    """Sightings per IUCN category, ordered from most to least threatened."""
    rows = []
    for code, category in sorted(CATEGORIES.items(), key=lambda item: -item[1].severity):
        count = int((frame["status_code"] == code).sum()) if not frame.empty else 0
        if count:
            rows.append({"code": code, "status": category.label, "sightings": count,
                         "color": category.color})
    return pd.DataFrame(rows, columns=["code", "status", "sightings", "color"])


def timeline(frame: pd.DataFrame, freq: str = "D") -> pd.DataFrame:
    """Sighting counts per period, split by threatened or not."""
    if frame.empty:
        return pd.DataFrame(columns=["period", "group", "sightings"])
    threatened_codes = {code for code, c in CATEGORIES.items() if c.threatened}
    data = frame.assign(
        period=frame["observed_at"].dt.to_period(freq).dt.start_time,
        group=frame["status_code"].map(
            lambda code: "Threatened" if code in threatened_codes else "Other"
        ),
    )
    return data.groupby(["period", "group"]).size().reset_index(name="sightings")


def top_species(frame: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=["common_name", "scientific_name", "status_code",
                                     "sightings", "individuals"])
    grouped = (
        frame.groupby(["scientific_name"])
        .agg(common_name=("common_name", "first"), status_code=("status_code", "first"),
             sightings=("id", "count"), individuals=("individual_count", "sum"))
        .reset_index()
        .sort_values(["sightings", "individuals"], ascending=False)
        .head(limit)
    )
    return grouped[["common_name", "scientific_name", "status_code", "sightings", "individuals"]]


def class_breakdown(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=["taxonomic_class", "sightings"])
    return (frame.groupby("taxonomic_class").size().reset_index(name="sightings")
            .sort_values("sightings", ascending=False))
