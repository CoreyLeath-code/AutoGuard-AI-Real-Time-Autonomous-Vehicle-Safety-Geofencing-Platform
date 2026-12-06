"""FastAPI middleware: structured JSON logging and global error handling."""

import json
import logging
import time
import uuid

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from libs.monitoring.prometheus_metrics import HTTP_DURATION, HTTP_REQUESTS
from libs.monitoring.tracing import finish_span, request_span, trace_fields

logger = logging.getLogger("autoguard.api")


_ROUTES = {
    ("POST", "/predict"): "predict",
    ("GET", "/health"): "health",
    ("GET", "/health/live"): "live",
    ("GET", "/health/ready"): "ready",
    ("GET", "/metrics"): "metrics",
}


def request_route(request: Request) -> str:
    return _ROUTES.get((request.method, request.url.path), "other")


def status_class(code: int) -> str:
    return f"{code // 100}xx" if 100 <= code <= 599 else "other"


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger to emit structured JSON lines."""
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(message)s",
    )

    class _JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            payload = {
                "ts": self.formatTime(record, self.datefmt),
                "level": record.levelname,
                "logger": record.name,
                "msg": record.getMessage(),
            }
            if record.exc_info:
                payload["exc"] = self.formatException(record.exc_info)
            return json.dumps(payload)

    for handler in logging.root.handlers:
        handler.setFormatter(_JsonFormatter())


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every request/response with timing and a correlation ID."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())
        start = time.perf_counter()
        route = request_route(request)

        provider = getattr(request.app.state, "tracer_provider", None)
        with request_span(provider, request.headers, route) as span:
            correlation = trace_fields(span)
            request.state.trace_fields = correlation
            logger.info(
                json.dumps(
                    {
                        "event": "request_started",
                        "request_id": request_id,
                        "route": route,
                        **correlation,
                    }
                )
            )
            code = 500
            try:
                response: Response = await call_next(request)
                code = response.status_code
            finally:
                elapsed = time.perf_counter() - start
                if route != "metrics":
                    HTTP_REQUESTS.labels(route, status_class(code)).inc()
                    HTTP_DURATION.labels(route, status_class(code)).observe(elapsed)
                finish_span(span, code)
                logger.info(
                    json.dumps(
                        {
                            "event": "request_finished",
                            "request_id": request_id,
                            "route": route,
                            "status_code": code,
                            "duration_ms": round(elapsed * 1000, 2),
                            **correlation,
                        }
                    )
                )
            response.headers["X-Request-ID"] = request_id
            return response


class GlobalExceptionMiddleware(BaseHTTPMiddleware):
    """Catch unhandled exceptions and return a structured 500 response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        try:
            return await call_next(request)
        except Exception:
            logger.error(
                json.dumps(
                    {
                        "event": "unhandled_exception",
                        "route": request_route(request),
                        **getattr(request.state, "trace_fields", {}),
                    }
                )
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error"},
            )
