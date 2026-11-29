"""Shared Streamlit helpers: cached service, styling and result rendering."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

from app import theme
from ecotracker.alerts import LEVEL_ICONS
from ecotracker.config import get_settings
from ecotracker.conservation import IUCNRegistry
from ecotracker.db import init_db, make_engine
from ecotracker.geo import format_coordinates
from ecotracker.iucn import CATEGORIES
from ecotracker.pipeline import EcoTrackerService
from ecotracker.schemas import IdentificationResult

CSS = """
<style>
.eco-hero{padding:28px 32px;border-radius:18px;margin-bottom:24px;color:#fff;
  background:linear-gradient(135deg,#064e3b,#166534 60%,#15803d)}
.eco-hero h1{font-size:2.3rem;margin:0 0 6px;color:#fff}
.eco-hero p{font-size:1.05rem;opacity:.92;margin:0}
.eco-card{padding:20px 24px;border-radius:14px;margin-bottom:16px;
  border:1px solid rgba(128,128,128,.28);background:rgba(128,128,128,.06)}
.eco-species{font-size:1.9rem;font-weight:800;line-height:1.2}
.eco-sci{font-size:1.05rem;font-style:italic;opacity:.75}
.eco-badge{display:inline-block;padding:3px 10px;border-radius:999px;font-weight:700;
  font-size:.8rem;margin-right:6px;vertical-align:middle}
.eco-chip{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.78rem;
  border:1px solid rgba(128,128,128,.4);margin:2px 4px 2px 0}
.eco-legend{display:flex;gap:16px;flex-wrap:wrap;font-size:.85rem;margin:4px 0 8px}
.eco-legend span{display:inline-flex;align-items:center;gap:6px}
.eco-legend i{width:10px;height:10px;border-radius:50%;display:inline-block}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="eco-hero"><h1>{html.escape(title)}</h1>'
                f"<p>{html.escape(subtitle)}</p></div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ service


@st.cache_resource(show_spinner=False)
def _engine():
    engine = make_engine(get_settings().resolved_database_url)
    init_db(engine)
    return engine


@st.cache_resource(show_spinner=False)
def get_registry() -> IUCNRegistry:
    settings = get_settings()
    return IUCNRegistry(settings.iucn_csv, settings.fuzzy_match_cutoff)


@st.cache_resource(show_spinner=False)
def _service(api_key: str | None) -> EcoTrackerService:
    return EcoTrackerService.create(settings=get_settings(), api_key=api_key, engine=_engine(),
                                    registry=get_registry())


def get_service() -> EcoTrackerService:
    """Service for the current session; a key typed in the sidebar beats the .env key."""
    return _service(st.session_state.get("gemini_api_key") or None)


# ------------------------------------------------------------------ widgets


def status_badge(code: str) -> str:
    category = CATEGORIES.get(code, CATEGORIES["NE"])
    background = theme.severity_color(category.code)
    # The ramp darkens with severity on light surfaces and brightens on dark ones.
    severe = category.severity >= 2
    on_dark_step = severe if theme.mode() == "light" else not severe
    color = "#ffffff" if on_dark_step else "#0b0b0b"
    return (f'<span class="eco-badge" style="background:{background};color:{color}">'
            f"{category.code} · {html.escape(category.label)}</span>")


def chips(items: list[str]) -> str:
    return "".join(f'<span class="eco-chip">{html.escape(item)}</span>' for item in items)


def map_legend(groups: list[str]) -> None:
    items = "".join(
        f'<span><i style="background:{theme.group_color(g)}"></i>{html.escape(g)}</span>'
        for g in groups
    )
    st.markdown(f'<div class="eco-legend">{items}</div>', unsafe_allow_html=True)


def threat_group(code: str) -> str:
    category = CATEGORIES.get(code, CATEGORIES["NE"])
    if category.threatened:
        return "Threatened"
    if code == "NT":
        return "Near Threatened"
    return "Least Concern / other"


def sightings_map(frame: pd.DataFrame, height: int = 420) -> None:
    located = frame.dropna(subset=["latitude", "longitude"])
    if located.empty:
        st.info("No sightings with coordinates yet.")
        return
    data = located.assign(
        group=located["status_code"].map(threat_group),
        when=located["observed_at"].dt.strftime("%Y-%m-%d %H:%M"),
    )
    data["color"] = data["group"].map(lambda g: theme.hex_to_rgb(theme.group_color(g)) + [220])
    groups = [g for g in ("Threatened", "Near Threatened", "Least Concern / other")
              if g in set(data["group"])]
    map_legend(groups)
    layer = pdk.Layer(
        "ScatterplotLayer", data=data[["latitude", "longitude", "color", "common_name",
                                       "scientific_name", "status_code", "when", "id"]],
        get_position="[longitude, latitude]", get_fill_color="color",
        get_line_color=[255, 255, 255], line_width_min_pixels=2, stroked=True,
        get_radius=4000, radius_min_pixels=5, radius_max_pixels=9, pickable=True,
    )
    view = pdk.ViewState(latitude=float(data["latitude"].mean()),
                         longitude=float(data["longitude"].mean()),
                         zoom=3 if len(data) > 1 else 8)
    st.pydeck_chart(
        pdk.Deck(layers=[layer], initial_view_state=view, map_style=None, tooltip={
            "html": "<b>#{id} {common_name}</b><br/><i>{scientific_name}</i><br/>"
                    "IUCN {status_code} · {when}"}),
        height=height,
    )


def render_result(result: IdentificationResult, image=None) -> None:
    """Full result view used by the Identify page."""
    ident, cons = result.identification, result.conservation

    for warning in result.warnings:
        st.warning(warning, icon="⚠️")

    if not ident.is_known:
        st.info("Try a clearer photo where the animal fills more of the frame.", icon="🔍")
        return

    left, right = st.columns([1, 2], gap="large")
    with left:
        if image is not None:
            st.image(image, width="stretch")
    with right:
        st.markdown(
            f'<div class="eco-card"><div class="eco-species">🐾 {html.escape(ident.common_name)}'
            f'</div><div class="eco-sci">{html.escape(ident.scientific_name)}</div>'
            f'<div style="margin-top:10px">{status_badge(cons.status_code)}'
            f'{chips([ident.taxonomic_class])}</div></div>',
            unsafe_allow_html=True,
        )
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("AI confidence", f"{ident.confidence:.0%}")
        m2.metric("IUCN status", cons.status_code,
                  help=f"{cons.status}. Match: {cons.match_type.replace('_', ' ')}.")
        m3.metric("Global population",
                  f"{cons.population:,}" if cons.population is not None else "Unknown")
        m4.metric("Individuals", ident.individual_count)

    category = CATEGORIES.get(cons.status_code, CATEGORIES["NE"])
    if category.severity >= 4:
        st.error(f"**Critical alert.** {ident.common_name} is {category.label}. "
                 "Report this sighting to local conservation authorities.", icon="🚨")
    elif category.severity == 3:
        st.error(f"**Alert.** {ident.common_name} is Endangered.", icon="🔴")
    elif category.severity == 2:
        st.warning(f"**Warning.** {ident.common_name} is Vulnerable.", icon="🟠")
    elif category.severity == 1:
        st.warning(f"**Notice.** {ident.common_name} is Near Threatened.", icon="🟡")
    elif category.code == "LC":
        st.success(f"{ident.common_name} is classified as Least Concern.", icon="✅")
    else:
        st.info("This species has no IUCN assessment in the local dataset.", icon="ℹ️")

    profile, alternatives, location, raw = st.tabs(
        ["Species profile", "Alternatives", "Location", "Raw data"])
    with profile:
        if ident.description:
            st.write(ident.description)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Habitat**")
            st.write(ident.habitat or "Not provided.")
            st.markdown("**Diet**")
            st.write(ident.diet or "Not provided.")
        with c2:
            st.markdown("**Identifying features**")
            st.markdown("\n".join(f"- {f}" for f in ident.distinguishing_features)
                        or "Not provided.")
            st.markdown("**Main threats**")
            st.markdown("\n".join(f"- {t}" for t in ident.threats) or "Not provided.")
    with alternatives:
        if ident.alternatives:
            st.dataframe(
                pd.DataFrame([a.model_dump() for a in ident.alternatives]),
                hide_index=True,
                column_config={
                    "common_name": "Common name",
                    "scientific_name": "Scientific name",
                    "confidence": st.column_config.ProgressColumn(
                        "Confidence", min_value=0.0, max_value=1.0, format="percent"),
                },
            )
        else:
            st.write("The model did not suggest alternatives.")
    with location:
        if result.latitude is not None:
            source = {"exif": "read from the photo's GPS data", "manual": "entered manually"}
            st.write(f"📍 {format_coordinates(result.latitude, result.longitude)} "
                     f"({source.get(result.location_source, result.location_source)})")
            st.map(pd.DataFrame({"lat": [result.latitude], "lon": [result.longitude]}),
                   zoom=8, height=320)
        else:
            st.write("No location recorded for this sighting.")
        st.caption(f"Observed at {result.observed_at:%Y-%m-%d %H:%M}")
    with raw:
        st.json(result.model_dump(mode="json"), expanded=False)

    if result.sighting:
        note = f"Saved as sighting **#{result.sighting.id}**"
        if result.alert:
            icon = LEVEL_ICONS.get(result.alert.level, "")
            note += f" and raised a **{result.alert.level}** alert {icon}"
        st.success(note + ".", icon="💾")
    if result.from_cache:
        st.caption("This identification came from the cache, so no API call was made.")


def image_from_path(path: str | None):
    if path and Path(path).exists():
        return path
    return None
