"""Coordinate validation, EXIF GPS extraction and distance helpers."""

from __future__ import annotations

import math

from PIL import Image

_GPS_IFD = 0x8825
_LAT_REF, _LAT, _LON_REF, _LON = 1, 2, 3, 4


def validate_coordinates(latitude: float | None, longitude: float | None) -> tuple[bool, str]:
    if latitude is None or longitude is None:
        return False, "Location not provided."
    try:
        latitude, longitude = float(latitude), float(longitude)
    except (TypeError, ValueError):
        return False, "Coordinates must be numbers."
    if math.isnan(latitude) or math.isnan(longitude):
        return False, "Coordinates must be numbers."
    if not -90 <= latitude <= 90:
        return False, "Latitude must be between -90 and 90."
    if not -180 <= longitude <= 180:
        return False, "Longitude must be between -180 and 180."
    return True, "Valid location."


def _to_degrees(value) -> float:
    degrees, minutes, seconds = (float(part) for part in value)
    return degrees + minutes / 60.0 + seconds / 3600.0


def gps_from_exif(exif: Image.Exif) -> tuple[float, float] | None:
    """Read decimal latitude and longitude from a photo's EXIF GPS block."""
    try:
        gps = exif.get_ifd(_GPS_IFD)
    except (KeyError, AttributeError):
        return None
    if not gps or _LAT not in gps or _LON not in gps:
        return None
    try:
        latitude = _to_degrees(gps[_LAT])
        longitude = _to_degrees(gps[_LON])
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if str(gps.get(_LAT_REF, "N")).upper().startswith("S"):
        latitude = -latitude
    if str(gps.get(_LON_REF, "E")).upper().startswith("W"):
        longitude = -longitude
    valid, _ = validate_coordinates(latitude, longitude)
    if not valid or (latitude == 0 and longitude == 0):
        return None
    return round(latitude, 6), round(longitude, 6)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def format_coordinates(latitude: float, longitude: float) -> str:
    ns = "N" if latitude >= 0 else "S"
    ew = "E" if longitude >= 0 else "W"
    return f"{abs(latitude):.5f}° {ns}, {abs(longitude):.5f}° {ew}"
