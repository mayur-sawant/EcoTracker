"""Browse, verify, correct, delete and export sightings."""

from __future__ import annotations

import json
from datetime import datetime, time

import streamlit as st

from app.ui import get_service, hero, image_from_path, status_badge
from ecotracker import analytics, exporters
from ecotracker.geo import format_coordinates
from ecotracker.iucn import CATEGORIES, ordered_codes
from ecotracker.schemas import SightingUpdate

service = get_service()
hero("📒 Sightings", "Every identification, searchable and verifiable.")

options = service.filter_options()
with st.container(border=True):
    f1, f2, f3, f4 = st.columns([2, 2, 2, 1])
    query = f1.text_input("Search", placeholder="Species name or notes")
    codes = f2.multiselect(
        "IUCN status", [c for c in reversed(ordered_codes()) if c in options["status_codes"]],
        format_func=lambda c: f"{c} · {CATEGORIES[c].label}")
    classes = f3.multiselect("Class", options["classes"])
    verified_choice = f4.selectbox("Verified", ["All", "Yes", "No"])
    d1, d2 = st.columns(2)
    start = d1.date_input("From", value=None)
    end = d2.date_input("To", value=None)

filters = {
    "query": query or None,
    "status_codes": codes or None,
    "classes": classes or None,
    "verified": {"All": None, "Yes": True, "No": False}[verified_choice],
    "start": datetime.combine(start, time.min) if start else None,
    "end": datetime.combine(end, time.max) if end else None,
}
frame = service.sightings_frame(**filters)

if frame.empty:
    st.info("No sightings match these filters yet. Identify a photo to create one.")
    st.stop()

st.caption(f"{len(frame)} sighting(s). Select a row to see details.")
table = frame[["id", "observed_at", "common_name", "scientific_name", "status_code",
               "confidence", "individual_count", "observer", "verified", "location_source"]]
selection = st.dataframe(
    table, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
    key="sightings_table",
    column_config={
        "id": st.column_config.NumberColumn("#", format="%d", width="small"),
        "observed_at": st.column_config.DatetimeColumn("Observed", format="YYYY-MM-DD HH:mm"),
        "common_name": "Common name",
        "scientific_name": "Scientific name",
        "status_code": st.column_config.TextColumn("IUCN", width="small"),
        "confidence": st.column_config.ProgressColumn("Confidence", min_value=0.0,
                                                      max_value=1.0, format="percent"),
        "individual_count": st.column_config.NumberColumn("Count", width="small"),
        "observer": "Observer",
        "verified": st.column_config.CheckboxColumn("Verified", width="small"),
        "location_source": st.column_config.TextColumn("Location", width="small"),
    },
)

e1, e2, e3 = st.columns(3)
e1.download_button("⬇️ CSV", exporters.to_csv(frame), "ecotracker_sightings.csv", "text/csv",
                   width="stretch")
e2.download_button("🗺️ GeoJSON", json.dumps(exporters.to_geojson(frame), indent=2),
                   "ecotracker_sightings.geojson", "application/geo+json", width="stretch")
e3.download_button("📄 HTML report", exporters.html_report(analytics.summarize(frame), frame),
                   "ecotracker_report.html", "text/html", width="stretch")

rows = selection.selection.rows if selection else []
if not rows:
    st.stop()

sighting = service.get_sighting(int(table.iloc[rows[0]]["id"]))
if sighting is None:
    st.stop()

st.divider()
st.subheader(f"Sighting #{sighting.id}")
left, right = st.columns([1, 2], gap="large")
with left:
    image = image_from_path(sighting.image_path)
    if image:
        st.image(image, width="stretch")
    else:
        st.caption("Image file not available.")
with right:
    st.markdown(f"**{sighting.common_name}** · *{sighting.scientific_name}*  "
                f"{status_badge(sighting.status_code)}", unsafe_allow_html=True)
    info = {
        "Observed": f"{sighting.observed_at:%Y-%m-%d %H:%M}",
        "Class": sighting.taxonomic_class,
        "Confidence": f"{sighting.confidence:.0%}",
        "Individuals": sighting.individual_count,
        "IUCN match": sighting.match_type.replace("_", " "),
        "Location": (format_coordinates(sighting.latitude, sighting.longitude)
                     + f" ({sighting.location_source})") if sighting.latitude is not None
        else "Not recorded",
        "Detector": sighting.detector,
    }
    if sighting.duplicate_of_id:
        info["Possible duplicate of"] = f"#{sighting.duplicate_of_id}"
    st.table({"Field": list(info), "Value": [str(v) for v in info.values()]})

    with st.form(f"edit_{sighting.id}"):
        st.markdown("**Review and correct**")
        c1, c2 = st.columns(2)
        common = c1.text_input("Common name", sighting.common_name)
        scientific = c2.text_input("Scientific name", sighting.scientific_name)
        c3, c4 = st.columns(2)
        observer = c3.text_input("Observer", sighting.observer or "")
        count = c4.number_input("Individuals", min_value=0, value=sighting.individual_count)
        notes = st.text_area("Notes", sighting.notes or "")
        verified = st.checkbox("Verified by a human reviewer", sighting.verified)
        if st.form_submit_button("💾 Save changes", type="primary"):
            updated = service.update_sighting(sighting.id, SightingUpdate(
                common_name=common, scientific_name=scientific, observer=observer,
                individual_count=int(count), notes=notes, verified=verified))
            if updated:
                st.toast(f"Sighting #{sighting.id} updated. IUCN status: {updated.status_code}",
                         icon="✅")
                st.rerun()

    with st.popover("🗑️ Delete sighting"):
        st.write("This permanently removes the sighting and its alerts.")
        if st.button("Delete permanently", type="primary", key=f"delete_{sighting.id}"):
            service.delete_sighting(sighting.id)
            st.toast(f"Sighting #{sighting.id} deleted.", icon="🗑️")
            st.rerun()
