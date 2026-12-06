"""Explicit service credentials and bounded per-process admission control."""

import hashlib
import hmac
import math
import os
import re
import threading
import time
from collections.abc import Callable
from typing import Annotated
from pathlib import Path

from fastapi import HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)
_TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}")
_DIGEST = re.compile(r"[0-9a-f]{64}")


def read_digest(name: str) -> str:
    value = os.getenv(name, "")
    filename = os.getenv(f"{name}_FILE", "")
    if not filename:
        return value
    if value:
        raise ValueError("Configure only one digest source per role")
    try:
        with Path(filename).open("r", encoding="ascii") as stream:
            value = stream.read(257)
    except (OSError, UnicodeError):
        raise ValueError("Credential digest file unreadable") from None
    if len(value) > 256 or not _DIGEST.fullmatch(value.strip()):
        raise ValueError("Invalid credential digest file")
    return value.strip()


class SecurityPolicy:
    """Two service roles, one credential per role, no user identity claims."""

    def __init__(
        self,
        mode: str,
        prediction_digest: str = "",
        monitoring_digest: str = "",
        requests_per_minute: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ):
        if mode not in ("local", "protected"):
            raise ValueError("Invalid API security mode")
        if not 1 <= requests_per_minute <= 100000:
            raise ValueError("Invalid prediction rate limit")
        if mode == "protected":
            if not all(
                _DIGEST.fullmatch(value)
                for value in (prediction_digest, monitoring_digest)
            ):
                raise ValueError("Protected mode requires two SHA-256 digests")
            if hmac.compare_digest(prediction_digest, monitoring_digest):
                raise ValueError("Service role credentials must be distinct")
        elif prediction_digest or monitoring_digest:
            raise ValueError("Credentials configured in local mode")
        self.mode = mode
        self._prediction_digest = prediction_digest
        self._monitoring_digest = monitoring_digest
        self._limit = requests_per_minute
        self._clock = clock
        self._lock = threading.Lock()
        self._start = clock()
        self._count = 0

    @classmethod
    def from_environment(cls):
        return cls(
            os.getenv("AUTOGUARD_API_MODE", "local"),
            read_digest("AUTOGUARD_PREDICTION_KEY_SHA256"),
            read_digest("AUTOGUARD_MONITORING_KEY_SHA256"),
            int(os.getenv("AUTOGUARD_PREDICTION_RPM", "60")),
        )

    def authorize(self, token: str | None, role: str) -> None:
        if role not in ("prediction", "monitoring"):
            raise RuntimeError("Unknown service role")
        if self.mode == "local":
            return
        if token is None or not _TOKEN.fullmatch(token):
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        prediction = hmac.compare_digest(digest, self._prediction_digest)
        monitoring = hmac.compare_digest(digest, self._monitoring_digest)
        if not (prediction or monitoring):
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if (role == "prediction" and not prediction) or (
            role == "monitoring" and not monitoring
        ):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        if role == "prediction":
            self._admit_prediction()

    def _admit_prediction(self) -> None:
        with self._lock:
            now = self._clock()
            if now - self._start >= 60:
                self._start = now
                self._count = 0
            if self._count >= self._limit:
                retry = max(1, math.ceil(60 - (now - self._start)))
                raise HTTPException(
                    status_code=429,
                    detail="Prediction rate limit exceeded",
                    headers={"Retry-After": str(retry)},
                )
            self._count += 1


def active_policy(request: Request) -> SecurityPolicy:
    policy = getattr(request.app.state, "security_policy", None)
    if not isinstance(policy, SecurityPolicy):
        raise HTTPException(status_code=503, detail="Security policy unavailable")
    return policy


def require_prediction(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> None:
    policy = active_policy(request)
    policy.authorize(credentials.credentials if credentials else None, "prediction")


def require_monitoring(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> None:
    policy = active_policy(request)
    policy.authorize(credentials.credentials if credentials else None, "monitoring")
