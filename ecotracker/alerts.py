"""Alert policy for threatened species and webhook delivery."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from ecotracker.iucn import CATEGORIES, normalize_status

logger = logging.getLogger(__name__)

_LEVEL_BY_CODE = {"EX": "critical", "EW": "critical", "CR": "critical", "EN": "high",
                  "VU": "medium", "NT": "low"}
LEVEL_ICONS = {"critical": "🚨", "high": "🔴", "medium": "🟠", "low": "🟡"}


@dataclass(frozen=True)
class AlertDecision:
    level: str
    message: str


class AlertPolicy:
    """Raise an alert when a sighting's status is at or above a minimum category."""

    def __init__(self, min_status: str = "VU"):
        self.min_category = normalize_status(min_status)
        if self.min_category.severity < 0:
            raise ValueError(f"Alert threshold must be an assessed category, got {min_status!r}.")

    def evaluate(self, status_code: str, common_name: str, scientific_name: str,
                 individual_count: int = 1, is_estimate: bool = False,
                 location: str | None = None) -> AlertDecision | None:
        category = CATEGORIES.get(status_code)
        if category is None or category.severity < self.min_category.severity:
            return None
        level = _LEVEL_BY_CODE.get(category.code, "low")
        count = f"{individual_count} x " if individual_count > 1 else ""
        message = f"{count}{common_name} ({scientific_name}) sighted: {category.label}"
        if is_estimate:
            message += " (AI-estimated status, not in local IUCN dataset)"
        if location:
            message += f" at {location}"
        return AlertDecision(level=level, message=message + ".")


class WebhookNotifier:
    """POST alerts to a Slack- or Discord-compatible incoming webhook."""

    def __init__(self, url: str | None, timeout: float = 5.0):
        self.url = url
        self.timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self.url)

    def send(self, level: str, message: str, extra: dict | None = None) -> bool:
        if not self.url:
            return False
        text = f"{LEVEL_ICONS.get(level, '')} EcoTracker {level.upper()} alert: {message}"
        payload = {"text": text, "content": text, "level": level, **(extra or {})}
        try:
            response = httpx.post(self.url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            return True
        except httpx.HTTPError as error:
            logger.warning("Webhook delivery failed: %s", error)
            return False
