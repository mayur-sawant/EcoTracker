"""Conservation alert feed."""

from __future__ import annotations

import streamlit as st

from app.ui import get_service, hero
from ecotracker.alerts import LEVEL_ICONS

service = get_service()
hero("🚨 Alerts", "Raised automatically when a threatened species is sighted.")

threshold = service.policy.min_category
st.caption(f"Alert threshold: **{threshold.label}** or worse. "
           f"Webhook delivery is **{'on' if service.notifier.enabled else 'off'}**.")

show = st.segmented_control("Show", ["Open", "All"], default="Open")
alerts = service.list_alerts(acknowledged=False if show != "All" else None)

if not alerts:
    st.success("No alerts to show.", icon="✅")
    st.stop()

open_ids = [a.id for a in alerts if not a.acknowledged]
if open_ids and st.button(f"Acknowledge all {len(open_ids)} open alert(s)"):
    for alert_id in open_ids:
        service.acknowledge_alert(alert_id)
    st.rerun()

for alert in alerts:
    with st.container(border=True):
        c1, c2 = st.columns([6, 1], vertical_alignment="center")
        status = "acknowledged" if alert.acknowledged else "open"
        c1.markdown(f"{LEVEL_ICONS.get(alert.level, '')} **{alert.level.upper()}** · "
                    f"{alert.message}")
        c1.caption(f"Sighting #{alert.sighting_id} · {alert.created_at:%Y-%m-%d %H:%M} · {status}"
                   + (" · sent to webhook" if alert.delivered else ""))
        if not alert.acknowledged and c2.button("Acknowledge", key=f"ack_{alert.id}"):
            service.acknowledge_alert(alert.id)
            st.rerun()
