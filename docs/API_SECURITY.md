# Phase 7A — Service authentication and admission control

The HTTP simulation API retains local mode for isolated, loopback-only
development. Local mode is unauthenticated. Do not expose it to untrusted
networks. Protected mode is opt-in and refuses startup unless both distinct
credential digests and a valid rate limit are configured. Invalid modes and
credentials supplied in local mode also fail configuration validation.

| Endpoint | Protected mode |
|---|---|
| POST /predict | Prediction service credential |
| GET /metrics | Monitoring service credential |
| GET /health, /health/live, /health/ready | Unauthenticated probes |

Generate independent random tokens (at least 32 bytes of entropy) using
a trusted secret manager or Python secrets.token_urlsafe(32). Store raw
tokens in the calling service's secret manager. Compute SHA-256 hex digests
locally and supply them to the API through a deployment secret reference.
Never put raw tokens into Git, logs, URLs, command history or example files.
Use TLS when communicating outside loopback. Example configuration names:

- AUTOGUARD_API_MODE=protected
- AUTOGUARD_PREDICTION_KEY_SHA256 (64 lowercase hex characters)
- AUTOGUARD_MONITORING_KEY_SHA256 (different digest)
- AUTOGUARD_PREDICTION_RPM=60 (allowed range 1–100000)

Send the raw token as an Authorization: Bearer header. Digests are compared
using constant-time comparison. Unknown/missing credentials return 401,
valid credentials for the wrong role return 403, and admitted prediction
requests beyond the per-process fixed window return 429 with Retry-After.
The window is anchored to policy creation or the first request after expiry;
a lock prevents races. Denied credentials do not consume the prediction
quota. Auth is enforced by route dependencies, before computation, not before
HTTP body parsing. Health endpoints remain public; OpenAPI metadata remains
public and is not a credential. Rotate credentials by replacing the digest
and restarting; there is no overlapping rotation or revocation service.

Run regression tests:

```bash
python -m pip install ".[test]"
PYTHONPATH=. pytest tests/test_api_security.py
```

This is service-level shared-token role separation, not OAuth/OIDC, user
RBAC or tenant isolation. Limits are per process, not distributed; fixed
windows permit bursts near boundaries. The local dashboard and monitoring
Compose environment remain local-mode demonstrations. Protected-mode
Prometheus scraping needs its separate monitoring token configured via a
secret-backed authorization.credentials_file. No credentials are bundled.

## Phase 7B — Request and deployment hardening

POST /predict accepts at most 16 KiB, counting the actual ASGI body even
without Content-Length. Invalid or mismatched lengths return 400, oversize
returns 413, unsupported content encoding returns 415 and body read timeout
returns 408. The middleware buffers only the bounded body before parsing.
Prediction validation rejects extra fields, nonfinite numbers, coerced
numeric strings/booleans and vehicle identifiers over 128 characters.
Validation responses are generic 422 errors without echoing payload data.
These controls do not replace upstream connection/header limits, request
timeouts, concurrency limits or DDoS protection.

For mounted secrets, set AUTOGUARD_PREDICTION_KEY_SHA256_FILE and
AUTOGUARD_MONITORING_KEY_SHA256_FILE to files containing only the respective
64-character digests. Do not configure both nonempty direct and file
sources for one role. Missing or malformed files fail startup. Raw tokens
remain in caller secret stores. Never log them or place them in chart values.

For rotation, generate a new random token and digest, update the API secret
and caller secret through an approved secret manager, restart the API,
verify old-token rejection and new-token acceptance, then retire the old
credential. Schedule a coordinated maintenance window: mixed old/new
replicas can reject requests during rolling rotation. No zero-downtime
overlap or centralized revocation is implemented.

The Helm chart now defaults to no ingress. Protected mode mounts an existing
Secret with keys prediction and monitoring as read-only digest files. Set
apiSecurity.protected=true and apiSecurity.digestSecretName to that Secret;
use a new image built from this revision or later (the old release image
does not enforce these controls). Ingress requires protected mode and TLS
configuration at render time. TLS termination and cluster network controls
still require deployment verification. Protected Prometheus scraping needs
a separate raw monitoring token configured securely, not the digest.

The advanced security workflow runs adversarial API tests, audits the
installed test and observability dependency environment and validates
positive and negative Helm rendering. Core and tracing checkout steps
no longer retain Git credentials. Full dependency locking, immutable
action and image digest pinning, production TLS, identity provider
integration, distributed admission and live cloud deployment remain
outstanding. No vehicle-control or safety authorization is provided.
