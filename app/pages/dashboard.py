"""Biodiversity and conservation analytics over recorded sightings."""

from __future__ import annotations

from datetime import datetime, time

import plotly.express as px
import streamlit as st

from app import theme
from app.ui import get_service, hero, sightings_map
from ecotracker import analytics
from ecotracker.iucn import CATEGORIES

service = get_service()
hero("📊 Dashboard", "Biodiversity, trends and threatened-species activity across all sightings.")

options = service.filter_options()
f1, f2, f3, f4 = st.columns([1, 1, 2, 1])
start = f1.date_input("From", value=None, key="dash_start")
end = f2.date_input("To", value=None, key="dash_end")
classes = f3.multiselect("Class", options["classes"], key="dash_classes")
period = f4.selectbox("Group by", ["Day", "Week", "Month"], index=1, key="dash_period")

frame = service.sightings_frame(
    classes=classes or None,
    start=datetime.combine(start, time.min) if start else None,
    end=datetime.combine(end, time.max) if end else None,
)
if frame.empty:
    st.info("No sightings yet. Identify some photos and the dashboard will fill in.")
    st.stop()

summary = analytics.summarize(frame)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Sightings", f"{summary['total_sightings']:,}", border=True)
k2.metric("Species richness", summary["species_richness"], border=True,
          help="Number of distinct species recorded.")
k3.metric("Individuals counted", f"{summary['total_individuals']:,}", border=True)
k4.metric("Threatened sightings", f"{summary['threatened_share']:.0%}", border=True,
          help="Share of sightings of species that are Vulnerable or worse.")
k5.metric("Open alerts", service.open_alert_count(), border=True)

b1, b2, b3, b4 = st.columns(4)
b1.metric("Shannon diversity H′", f"{summary['shannon_index']:.2f}",
          help="Higher means more species and a more even spread of individuals. "
               "Field values usually fall between 1.5 and 3.5.")
b2.metric("Gini-Simpson index", f"{summary['simpson_index']:.2f}",
          help="Probability that two randomly chosen individuals are different species (0 to 1).")
b3.metric("Pielou evenness J", f"{summary['pielou_evenness']:.2f}",
          help="1 means individuals are spread perfectly evenly across species.")
b4.metric("Human-verified", f"{summary['verified_share']:.0%}")

st.divider()

# --- Sightings over time: two series, threatened always takes the orange slot.
freq = {"Day": "D", "Week": "W", "Month": "M"}[period]
trend = analytics.timeline(frame, freq)
fig = px.bar(trend, x="period", y="sightings", color="group",
             category_orders={"group": ["Other", "Threatened"]},
             color_discrete_map={g: theme.group_color(g) for g in ("Other", "Threatened")},
             title="Sightings over time",
             labels={"period": period, "sightings": "Sightings", "group": "Group"})
fig.update_traces(marker_line_width=2, marker_line_color=theme.surface())
fig.update_yaxes(tickformat=",d", rangemode="tozero")
st.plotly_chart(theme.style_figure(fig), width="stretch")
with st.expander("View data"):
    st.dataframe(trend, hide_index=True, width="stretch")

left, right = st.columns(2, gap="large")

with left:
    status = analytics.status_distribution(frame)
    status["label"] = status["code"] + " · " + status["status"]
    fig = px.bar(status, x="sightings", y="label", orientation="h", color="code",
                 color_discrete_map=theme.severity_map(), title="Sightings by IUCN status",
                 labels={"sightings": "Sightings", "label": ""}, hover_data={"code": False})
    fig.update_layout(showlegend=False, yaxis={"categoryorder": "array",
                                               "categoryarray": list(status["label"])[::-1]})
    st.plotly_chart(theme.integer_axis(theme.style_figure(fig)), width="stretch")
    with st.expander("View data"):
        st.dataframe(status[["code", "status", "sightings"]], hide_index=True, width="stretch")

with right:
    top = analytics.top_species(frame, 10)
    fig = px.bar(top, x="sightings", y="common_name", orientation="h",
                 title="Most recorded species", hover_data=["scientific_name", "individuals"],
                 labels={"sightings": "Sightings", "common_name": ""},
                 color_discrete_sequence=[theme.series(0)])
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(theme.integer_axis(theme.style_figure(fig)), width="stretch")
    with st.expander("View data"):
        st.dataframe(top, hide_index=True, width="stretch")

left, right = st.columns([1, 2], gap="large")
with left:
    by_class = analytics.class_breakdown(frame)
    fig = px.bar(by_class, x="sightings", y="taxonomic_class", orientation="h",
                 title="Sightings by class", color_discrete_sequence=[theme.series(0)],
                 labels={"sightings": "Sightings", "taxonomic_class": ""})
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(theme.integer_axis(theme.style_figure(fig, height=300)), width="stretch")
with right:
    st.markdown("**Sighting locations**")
    sightings_map(frame, height=300)

threatened = frame[frame["status_code"].map(lambda c: CATEGORIES.get(c, CATEGORIES["NE"])
                                            .threatened)]
if not threatened.empty:
    st.subheader("🚨 Recent threatened-species sightings")
    st.dataframe(
        threatened[["id", "observed_at", "common_name", "scientific_name", "status_code",
                    "individual_count", "observer"]].head(15),
        hide_index=True, width="stretch",
        column_config={
            "id": st.column_config.NumberColumn("#", format="%d", width="small"),
            "observed_at": st.column_config.DatetimeColumn("Observed", format="YYYY-MM-DD HH:mm"),
            "common_name": "Common name",
            "scientific_name": "Scientific name",
            "status_code": st.column_config.TextColumn("IUCN", width="small"),
            "individual_count": st.column_config.NumberColumn("Count", width="small"),
            "observer": "Observer",
        },
    )
