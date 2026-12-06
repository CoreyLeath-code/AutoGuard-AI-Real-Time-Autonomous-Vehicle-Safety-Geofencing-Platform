from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter("api_requests_total", "Total API Requests")
INFERENCE_LATENCY = Histogram("inference_latency_seconds", "Model inference latency")
GEOFENCE_VIOLATIONS = Counter("geofence_violations_total", "Geofence breach events")
FATIGUE_ALERTS = Counter("fatigue_alerts_total", "Driver fatigue alerts")
DRIFT_EVENTS = Counter("drift_events_total", "Detected data drift events")


# Bounded HTTP labels; keep legacy counters for compatibility.
HTTP_REQUESTS = Counter(
    "autoguard_http_requests_total",
    "Completed HTTP requests",
    ["route", "status_class"],
)
HTTP_DURATION = Histogram(
    "autoguard_http_request_duration_seconds",
    "HTTP response creation duration, excluding body streaming",
    ["route", "status_class"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

# Initialize the eligible prediction series, including zero errors.
for status in ("2xx", "5xx"):
    HTTP_REQUESTS.labels("predict", status)
    HTTP_DURATION.labels("predict", status)
