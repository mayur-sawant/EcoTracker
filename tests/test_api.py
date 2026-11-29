import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from tests.conftest import FixedDetector, make_image


@pytest.fixture
def client(make_service, tiger):
    return TestClient(create_app(make_service(FixedDetector(tiger))))


def upload(client, data=None, **form):
    return client.post("/api/v1/identify",
                       files={"image": ("photo.jpg", data or make_image(), "image/jpeg")},
                       data=form)


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["species_in_registry"] > 100


def test_identify_and_crud_flow(client):
    response = upload(client, latitude="21.1", longitude="79.0", observer="Asha")
    assert response.status_code == 200, response.text
    body = response.json()
    sighting_id = body["sighting"]["id"]
    assert body["conservation"]["status_code"] == "EN"
    assert body["alert"]["level"] == "high"

    listing = client.get("/api/v1/sightings", params={"status_code": "EN"}).json()
    assert listing["total"] == 1 and listing["items"][0]["id"] == sighting_id

    assert client.get(f"/api/v1/sightings/{sighting_id}").json()["observer"] == "Asha"

    patched = client.patch(f"/api/v1/sightings/{sighting_id}",
                           json={"verified": True, "notes": "Confirmed by ranger"}).json()
    assert patched["verified"] is True

    geojson = client.get("/api/v1/sightings/export/geojson").json()
    assert geojson["features"][0]["geometry"]["coordinates"] == [79.0, 21.1]

    stats = client.get("/api/v1/stats").json()
    assert stats["total_sightings"] == 1 and stats["open_alerts"] == 1

    alert_id = client.get("/api/v1/alerts").json()[0]["id"]
    assert client.post(f"/api/v1/alerts/{alert_id}/ack").json()["acknowledged"] is True

    assert client.delete(f"/api/v1/sightings/{sighting_id}").status_code == 204
    assert client.get(f"/api/v1/sightings/{sighting_id}").status_code == 404


def test_identify_rejects_non_image(client):
    assert upload(client, data=b"hello").status_code == 415


def test_identify_rejects_bad_coordinates(client):
    assert upload(client, latitude="123", longitude="0").status_code == 422


def test_patch_missing_sighting(client):
    assert client.patch("/api/v1/sightings/42", json={"notes": "x"}).status_code == 404


def test_species_search(client):
    rows = client.get("/api/v1/species", params={"q": "panda"}).json()
    assert {row["common_name"] for row in rows} == {"Red Panda", "Giant Panda"}
    critical = client.get("/api/v1/species", params={"status_code": "CR", "limit": 5}).json()
    assert len(critical) == 5 and all(r["status_code"] == "CR" for r in critical)


def test_token_auth(make_service, tiger):
    service = make_service(FixedDetector(tiger), api_token="secret")
    client = TestClient(create_app(service))
    assert client.get("/api/v1/sightings").status_code == 401
    assert client.get("/api/v1/sightings", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/api/v1/sightings", headers={"X-API-Key": "secret"}).status_code == 200
    assert client.get("/health").status_code == 200
