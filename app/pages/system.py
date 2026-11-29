"""Configuration overview and log viewer."""

from __future__ import annotations

import streamlit as st

from app.ui import get_service, hero
from ecotracker import __version__
from ecotracker.logging_setup import read_log_tail

service = get_service()
settings = service.settings
hero("⚙️ Settings & logs", "Current configuration and recent activity.")

st.subheader("Configuration")
st.caption("Change these with environment variables or a .env file, then restart the app.")
config = {
    "Version": __version__,
    "Detector": service.detector.name,
    "Gemini model": settings.gemini_model,
    "Database": settings.resolved_database_url,
    "Storage folder": str(settings.storage_dir),
    "IUCN dataset": f"{settings.iucn_csv.name} ({len(service.registry)} species)",
    "Alert threshold": service.policy.min_category.label,
    "Webhook alerts": "enabled" if service.notifier.enabled else "disabled",
    "Fuzzy match cutoff": settings.fuzzy_match_cutoff,
    "Duplicate distance": f"{settings.duplicate_hash_distance} bits",
    "Max image size": f"{settings.max_image_mb:g} MB",
    "REST API token": "set" if settings.api_token else "not set",
}
st.table({"Setting": list(config), "Value": [str(v) for v in config.values()]})

st.subheader("Logs")
c1, c2, c3 = st.columns([1, 2, 1])
level = c1.selectbox("Minimum level", ["ALL", "INFO", "WARNING", "ERROR"])
needle = c2.text_input("Filter text")
lines = c3.number_input("Lines", 50, 5000, 300, step=50)

entries = read_log_tail(settings.log_file, int(lines))
rank = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3, "CRITICAL": 4}
minimum = rank.get(level, 0)


def _level(line: str) -> int:
    parts = line.split("|")
    return rank.get(parts[1].strip(), 1) if len(parts) > 2 else 1


filtered = [line for line in entries
            if (level == "ALL" or _level(line) >= minimum)
            and (not needle or needle.lower() in line.lower())]
st.code("\n".join(reversed(filtered)) or "No log entries yet.", language=None, height=420)
if settings.log_file.exists():
    st.download_button("⬇️ Download full log", settings.log_file.read_bytes(),
                       "ecotracker.log", "text/plain")
