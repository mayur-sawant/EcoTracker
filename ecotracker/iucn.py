"""IUCN Red List categories, their severity order and display metadata."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IUCNCategory:
    code: str
    label: str
    severity: int  # higher means more threatened; -1 for unassessed categories
    color: str
    threatened: bool


CATEGORIES: dict[str, IUCNCategory] = {
    "EX": IUCNCategory("EX", "Extinct", 6, "#000000", True),
    "EW": IUCNCategory("EW", "Extinct in the Wild", 5, "#542344", True),
    "CR": IUCNCategory("CR", "Critically Endangered", 4, "#d81e05", True),
    "EN": IUCNCategory("EN", "Endangered", 3, "#fc7f3f", True),
    "VU": IUCNCategory("VU", "Vulnerable", 2, "#f9e814", True),
    "NT": IUCNCategory("NT", "Near Threatened", 1, "#cce226", False),
    "LC": IUCNCategory("LC", "Least Concern", 0, "#60c659", False),
    "DD": IUCNCategory("DD", "Data Deficient", -1, "#d1d1c6", False),
    "NE": IUCNCategory("NE", "Not Evaluated", -1, "#9ca3af", False),
}

_BY_LABEL = {category.label.lower(): category for category in CATEGORIES.values()}


def normalize_status(value: str | None) -> IUCNCategory:
    """Map a code ("EN"), label ("Endangered") or loose text to a category."""
    if not value:
        return CATEGORIES["NE"]
    text = value.strip()
    if text.upper() in CATEGORIES:
        return CATEGORIES[text.upper()]
    lowered = text.lower()
    if lowered in _BY_LABEL:
        return _BY_LABEL[lowered]
    # Check longer labels first so "Critically Endangered" wins over "Endangered".
    for label in sorted(_BY_LABEL, key=len, reverse=True):
        if label in lowered:
            return _BY_LABEL[label]
    return CATEGORIES["NE"]


def ordered_codes() -> list[str]:
    """Category codes from least to most threatened, unassessed first."""
    return sorted(CATEGORIES, key=lambda code: CATEGORIES[code].severity)
