"""Opt-in OpenTelemetry tracing; no SDK setup or network access on import."""

import os
from contextlib import contextmanager
from typing import Any


def create_provider() -> Any:
    if os.getenv("AUTOGUARD_TRACING", "0") != "1":
        return None
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(
        resource=Resource.create(
            {"service.name": os.getenv("OTEL_SERVICE_NAME", "autoguard-api")}
        )
    )
    exporter = OTLPSpanExporter(timeout=3)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider


@contextmanager
def request_span(provider: Any, headers: Any, route: str):
    if provider is None or route == "metrics":
        yield None
        return
    from opentelemetry.trace import SpanKind
    from opentelemetry.trace.propagation.tracecontext import (
        TraceContextTextMapPropagator,
    )

    parent = TraceContextTextMapPropagator().extract(headers)
    tracer = provider.get_tracer("autoguard.api")
    with tracer.start_as_current_span(
        f"http.{route}",
        context=parent,
        kind=SpanKind.SERVER,
        attributes={"autoguard.route": route},
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        yield span


@contextmanager
def computation_span(provider: Any):
    if provider is None:
        yield None
        return
    tracer = provider.get_tracer("autoguard.api")
    with tracer.start_as_current_span(
        "geofence.evaluate", record_exception=False, set_status_on_exception=False
    ) as span:
        yield span


def trace_fields(span: Any) -> dict[str, str]:
    if span is None:
        return {}
    context = span.get_span_context()
    if not context.is_valid:
        return {}
    return {
        "trace_id": f"{context.trace_id:032x}",
        "span_id": f"{context.span_id:016x}",
    }


def finish_span(span: Any, code: int) -> None:
    if span is not None:
        from opentelemetry.trace import Status, StatusCode

        span.set_attribute("http.response.status_code", code)
        if code >= 500:
            span.set_status(Status(StatusCode.ERROR))


def trace_request() -> None:
    """Retained legacy entry point; no global tracer or console exporter."""
    return None
