# Phase 9A — Protected HTTP performance experiment

The dedicated workflow builds the CPU API image from the tested commit,
runs it on loopback with a two-CPU and 1 GiB container limit, and uses
independent synthetic prediction and monitoring credentials. Rate limits
are deliberately raised to 100000 requests/minute for the test only;
tracing is off. No real vehicle data or external target is involved.

After 20 unmeasured sequential warm-up requests, the harness sends 512
requests per stage at concurrency 1, 8 and 32, using pooled HTTP connections.
Each worker sends its next request after its previous response (closed loop).
It records every response status and latency, including transport errors,
and validates the expected synthetic prediction result. Throughput is
successful responses divided by wall-clock duration. p50/p95/p99 are
nearest-rank percentiles of successful requests, with failures separately
reported and gated. Process CPU counter deltas and before/after RSS
snapshots come from the authenticated Prometheus endpoint. CPU utilization
is approximate because scrape overhead is outside the timed window.
RSS snapshots are not peak memory, and process usage is not container-wide
usage. Raw samples, environment, dependencies, image ID and source commit
are saved as CI artifacts.

Initial absolute CI regression budgets, not achieved measurements:

- Zero failed or invalid responses at each stage.
- Successful-request p99 at most 1000 ms at each stage.
- At least 20 successful requests/s at concurrency 8 and 32.
- Before/after process RSS at most 512 MiB.

Failure causes a nonzero exit after writing the report. If a process metrics
scrape fails or the CPU counter resets during a stage, the report preserves
request samples, marks unavailable measurements as null, and fails the gate. These deliberately
broad smoke budgets are not production SLOs or a historical baseline.
Hosted-runner contention, CPU model and client overhead can change results;
collect repeated comparable measurements before tightening budgets or
claiming a relative speedup. Closed-loop tests do not measure open-loop
queue buildup or coordinated omission. No GPU, Kubernetes network,
Kafka throughput, sustained traffic or cloud capacity is measured here.

For a separately started local protected API, use:

```bash
python -m pip install ".[test]"
python -m scripts.benchmark_http_api --url http://127.0.0.1:18081 \
  --prediction-token-file /trusted/path/prediction.token \
  --monitoring-token-file /trusted/path/monitoring.token \
  --commit "$(git rev-parse HEAD)" --output research-artifacts/http/report.json
```

Only explicit loopback HTTP origins are accepted by the benchmark.
The legacy optional Locust profile now uses the current request schema
and can send a prediction bearer token supplied via an environment
variable. Run it only against an isolated authorized development target.
Phase 9B covers controlled failure and recovery experiments.
