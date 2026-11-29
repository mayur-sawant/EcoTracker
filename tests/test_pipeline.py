from datetime import datetime
from pathlib import Path

import pytest

from ecotracker.alerts import AlertPolicy, WebhookNotifier
from ecotracker.imaging import ImageValidationError
from ecotracker.schemas import SightingUpdate, SpeciesIdentification
from tests.conftest import FixedDetector, make_image


def test_identify_stores_sighting_with_alert(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    result = service.identify(make_image(), "tiger.jpg", latitude=21.1, longitude=79.0,
                              observer="Asha", notes="Near waterhole")
    assert result.conservation.match_type == "binomial"
    assert result.conservation.status_code == "EN"
    assert result.sighting.id == 1
    assert result.sighting.location_source == "manual"
    assert Path(result.sighting.image_path).exists()
    assert result.alert.level == "high"
    assert "2 x Bengal Tiger" in result.alert.message
    assert service.open_alert_count() == 1


def test_exif_location_and_time_are_used(make_service, tiger):
    detector = FixedDetector(tiger)
    service = make_service(detector)
    result = service.identify(make_image(gps=(-1.2921, 36.8219)))
    assert result.location_source == "exif"
    assert result.latitude == pytest.approx(-1.2921, abs=1e-4)
    assert detector.last_context.latitude == pytest.approx(-1.2921, abs=1e-4)


def test_exif_ignored_when_disabled(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    result = service.identify(make_image(gps=(10.0, 10.0)), use_exif=False)
    assert result.location_source == "none" and result.latitude is None


def test_cache_prevents_second_api_call(make_service, tiger):
    detector = FixedDetector(tiger)
    service = make_service(detector)
    image = make_image()
    first = service.identify(image)
    second = service.identify(image)
    assert detector.calls == 1
    assert not first.from_cache and second.from_cache
    assert second.duplicate_of_id == first.sighting.id


def test_resized_copy_is_flagged_as_duplicate(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    first = service.identify(make_image(size=(640, 480), pattern=5))
    second = service.identify(make_image(size=(320, 240), pattern=5))
    assert second.duplicate_of_id == first.sighting.id


def test_unidentifiable_image_is_not_saved(make_service):
    nothing = SpeciesIdentification(is_animal=False)
    service = make_service(FixedDetector(nothing))
    result = service.identify(make_image())
    assert result.sighting is None
    assert any("No identifiable animal" in w for w in result.warnings)
    assert service.count_sightings() == 0


def test_low_confidence_warning(make_service, tiger):
    service = make_service(FixedDetector(tiger.model_copy(update={"confidence": 0.3})))
    assert any("Low confidence" in w for w in service.identify(make_image()).warnings)


def test_least_concern_raises_no_alert(make_service):
    magpie = SpeciesIdentification(common_name="Eurasian Magpie", scientific_name="Pica pica",
                                   confidence=0.9)
    result = make_service(FixedDetector(magpie)).identify(make_image())
    assert result.alert is None
    assert result.sighting.taxonomic_class == "Aves"  # filled in from the dataset


def test_invalid_manual_location_raises(make_service, tiger):
    with pytest.raises(ValueError, match="Latitude"):
        make_service(FixedDetector(tiger)).identify(make_image(), latitude=95, longitude=0)


def test_invalid_image_raises(make_service, tiger):
    with pytest.raises(ImageValidationError):
        make_service(FixedDetector(tiger)).identify(b"not an image")


def test_save_false_skips_database(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    result = service.identify(make_image(), save=False)
    assert result.sighting is None and service.count_sightings() == 0


def test_explicit_observed_at(make_service, tiger):
    when = datetime(2025, 5, 4, 6, 30)
    result = make_service(FixedDetector(tiger)).identify(make_image(), observed_at=when)
    assert result.sighting.observed_at == when


def test_correction_reruns_iucn_lookup(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    sighting = service.identify(make_image()).sighting
    updated = service.update_sighting(sighting.id, SightingUpdate(
        common_name="Snowy Owl", scientific_name="Bubo scandiacus", verified=True))
    assert (updated.status_code, updated.taxonomic_class, updated.verified) == ("VU", "Aves", True)
    assert updated.details["corrected"] is True


def test_update_rejects_bad_coordinates(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    sighting = service.identify(make_image()).sighting
    with pytest.raises(ValueError):
        service.update_sighting(sighting.id, SightingUpdate(latitude=200, longitude=0))
    assert service.update_sighting(999, SightingUpdate(notes="x")) is None


def test_delete_removes_unused_image_and_alerts(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    sighting = service.identify(make_image()).sighting
    assert service.delete_sighting(sighting.id)
    assert not Path(sighting.image_path).exists()
    assert service.list_alerts() == []
    assert not service.delete_sighting(sighting.id)


def test_shared_image_survives_deleting_one_sighting(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    image = make_image()
    first = service.identify(image).sighting
    service.identify(image)
    service.delete_sighting(first.id)
    assert Path(first.image_path).exists()


def test_filters_and_stats(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    service.identify(make_image(), observer="Asha")
    magpie = SpeciesIdentification(common_name="Eurasian Magpie", scientific_name="Pica pica",
                                   confidence=0.9)
    service.detector = FixedDetector(magpie, name="fixed2")
    service.identify(make_image(color=(200, 10, 10), pattern=3), observer="Ravi")

    assert service.count_sightings(status_codes=["EN"]) == 1
    assert service.count_sightings(query="magpie") == 1
    assert service.count_sightings(observer="asha") == 1
    stats = service.stats()
    assert stats["species_richness"] == 2
    assert stats["open_alerts"] == 1
    assert set(service.filter_options()["status_codes"]) == {"EN", "LC"}


def test_acknowledge_alert(make_service, tiger):
    service = make_service(FixedDetector(tiger))
    alert = service.identify(make_image()).alert
    assert service.acknowledge_alert(alert.id).acknowledged
    assert service.open_alert_count() == 0
    assert service.acknowledge_alert(999) is None


def test_demo_service_end_to_end(make_service):
    service = make_service()
    assert service.is_demo
    result = service.identify(make_image())
    assert result.sighting is not None
    assert any("Demo mode" in w for w in result.warnings)


def test_alert_policy_levels():
    policy = AlertPolicy("VU")
    assert policy.evaluate("CR", "A", "a").level == "critical"
    assert policy.evaluate("EN", "A", "a").level == "high"
    assert policy.evaluate("VU", "A", "a", is_estimate=True).message.endswith(
        "(AI-estimated status, not in local IUCN dataset).")
    assert policy.evaluate("NT", "A", "a") is None
    assert AlertPolicy("NT").evaluate("NT", "A", "a").level == "low"
    with pytest.raises(ValueError):
        AlertPolicy("NE")


def test_webhook_notifier(monkeypatch):
    import httpx

    sent = {}

    def fake_post(url, json, timeout):
        sent.update(url=url, json=json)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    notifier = WebhookNotifier("https://hooks.example.test/x")
    assert notifier.send("high", "Tiger sighted", {"sighting_id": 1})
    assert "Tiger sighted" in sent["json"]["text"] and sent["json"]["sighting_id"] == 1
    assert not WebhookNotifier(None).send("high", "x")


def test_webhook_failure_is_reported_not_raised(monkeypatch):
    import httpx

    def failing_post(url, json, timeout):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "post", failing_post)
    assert WebhookNotifier("https://hooks.example.test/x").send("high", "x") is False
