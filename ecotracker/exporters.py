"""CSV, GeoJSON and HTML report exports."""

from __future__ import annotations

import html
from datetime import datetime

import pandas as pd

from ecotracker.iucn import CATEGORIES

EXPORT_COLUMNS = [
    "id", "observed_at", "common_name", "scientific_name", "taxonomic_class", "status",
    "status_code", "confidence", "individual_count", "latitude", "longitude",
    "location_source", "observer", "verified", "match_type", "notes",
]


def _json_value(value):
    """Convert pandas and numpy values into plain JSON-serialisable Python values."""
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value.item() if hasattr(value, "item") else value


def to_csv(frame: pd.DataFrame) -> bytes:
    columns = [c for c in EXPORT_COLUMNS if c in frame.columns]
    return frame[columns].to_csv(index=False).encode("utf-8")


def to_geojson(frame: pd.DataFrame) -> dict:
    """A GeoJSON FeatureCollection of sightings that have coordinates."""
    features = []
    if not frame.empty:
        located = frame.dropna(subset=["latitude", "longitude"])
        for row in located.to_dict("records"):
            properties = {
                key: _json_value(value)
                for key, value in row.items()
                if key in EXPORT_COLUMNS and key not in {"latitude", "longitude"}
            }
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point",
                             "coordinates": [float(row["longitude"]), float(row["latitude"])]},
                "properties": properties,
            })
    return {"type": "FeatureCollection", "features": features}


def html_report(summary: dict, frame: pd.DataFrame, title: str = "EcoTracker Sighting Report",
                generated_at: datetime | None = None) -> str:
    """Self-contained printable HTML report."""
    generated_at = generated_at or datetime.now()
    esc = html.escape

    def badge(code: str) -> str:
        category = CATEGORIES.get(code, CATEGORIES["NE"])
        text_color = "#fff" if category.severity >= 3 or code in {"EX", "EW"} else "#111"
        return (f'<span class="badge" style="background:{category.color};color:{text_color}">'
                f"{esc(category.code)}</span>")

    kpis = [
        ("Sightings", summary["total_sightings"]),
        ("Individuals", summary["total_individuals"]),
        ("Species richness", summary["species_richness"]),
        ("Threatened sightings", summary["threatened_sightings"]),
        ("Shannon H'", summary["shannon_index"]),
        ("Gini-Simpson", summary["simpson_index"]),
    ]
    kpi_html = "".join(f'<div class="kpi"><div class="v">{esc(str(v))}</div>'
                       f'<div class="l">{esc(label)}</div></div>' for label, v in kpis)

    rows = []
    for row in frame.sort_values("observed_at", ascending=False).to_dict("records"):
        location = ("" if pd.isna(row.get("latitude"))
                    else f"{row['latitude']:.4f}, {row['longitude']:.4f}")
        rows.append(
            "<tr>"
            f"<td>{row['id']}</td>"
            f"<td>{esc(pd.Timestamp(row['observed_at']).strftime('%Y-%m-%d %H:%M'))}</td>"
            f"<td>{esc(row['common_name'])}<br><i>{esc(row['scientific_name'])}</i></td>"
            f"<td>{badge(row['status_code'])}</td>"
            f"<td>{row['confidence']:.0%}</td>"
            f"<td>{int(row['individual_count'])}</td>"
            f"<td>{esc(location)}</td>"
            f"<td>{esc(row.get('observer') or '')}</td>"
            f"<td>{'✔' if row.get('verified') else ''}</td>"
            "</tr>"
        )
    table = "".join(rows) or '<tr><td colspan="9">No sightings.</td></tr>'

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;margin:32px;
  color:#111;background:#fff}}
h1{{margin:0 0 4px;color:#064e3b}} .muted{{color:#555;margin-bottom:24px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:24px}}
.kpi{{border:1px solid #d1fae5;background:#f0fdf4;border-radius:10px;padding:12px}}
.kpi .v{{font-size:22px;font-weight:700}} .kpi .l{{font-size:12px;color:#555}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border-bottom:1px solid #e5e7eb;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f9fafb}} .badge{{padding:2px 6px;border-radius:6px;font-weight:700;font-size:11px}}
@media print{{body{{margin:12mm}}}}
</style></head><body>
<h1>{esc(title)}</h1>
<div class="muted">Generated {esc(generated_at.strftime('%Y-%m-%d %H:%M'))}</div>
<div class="kpis">{kpi_html}</div>
<table><thead><tr><th>#</th><th>Observed</th><th>Species</th><th>IUCN</th><th>Confidence</th>
<th>Count</th><th>Location</th><th>Observer</th><th>Verified</th></tr></thead>
<tbody>{table}</tbody></table>
</body></html>"""
