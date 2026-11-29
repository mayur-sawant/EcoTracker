import json
import math

import pandas as pd
import pytest

from ecotracker import analytics, exporters


def frame(rows):
    data = pd.DataFrame(rows)
    data["observed_at"] = pd.to_datetime(data["observed_at"])
    defaults = {"verified": False, "confidence": 0.9, "taxonomic_class": "Aves",
                "latitude": None, "longitude": None}
    for key, value in defaults.items():
        data[key] = data[key].fillna(value) if key in data else value
    data["verified"] = data["verified"].astype(bool)
    data["id"] = range(1, len(data) + 1)
    return data


def test_diversity_indices_for_even_community():
    abundance = pd.Series([10, 10, 10, 10])
    assert analytics.shannon_index(abundance) == pytest.approx(math.log(4))
    assert analytics.simpson_index(abundance) == pytest.approx(0.75)
    assert analytics.pielou_evenness(abundance) == pytest.approx(1.0)


def test_diversity_indices_for_single_species():
    abundance = pd.Series([7])
    assert analytics.shannon_index(abundance) == 0
    assert analytics.simpson_index(abundance) == 0
    assert analytics.pielou_evenness(abundance) == 0


def test_summary_and_aggregates():
    data = frame([
        {"scientific_name": "Panthera tigris", "common_name": "Tiger", "status_code": "EN",
         "individual_count": 1, "observed_at": "2026-01-01", "latitude": 10.0, "longitude": 20.0},
        {"scientific_name": "Panthera tigris", "common_name": "Tiger", "status_code": "EN",
         "individual_count": 2, "observed_at": "2026-01-08", "verified": True},
        {"scientific_name": "Pica pica", "common_name": "Magpie", "status_code": "LC",
         "individual_count": 3, "observed_at": "2026-01-08"},
    ])
    summary = analytics.summarize(data)
    assert summary["total_sightings"] == 3
    assert summary["total_individuals"] == 6
    assert summary["species_richness"] == 2
    assert summary["threatened_sightings"] == 2
    assert summary["verified_share"] == pytest.approx(1 / 3, abs=1e-3)

    status = analytics.status_distribution(data)
    assert list(status["code"]) == ["EN", "LC"]

    top = analytics.top_species(data)
    assert top.iloc[0]["common_name"] == "Tiger"

    trend = analytics.timeline(data, "W")
    assert trend["sightings"].sum() == 3

    geojson = exporters.to_geojson(data)
    assert len(geojson["features"]) == 1
    assert geojson["features"][0]["geometry"]["coordinates"] == [20.0, 10.0]
    json.dumps(geojson)  # must be serialisable

    assert b"Tiger" in exporters.to_csv(data)
    report = exporters.html_report(summary, data)
    assert "<table>" in report and "Magpie" in report


def test_empty_frame_summary():
    assert analytics.summarize(pd.DataFrame())["total_sightings"] == 0


def test_html_report_escapes_names():
    data = frame([{"scientific_name": "<script>", "common_name": "<b>x</b>", "status_code": "LC",
                   "individual_count": 1, "observed_at": "2026-01-01"}])
    report = exporters.html_report(analytics.summarize(data), data)
    assert "<script>" not in report
