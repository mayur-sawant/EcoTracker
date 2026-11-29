"""Identify many photos in one run, e.g. a camera-trap card."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.ui import get_service, hero
from ecotracker.detection import DetectionError
from ecotracker.imaging import ImageValidationError

service = get_service()
hero("🗂️ Batch upload",
     "Process a whole folder of photos. GPS and capture time are read from each photo.")

files = st.file_uploader("Photos", type=["jpg", "jpeg", "png", "webp"],
                         accept_multiple_files=True, key="batch_files")
c1, c2 = st.columns(2)
observer = c1.text_input("Observer name", key="batch_observer")
notes = c2.text_input("Notes applied to every photo", key="batch_notes")
save = st.toggle("Save to sightings database", value=True, key="batch_save")

if st.button(f"🚀 Identify {len(files) if files else 0} photo(s)", type="primary",
             disabled=not files, width="stretch"):
    rows = []
    progress = st.progress(0.0, text="Starting…")
    for index, file in enumerate(files, start=1):
        progress.progress((index - 1) / len(files), text=f"{file.name} ({index}/{len(files)})")
        row = {"file": file.name}
        try:
            result = service.identify(file.getvalue(), file.name, observer=observer,
                                      notes=notes, save=save)
            ident, cons = result.identification, result.conservation
            row.update(
                common_name=ident.common_name, scientific_name=ident.scientific_name,
                confidence=ident.confidence, status_code=cons.status_code,
                individuals=ident.individual_count,
                location="yes" if result.latitude is not None else "no",
                sighting_id=result.sighting.id if result.sighting else None,
                alert=result.alert.level if result.alert else "",
                cached=result.from_cache,
                note=" ".join(w for w in result.warnings if not w.startswith("Demo mode")),
            )
        except (ImageValidationError, DetectionError, ValueError) as error:
            row.update(common_name="Error", note=str(error))
        rows.append(row)
    progress.progress(1.0, text="Done")
    st.session_state["batch_results"] = pd.DataFrame(rows)

results = st.session_state.get("batch_results")
if results is not None and not results.empty:
    ok = results[results["common_name"] != "Error"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Photos processed", len(results))
    m2.metric("Identified", int(ok["sighting_id"].notna().sum()) if "sighting_id" in ok else 0)
    m3.metric("Species", ok["scientific_name"].nunique() if "scientific_name" in ok else 0)
    m4.metric("Alerts raised", int((ok.get("alert", pd.Series(dtype=str)) != "").sum()))

    st.dataframe(
        results, hide_index=True, width="stretch",
        column_config={
            "confidence": st.column_config.ProgressColumn("Confidence", min_value=0.0,
                                                          max_value=1.0, format="percent"),
            "sighting_id": st.column_config.NumberColumn("Sighting #", format="%d"),
        },
    )
    st.download_button("⬇️ Download results (CSV)", results.to_csv(index=False).encode("utf-8"),
                       "ecotracker_batch.csv", "text/csv")
