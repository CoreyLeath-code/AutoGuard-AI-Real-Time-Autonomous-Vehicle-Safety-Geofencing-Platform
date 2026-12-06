"""Authentication, least privilege, and deterministic rate-limit regressions."""

import hashlib
import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.datastructures import State

from services.api.main import app
from services.api.security import SecurityPolicy


def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


@pytest.fixture(autouse=True)
def isolated_application_state(monkeypatch):
    """Do not let startup/shutdown or Starlette state teardown leak across tests."""
    state = State(
        {
            "security_policy": SecurityPolicy("local"),
            "accepting_traffic": True,
            "tracer_provider": None,
        }
    )
    monkeypatch.setattr(app, "state", state)


@pytest.fixture
def protected(monkeypatch):
    prediction = secrets.token_urlsafe(32)
    monitoring = secrets.token_urlsafe(32)
    now = [0.0]
    policy = SecurityPolicy(
        "protected", digest(prediction), digest(monitoring), 2, lambda: now[0]
    )
    monkeypatch.setattr(
        SecurityPolicy, "from_environment", classmethod(lambda cls: policy)
    )
    with TestClient(app) as client:
        yield client, prediction, monitoring, now


def headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_missing_and_invalid_credentials(protected, telemetry_payload):
    client, _, _, _ = protected
    for auth in ({}, headers("bad"), headers(secrets.token_urlsafe(32))):
        response = client.post("/predict", json=telemetry_payload, headers=auth)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
        assert client.get("/metrics", headers=auth).status_code == 401
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code in (200, 503)


def test_role_separation_and_rate_limit(protected, telemetry_payload, monkeypatch):
    client, prediction, monitoring, now = protected
    calls = []

    def check(lat, lon):
        calls.append((lat, lon))
        return True

    monkeypatch.setattr("services.api.main.check_geofence", check)
    assert client.get("/metrics", headers=headers(prediction)).status_code == 403
    assert client.get("/metrics", headers=headers(monitoring)).status_code == 200

    def predict(token):
        return client.post("/predict", json=telemetry_payload, headers=headers(token))

    assert predict(monitoring).status_code == 403
    assert calls == []
    for _ in range(2):
        assert predict(prediction).status_code == 200
    limited = predict(prediction)
    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"
    assert len(calls) == 2
    now[0] = 59.1
    limited = predict(prediction)
    assert limited.headers["Retry-After"] == "1"
    now[0] = 60.0
    assert predict(prediction).status_code == 200


@pytest.mark.parametrize("mode", ["unknown", "PROTECTED"])
def test_invalid_mode(mode):
    with pytest.raises(ValueError, match="security mode"):
        SecurityPolicy(mode)


def test_invalid_configuration_and_duplicate_roles():
    token = digest(secrets.token_urlsafe(32))
    with pytest.raises(ValueError, match="requires two"):
        SecurityPolicy("protected", token)
    with pytest.raises(ValueError, match="distinct"):
        SecurityPolicy("protected", token, token)
    with pytest.raises(ValueError, match="local mode"):
        SecurityPolicy("local", token)
    with pytest.raises(ValueError, match="rate limit"):
        SecurityPolicy("local", requests_per_minute=0)
    with pytest.raises(RuntimeError, match="Unknown service role"):
        SecurityPolicy("local").authorize(None, "admin")


def test_concurrent_admission():
    prediction = secrets.token_urlsafe(32)
    policy = SecurityPolicy(
        "protected", digest(prediction), digest(secrets.token_urlsafe(32)), 5
    )

    def admit(_):
        try:
            policy.authorize(prediction, "prediction")
        except HTTPException as exc:
            return exc.status_code
        return 200

    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(admit, range(32)))
    assert statuses.count(200) == 5
    assert statuses.count(429) == 27


def test_protected_lifespan_and_credential_redaction(
    monkeypatch, telemetry_payload, caplog
):
    prediction = secrets.token_urlsafe(32)
    monitoring = secrets.token_urlsafe(32)
    monkeypatch.setenv("AUTOGUARD_API_MODE", "protected")
    monkeypatch.setenv("AUTOGUARD_PREDICTION_KEY_SHA256", digest(prediction))
    monkeypatch.setenv("AUTOGUARD_MONITORING_KEY_SHA256", digest(monitoring))
    with TestClient(app) as client:
        response = client.post(
            "/predict", json=telemetry_payload, headers=headers(prediction)
        )
        assert response.status_code == 200
        assert prediction not in response.text
        assert (
            prediction not in client.get("/metrics", headers=headers(monitoring)).text
        )
    assert prediction not in caplog.text
    assert monitoring not in caplog.text


def test_protected_startup_rejects_missing_credentials(monkeypatch):
    monkeypatch.setenv("AUTOGUARD_API_MODE", "protected")
    monkeypatch.delenv("AUTOGUARD_PREDICTION_KEY_SHA256", raising=False)
    monkeypatch.delenv("AUTOGUARD_MONITORING_KEY_SHA256", raising=False)
    with pytest.raises(ValueError, match="requires two"):
        with TestClient(app):
            pass


def test_missing_policy_fails_closed(telemetry_payload):
    del app.state.security_policy
    client = TestClient(app)
    assert client.post("/predict", json=telemetry_payload).status_code == 503
    assert client.get("/metrics").status_code == 503
