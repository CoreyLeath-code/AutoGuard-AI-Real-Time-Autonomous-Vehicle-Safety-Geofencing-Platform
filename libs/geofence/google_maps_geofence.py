"""Spherical radius geometry for offline simulation; not a vehicle safety boundary."""

import math


def expand_geofence(center_lat, center_lng, radius_meters):
    """Legacy demonstration expansion (fixed factor, not measured traffic)."""
    return radius_meters * 1.2


def _validate_coordinates(lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordinates must be finite and within geographic bounds")


def is_inside_geofence(lat, lng, center_lat, center_lng, radius):
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("Radius must be finite and non-negative")
    return haversine(lat, lng, center_lat, center_lng) <= radius


def haversine(lat1, lon1, lat2, lon2):
    _validate_coordinates(lat1, lon1)
    _validate_coordinates(lat2, lon2)
    earth_radius = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    # Protect antipodal inputs against floating-point roundoff.
    a = min(1.0, max(0.0, a))
    return earth_radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
