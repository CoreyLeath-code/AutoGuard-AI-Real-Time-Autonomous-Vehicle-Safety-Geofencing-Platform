"""Exercise the real offline geometry through the prototype HTTP API."""

from fastapi.testclient import TestClient

from services.api import config
from services.api.main import app


def test_predict_uses_configured_geometry(monkeypatch):
    monkeypatch.setattr(config.settings, "geofence_center_lat", 0.0)
    monkeypatch.setattr(config.settings, "geofence_center_lon", 0.0)
    monkeypatch.setattr(config.settings, "geofence_radius_m", 1000.0)

    with TestClient(app) as client:
        for lon, expected in [(0.0, True), (1.0, False)]:
            response = client.post(
                "/predict", json={"lat": 0.0, "lon": lon, "vehicle_id": "simulation"}
            )
            assert response.status_code == 200
            assert response.json()["geofence_valid"] is expected
