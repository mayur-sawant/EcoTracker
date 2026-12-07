"""EcoTracker web app.  Run with:  streamlit run streamlit_app.py"""

from __future__ import annotations

import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from app.ui import get_service, inject_css
from ecotracker import __version__
from ecotracker.config import get_settings

try:
    database_url = st.secrets.get("DATABASE_URL")
except StreamlitSecretNotFoundError:
    database_url = None
if database_url:
    os.environ["DATABASE_URL"] = str(database_url)

st.set_page_config(page_title="EcoTracker", page_icon="🌿", layout="wide")
inject_css()

settings = get_settings()

with st.sidebar:
    st.markdown(f"### 🌿 EcoTracker `v{__version__}`")
    st.caption("Made By https://www.github.com/mayur-sawant")
    
    

    if settings.gemini_api_key:
        st.success("Gemini key loaded from environment.", icon="🔑")
    st.text_input(
        "Gemini API key (optional)",
        type="password",
        key="gemini_api_key",
        help="Overrides the key in .env for this browser session. "
             "Without any key, EcoTracker runs in demo mode.",
    )

try:
    service = get_service()
except Exception as error:  # bad key format, unreadable dataset, database problems
    st.error(f"EcoTracker could not start: {error}")
    st.stop()

with st.sidebar:
    if service.is_demo:
        st.info("**Demo mode.** Results are simulated. Add a Gemini API key for real "
                "identification.", icon="🧪")
    else:
        st.caption(f"Detector: `{service.detector.name}`")
    open_alerts = service.open_alert_count()
    if open_alerts:
        st.warning(f"{open_alerts} open conservation alert(s).", icon="🚨")

pages = {
    "Field": [
        st.Page("app/pages/identify.py", title="Identify species", icon="🔍", url_path="identify",
                default=True),
        st.Page("app/pages/batch.py", title="Batch upload", icon="🗂️", url_path="batch"),
    ],
    "Records": [
        st.Page("app/pages/sightings.py", title="Sightings", icon="📒", url_path="sightings"),
        st.Page("app/pages/alerts.py", title="Alerts", icon="🚨", url_path="alerts"),
    ],
    "Insights": [
        st.Page("app/pages/dashboard.py", title="Dashboard", icon="📊", url_path="dashboard"),
        st.Page("app/pages/explorer.py", title="Species explorer", icon="🌍", url_path="explorer"),
    ],
    "System": [
        st.Page("app/pages/system.py", title="Settings & logs", icon="⚙️", url_path="settings"),
    ],
}

st.navigation(pages).run()
