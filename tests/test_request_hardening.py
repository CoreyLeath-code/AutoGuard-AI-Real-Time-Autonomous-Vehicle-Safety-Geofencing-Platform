"""Adversarial tests for the small JSON request and digest-file contract."""

import asyncio
import hashlib
import json
import secrets

import pytest
from fastapi import HTTPException

from services.api.request_limits import MAX_BODY_BYTES, PredictionBodyLimit
from services.api.security import SecurityPolicy, read_digest


@pytest.mark.parametrize(
    "extra",
    [
        {"speed": "10"},
        {"speed": True},
        {"lat": "40"},
        {"lat": True},
        {"vehicle_id": "x" * 129},
        {"unexpected": "private-marker"},
    ],
)
def test_invalid_telemetry_is_sanitized(api_client, telemetry_payload, extra):
    result = api_client.post("/predict", json={**telemetry_payload, **extra})
    assert result.status_code == 422
    assert result.json() == {"detail": "Invalid telemetry"}


def test_nonfinite_and_invalid_json(api_client):
    for body in (
        '{"lat":40,"lon":-83,"speed":NaN,"vehicle_id":"sim"}',
        '{"lat":40,"lon":-83,"speed":1e999,"vehicle_id":"sim"}',
        '{"private-marker":',
    ):
        result = api_client.post(
            "/predict", content=body, headers={"Content-Type": "application/json"}
        )
        assert result.status_code == 422
        assert result.json() == {"detail": "Invalid telemetry"}


def test_body_limit_and_compressed_input(api_client, telemetry_payload):
    valid = json.dumps(telemetry_payload).encode()
    padding = b" " * (MAX_BODY_BYTES - len(valid))
    response = api_client.post(
        "/predict",
        content=valid + padding,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 200
    result = api_client.post("/predict", content=valid + padding + b" ")
    assert result.status_code == 413
    assert result.headers["X-Request-ID"]
    response = api_client.post(
        "/predict", content=valid, headers={"Content-Encoding": "gzip"}
    )
    assert response.status_code == 415


@pytest.mark.parametrize(
    "headers, chunks, expected",
    [
        ([], [b"x" * 9000, b"y" * 9000], 413),
        ([(b"content-length", b"1")], [b"xx"], 400),
        ([(b"content-length", b"-1")], [b"x"], 400),
        ([(b"content-length", b"1"), (b"content-length", b"1")], [b"x"], 400),
        ([], [b"a", b"b"], 204),
    ],
)
def test_asgi_body_framing(headers, chunks, expected):
    messages = [
        {"type": "http.request", "body": chunk, "more_body": i < len(chunks) - 1}
        for i, chunk in enumerate(chunks)
    ]
    sent = []
    accepted = []

    async def receive():
        return messages.pop(0)

    async def send(message):
        sent.append(message)

    async def downstream(scope, receive, send):
        accepted.append((await receive())["body"])
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    scope = {"type": "http", "method": "POST", "path": "/predict", "headers": headers}
    asyncio.run(PredictionBodyLimit(downstream)(scope, receive, send))
    assert sent[0]["status"] == expected
    assert accepted == ([b"ab"] if expected == 204 else [])


def test_digest_file_configuration(tmp_path, monkeypatch):
    name = "AUTOGUARD_PREDICTION_KEY_SHA256"
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    path = tmp_path / "digest"
    path.write_text(digest + "\n")
    monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(name + "_FILE", str(path))
    assert read_digest(name) == digest
    monkeypatch.setenv(name, digest)
    with pytest.raises(ValueError, match="one digest source"):
        read_digest(name)
    monkeypatch.delenv(name)
    path.write_text("invalid")
    with pytest.raises(ValueError, match="Invalid credential digest file"):
        read_digest(name)
    path.unlink()
    with pytest.raises(ValueError, match="unreadable"):
        read_digest(name)


def test_rotation_replaces_old_credential():
    old = secrets.token_urlsafe(32)
    new = secrets.token_urlsafe(32)
    monitoring = secrets.token_urlsafe(32)
    old_digest = hashlib.sha256(old.encode()).hexdigest()
    new_digest = hashlib.sha256(new.encode()).hexdigest()
    monitor_digest = hashlib.sha256(monitoring.encode()).hexdigest()
    SecurityPolicy("protected", old_digest, monitor_digest).authorize(old, "prediction")
    rotated = SecurityPolicy("protected", new_digest, monitor_digest)
    rotated.authorize(new, "prediction")
    with pytest.raises(HTTPException) as exc:
        rotated.authorize(old, "prediction")
    assert exc.value.status_code == 401
