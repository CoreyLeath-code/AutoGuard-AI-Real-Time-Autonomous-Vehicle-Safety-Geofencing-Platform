import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, ConfigDict, Field
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import request_validation_exception_handler

from .config import settings
from .geofence import check_geofence
from .request_limits import PredictionBodyLimit
from .security import SecurityPolicy, require_monitoring, require_prediction
from .middleware import (
    GlobalExceptionMiddleware,
    RequestLoggingMiddleware,
    configure_logging,
)
from libs.monitoring.prometheus_metrics import (
    REQUEST_COUNT as request_counter,
    INFERENCE_LATENCY,
)

from libs.monitoring.tracing import computation_span, create_provider, finish_span

configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Expose readiness only while this process is accepting application traffic."""
    application.state.security_policy = SecurityPolicy.from_environment()
    provider = create_provider()
    application.state.tracer_provider = provider
    application.state.accepting_traffic = True
    try:
        yield
    finally:
        application.state.accepting_traffic = False
        application.state.tracer_provider = None
        if provider is not None:
            await asyncio.to_thread(provider.shutdown)


app = FastAPI(
    title="AutoGuard AI",
    description="Geofence prototype and telemetry API",
    version="0.1.0",
    lifespan=lifespan,
)
# Keep import-time and test-client behavior deterministic when lifespan is not entered.
app.state.accepting_traffic = True
app.state.tracer_provider = None
app.state.security_policy = SecurityPolicy.from_environment()

# Register middleware (outermost first)
app.add_middleware(PredictionBodyLimit)
app.add_middleware(GlobalExceptionMiddleware)
app.add_middleware(RequestLoggingMiddleware)

_START_TIME = time.time()


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class TelemetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    lat: float = Field(..., ge=-90, le=90, strict=True, description="Vehicle latitude")
    lon: float = Field(
        ..., ge=-180, le=180, strict=True, description="Vehicle longitude"
    )
    speed: float = Field(0.0, ge=0, strict=True, description="Vehicle speed in m/s")
    vehicle_id: str = Field(
        ..., min_length=1, max_length=128, description="Unique vehicle identifier"
    )


@app.exception_handler(RequestValidationError)
async def sanitize_validation(request: Request, exc: RequestValidationError):
    if request.method == "POST" and request.url.path == "/predict":
        return JSONResponse(status_code=422, content={"detail": "Invalid telemetry"})
    return await request_validation_exception_handler(request, exc)


class PredictionResponse(BaseModel):
    vehicle_id: str
    geofence_valid: bool
    latency_ms: float


class HealthResponse(BaseModel):
    status: str
    uptime_seconds: float


# ---------------------------------------------------------------------------
# Health endpoints (used by Kubernetes liveness / readiness / startup probes)
# ---------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse, tags=["health"])
@app.get("/health/live", response_model=HealthResponse, tags=["health"])
async def liveness():
    """Kubernetes liveness probe – confirms the process is alive."""
    return HealthResponse(
        status="alive",
        uptime_seconds=round(time.time() - _START_TIME, 2),
    )


@app.get("/health/ready", response_model=HealthResponse, tags=["health"])
async def readiness():
    """Report whether this process should receive application traffic."""
    if not app.state.accepting_traffic:
        return PlainTextResponse(
            "draining",
            status_code=503,
            headers={"Retry-After": "5"},
        )
    return HealthResponse(
        status="ready",
        uptime_seconds=round(time.time() - _START_TIME, 2),
    )


# ---------------------------------------------------------------------------
# Prometheus metrics scrape endpoint
# ---------------------------------------------------------------------------


@app.get(
    "/metrics",
    response_class=PlainTextResponse,
    tags=["observability"],
    dependencies=[Depends(require_monitoring)],
)
async def metrics():
    """Expose Prometheus metrics for scraping by a Prometheus server."""
    return PlainTextResponse(
        content=generate_latest().decode("utf-8"),
        media_type=CONTENT_TYPE_LATEST,
    )


# ---------------------------------------------------------------------------
# Inference endpoint
# ---------------------------------------------------------------------------


@app.post(
    "/predict",
    response_model=PredictionResponse,
    tags=["inference"],
    dependencies=[Depends(require_prediction)],
)
async def predict(body: TelemetryRequest, request: Request):
    """Evaluate synthetic telemetry against the configured offline radius.

    This is a simulation predicate, not a vehicle-control interface.
    """
    start_time = time.perf_counter()
    request_counter.inc()
    provider = getattr(request.app.state, "tracer_provider", None)
    with computation_span(provider) as span:
        try:
            geofence_valid = await asyncio.to_thread(check_geofence, body.lat, body.lon)
        except Exception as exc:
            finish_span(span, 502)
            raise HTTPException(
                status_code=502, detail="Geofence check failed"
            ) from exc
    latency_s = time.perf_counter() - start_time
    INFERENCE_LATENCY.observe(latency_s)
    latency_ms = round(latency_s * 1000, 3)
    return PredictionResponse(
        vehicle_id=body.vehicle_id,
        geofence_valid=geofence_valid,
        latency_ms=latency_ms,
    )
