"""Deterministic radius membership for synthetic telemetry only."""

from libs.geofence.google_maps_geofence import is_inside_geofence
from services.api import config


def check_geofence(lat: float, lon: float) -> bool:
    """Evaluate the configured radius locally without sending GPS data upstream."""
    settings = config.settings
    return bool(
        is_inside_geofence(
            lat,
            lon,
            settings.geofence_center_lat,
            settings.geofence_center_lon,
            settings.geofence_radius_m,
        )
    )
