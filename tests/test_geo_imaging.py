import pytest

from ecotracker.geo import format_coordinates, gps_from_exif, haversine_km, validate_coordinates
from ecotracker.imaging import (
    ImageValidationError,
    difference_hash,
    hamming_distance,
    prepare_image,
)
from tests.conftest import make_image


@pytest.mark.parametrize("lat,lon,ok", [
    (12.9, 77.5, True), (-90, 180, True), (91, 0, False), (0, -181, False),
    (None, 10, False), ("abc", 1, False), (float("nan"), 1, False),
])
def test_validate_coordinates(lat, lon, ok):
    assert validate_coordinates(lat, lon)[0] is ok


def test_gps_round_trip_through_exif():
    prepared = prepare_image(make_image(gps=(-33.8568, 151.2153)))
    lat, lon = gps_from_exif(prepared.exif)
    assert lat == pytest.approx(-33.8568, abs=1e-4)
    assert lon == pytest.approx(151.2153, abs=1e-4)


def test_no_gps_returns_none():
    assert gps_from_exif(prepare_image(make_image()).exif) is None


def test_haversine_known_distance():
    # London to Paris is about 344 km.
    assert haversine_km(51.5074, -0.1278, 48.8566, 2.3522) == pytest.approx(344, abs=5)


def test_format_coordinates():
    assert format_coordinates(-1.5, 36.8) == "1.50000° S, 36.80000° E"


def test_prepare_image_rejects_garbage():
    with pytest.raises(ImageValidationError):
        prepare_image(b"definitely not an image")
    with pytest.raises(ImageValidationError):
        prepare_image(b"")


def test_prepare_image_enforces_size_limit():
    with pytest.raises(ImageValidationError, match="limit"):
        prepare_image(make_image(size=(400, 400)), max_mb=0.0001)


def test_prepare_image_converts_png_with_alpha():
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGBA", (50, 50), (10, 20, 30, 128)).save(buffer, "PNG")
    prepared = prepare_image(buffer.getvalue())
    assert prepared.image.mode == "RGB"
    assert prepared.source_format == "PNG"


def test_perceptual_hash_matches_resized_copy():
    original = prepare_image(make_image(size=(640, 480), pattern=5))
    smaller = prepare_image(make_image(size=(320, 240), pattern=5))
    different = prepare_image(make_image(color=(200, 30, 30), size=(640, 480), pattern=2))
    assert hamming_distance(original.dhash, smaller.dhash) <= 6
    assert hamming_distance(original.dhash, different.dhash) > 6
    assert len(difference_hash(original.image)) == 16


def test_hamming_distance_handles_bad_input():
    assert hamming_distance("", "ff") == 64
