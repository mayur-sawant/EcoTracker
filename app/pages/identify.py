"""Single-image identification from upload or camera."""

from __future__ import annotations

import streamlit as st

from app.ui import get_service, hero, render_result
from ecotracker.detection import DetectionError
from ecotracker.imaging import ImageValidationError

service = get_service()
hero("🔍 Identify wildlife",
     "Upload or capture a photo. EcoTracker identifies the species, checks its IUCN status "
     "and records the sighting.")

upload_tab, camera_tab = st.tabs(["📁 Upload photo", "📷 Use camera"])
with upload_tab:
    uploaded = st.file_uploader("Animal or bird photo", type=["jpg", "jpeg", "png", "webp"],
                                key="identify_upload")
with camera_tab:
    captured = st.camera_input("Take a photo", key="identify_camera")
image_file = captured or uploaded

with st.expander("Sighting details", expanded=True):
    c1, c2 = st.columns(2)
    observer = c1.text_input("Observer name", key="observer")
    notes = c2.text_input("Field notes", placeholder="Behaviour, weather, habitat…")

    location_mode = st.radio(
        "Location", ["From photo GPS (EXIF)", "Enter manually", "Don't record"],
        horizontal=True,
        help="Phone photos usually contain GPS coordinates when location tagging is on.",
    )
    latitude = longitude = None
    if location_mode == "Enter manually":
        l1, l2 = st.columns(2)
        latitude = l1.number_input("Latitude", -90.0, 90.0, 0.0, format="%.6f")
        longitude = l2.number_input("Longitude", -180.0, 180.0, 0.0, format="%.6f")
    save = st.toggle("Save to sightings database", value=True)

if st.button("🔎 Identify species", type="primary", width="stretch",
             disabled=image_file is None):
    try:
        with st.spinner("Identifying species…"):
            result = service.identify(
                image_file.getvalue(),
                image_file.name,
                latitude=latitude,
                longitude=longitude,
                observer=observer,
                notes=notes,
                use_exif=location_mode == "From photo GPS (EXIF)",
                save=save,
            )
        st.session_state["last_result"] = result
        st.session_state["last_image"] = image_file.getvalue()
    except ImageValidationError as error:
        st.error(f"Image problem: {error}", icon="🖼️")
    except DetectionError as error:
        st.error(f"Identification failed: {error}", icon="🚨")
    except ValueError as error:
        st.error(str(error), icon="🚨")

if image_file is None and "last_result" not in st.session_state:
    st.caption("Add a photo to get started.")

if "last_result" in st.session_state:
    st.divider()
    render_result(st.session_state["last_result"], st.session_state.get("last_image"))
