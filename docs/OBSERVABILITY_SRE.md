# Phase 6A — API observability and proposed SLOs

The prototype emits bounded HTTP route and status-class labels. The route
names are predict, health, live, ready and other; metrics scrapes are excluded.
No vehicle identifiers, coordinates, query parameters or arbitrary paths
are used as metric labels. Existing legacy counters remain for compatibility.
HTTP durations include response creation, not streamed response completion.
This service uses one process per replica; a multiworker registry and
distributed tracing are not established by this change.

## Proposed service objectives (not measured commitments)

| SLI | Proposed 30-day target | Denominator |
|---|---|---|
| Prediction availability | 99% successful | HTTP 2xx + 5xx POST /predict |
| Prediction latency | 95% within 250 ms | Successful POST /predict |

Client errors, redirects and health/scrape traffic are excluded. No eligible
traffic means no availability estimate, not 100% success. Scrape outages
are separately observable; the request-based SLI cannot measure requests
that never reach this process. These objectives are experimental targets
only, not measured availability or vehicle timing guarantees.

The dashboard aggregates counters and histogram buckets across instances,
using rate/increase before aggregation. The alert rules use an illustrative
5% error ratio over five minutes (at least ten eligible requests), p99
above 500 ms (at least ten successful requests), and failed scrapes. These
are operational thresholds, not multiwindow error-budget burn alerts.
Unwired model/fatigue/drift and external Kubernetes alerts are removed from
the prototype rules rather than pretending they are functional. Cluster
alerts need separate kube-state-metrics and cAdvisor integration.

## Reproduce and respond

Run the API as described in the README. The provided Prometheus config
expects an API reachable as api:8000; change the target for a local host.
Import the dashboard into Grafana and select the Prometheus data source.
The dedicated workflow checks the config and alert scenarios with promtool
and tests actual API metric emission. Live Prometheus/Grafana deployment
and notification delivery are not verified by these tests.

For high errors inspect status-class rates, application logs and recent
changes. For high latency compare successful request counts, histogram
quantiles and CPU saturation before changing capacity. For scrape failures
check the target network, readiness and Prometheus configuration. Verify
recovery using fresh samples. Treat zero traffic or missing metrics as
insufficient evidence. Never use these alerts for vehicle-control decisions.

Phase 6B: optional OpenTelemetry SDK/exporter lifecycle, trace context
propagation, trace/log correlation, collector integration, and validated
local monitoring stack. No alert receiver or paging service is configured.
