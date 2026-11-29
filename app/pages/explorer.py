"""Browse the bundled IUCN Red List dataset."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app import theme
from app.ui import get_registry, get_service, hero
from ecotracker.iucn import CATEGORIES, ordered_codes

service = get_service()
registry = get_registry()
hero("🌍 Species explorer",
     f"{len(registry)} species from the IUCN Red List reference dataset.")

data = registry.dataframe
f1, f2, f3 = st.columns([2, 2, 2])
query = f1.text_input("Search species", placeholder="e.g. eagle, Panthera")
codes = f2.multiselect("IUCN status",
                       [c for c in reversed(ordered_codes()) if c in set(data["Status_Code"])],
                       format_func=lambda c: f"{c} · {CATEGORIES[c].label}")
classes = f3.multiselect("Class", sorted(data["Taxonomic_Class"].unique()))
result = registry.search(query, codes or None, classes or None)

recorded = service.sightings_frame()
seen = (recorded.groupby("scientific_name").size() if not recorded.empty else None)
result["Sightings"] = (result["Scientific_Name"].map(seen).fillna(0).astype(int)
                       if seen is not None else 0)

m1, m2, m3 = st.columns(3)
m1.metric("Species shown", len(result))
threatened = result["Status_Code"].map(lambda c: CATEGORIES[c].threatened).sum()
m2.metric("Threatened (VU or worse)", int(threatened))
m3.metric("Recorded in your sightings", int((result["Sightings"] > 0).sum()))

counts = (result.groupby("Status_Code").size().reindex(
    [c for c in reversed(ordered_codes())]).dropna().reset_index(name="Species"))
if not counts.empty:
    counts["Label"] = counts["Status_Code"].map(lambda c: f"{c} · {CATEGORIES[c].label}")
    fig = px.bar(counts, x="Species", y="Label", orientation="h", color="Status_Code",
                 color_discrete_map=theme.severity_map(), title="Species by IUCN status",
                 labels={"Label": ""}, hover_data={"Status_Code": False})
    fig.update_layout(showlegend=False, yaxis={"categoryorder": "array",
                                               "categoryarray": list(counts["Label"])[::-1]})
    st.plotly_chart(theme.integer_axis(theme.style_figure(fig, height=280)), width="stretch")

st.dataframe(
    result[["Common_Name", "Scientific_Name", "Taxonomic_Class", "Status_Code",
            "Conservation_Status", "Population", "Sightings"]],
    hide_index=True, width="stretch",
    column_config={
        "Common_Name": "Common name",
        "Scientific_Name": "Scientific name",
        "Taxonomic_Class": "Class",
        "Status_Code": st.column_config.TextColumn("IUCN", width="small"),
        "Conservation_Status": "Status",
        "Population": st.column_config.NumberColumn("Global population", format="localized"),
        "Sightings": st.column_config.NumberColumn("Your sightings", width="small"),
    },
)
