"""Render every Streamlit page against a seeded demo database."""

from datetime import datetime, timedelta

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from ecotracker.config import PROJECT_ROOT, get_settings
from ecotracker.pipeline import EcoTrackerService
from tests.conftest import make_image

APP_SCRIPT = PROJECT_ROOT / "streamlit_app.py"
PAGES = ["identify", "batch", "sightings", "alerts", "dashboard", "explorer", "system"]


@pytest.fixture(scope="module")
def seeded_env(tmp_path_factory):
    storage = tmp_path_factory.mktemp("ui_storage")
    patch = pytest.MonkeyPatch()
    for key, value in {"ECOTRACKER_STORAGE_DIR": str(storage), "ECOTRACKER_DETECTOR": "demo",
                       "GEMINI_API_KEY": "", "GOOGLE_API_KEY": "", "DATABASE_URL": "",
                       "ECOTRACKER_ALERT_WEBHOOK_URL": ""}.items():
        patch.setenv(key, value)
    get_settings.cache_clear()
    st.cache_resource.clear()

    service = EcoTrackerService.create(settings=get_settings())
    for index in range(12):
        service.identify(make_image(pattern=index + 1), latitude=10 + index, longitude=70 + index,
                         observed_at=datetime(2026, 9, 1) + timedelta(days=index * 5))
    yield service

    patch.undo()
    get_settings.cache_clear()
    st.cache_resource.clear()


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_errors(seeded_env, page):
    app = AppTest.from_file(str(APP_SCRIPT), default_timeout=60)
    app.run()
    if page != "identify":
        app.switch_page(f"app/pages/{page}.py").run()
    assert not app.exception, [e.message for e in app.exception]
    assert not app.error, [e.value for e in app.error]


def test_acknowledge_all_alerts(seeded_env):
    app = AppTest.from_file(str(APP_SCRIPT), default_timeout=60)
    app.run()
    app.switch_page("app/pages/alerts.py").run()
    if seeded_env.open_alert_count():
        app.button[0].click().run()
    assert seeded_env.open_alert_count() == 0
    assert not app.exception
