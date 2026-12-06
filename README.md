# AutoGuard-AI

<!-- portfolio-lifecycle-badges:start -->
[![Latest release](https://img.shields.io/github/v/release/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform?display_name=tag&sort=semver)](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/releases/latest)
[![Lifecycle documentation](https://img.shields.io/badge/lifecycle-documented-2563eb)](#ownership-promotion-and-operational-lifecycle)
[![Maintainer](https://img.shields.io/badge/maintainer-Corey%20Leath-111827)](https://github.com/CoreyLeath-code)
<!-- portfolio-lifecycle-badges:end -->

[![CI](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform?display_name=tag&sort=semver)](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/releases)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f)](LICENSE)
[![Scope: prototype](https://img.shields.io/badge/scope-prototype%20%2F%20simulation%20only-6b7280)](#safety-and-intended-use)

AutoGuard-AI is a Python prototype containing a radius-geofence implementation, a telemetry API, benchmark fixtures, and related research/development components. The release package is `autoguard-ai` and supports Python 3.11–3.12.

> **Safety boundary:** this is not an autonomous-vehicle safety system. It has not been validated on a vehicle, connected to actuators or braking hardware, shown to meet real-time requirements, or developed as a safety-certified product. Do not use it to make a safety-critical vehicle-control decision.

## What is implemented

| Area | Current behavior | Explicitly not established |
|---|---|---|
| Geometry | In-memory Haversine great-circle distance and inclusive radius predicate | Polygon, road-aware, or uncertainty-aware containment |
| API | FastAPI request validation, health/readiness endpoints, Prometheus metrics | Vehicle integration, safety authorization, or availability SLO |
| API geofence adapter | Deterministic local radius check using configured coordinates | Vehicle safety, polygon containment, or GPS uncertainty handling |
| Supervisor | Mock demonstration rules | Collision avoidance, braking, or hardware control |
| Benchmarks | Geometry microbenchmarks and local protected HTTP load tests | Cloud capacity, vehicle timing or production SLOs |

The formal radius predicate is `inside(point, centre, radius) = distance(point, centre) <= radius`, where `distance` is Haversine great-circle distance using an Earth-radius constant of 6,371,000 metres. See [the implementation](libs/geofence/google_maps_geofence.py), [geometry tests](tests/test_geofence_unit.py), and [mathematical foundations](docs/MATHEMATICAL_FOUNDATIONS.md).

## Quickstart

Clone the repository and check out the reviewed source for the roadmap experiments. Older tags may not include these features; use the exact commit recorded in each evidence report for historical reproduction:

```bash
git clone https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform.git
cd AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform
git checkout main
python3.11 -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
```

Run the verified test suite and start the local API:

```bash
PYTHONPATH=. pytest tests --ignore=tests/benchmarks --cov=. --cov-fail-under=85
PYTHONPATH=. uvicorn services.api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, verify the non-safety health contract:

```bash
curl http://127.0.0.1:8000/health/ready
curl http://127.0.0.1:8000/metrics
```

The `/predict` endpoint validates telemetry fields and evaluates the configured radius locally. It is not a vehicle-control interface.

## Synthetic telemetry streaming

See [the streaming guide](docs/telemetry-streaming.md) for the versioned Kafka schema, local SQLite replay journal, metadata-only rejection topic, and isolated broker test. These are simulation-only components, not vehicle-safety features.

## Reproducible AI research

The CPU logistic regression experiment learns an artificial signal from seeded synthetic data and evaluates a separate holdout. See the [model card](docs/MODEL_CARD_SYNTHETIC_BASELINE.md) for commands, evidence and limitations. CI publishes measured evaluation artifacts; this does not validate driver fatigue, perception, or vehicle safety.

The optional [CNN, LSTM and Vision Transformer research pipeline](docs/MODEL_CARD_NEURAL_RESEARCH.md) trains three architectures on artificial patterns, verifies checkpoint reloads and publishes evaluation evidence through a dedicated CPU workflow. These results are not real-world model validation.

## Offline scenario verification

The [scenario verification harness](docs/SCENARIO_VERIFICATION.md) exercises prescribed synthetic radius trajectories, bounded position uncertainty, missing and malformed observations, and stale or repeated telemetry. The spatial campaign adds independent spherical-distance checks, bounded two-dimensional correlated noise and recovery after injected faults. CI produces reproducible evidence. It is not a driving dynamics simulator or vehicle safety validation.

## Native CPU research

The [native radius research backend](docs/NATIVE_RADIUS_RESEARCH.md) adds an optional C++17 batch distance implementation, explicit Python fallback, numerical parity tests and measured microbenchmark artifacts. It is independent of the API and does not establish CUDA or vehicle-safety validation.

The optional [CUDA research backend](docs/CUDA_RESEARCH.md) adds a GPU radius batch path, explicit CPU fallback and a hardware-dependent parity and benchmark harness. GPU verification is not established by ordinary CPU CI.

## API observability and SRE

See [observability and SRE](docs/OBSERVABILITY_SRE.md) for bounded HTTP metrics, proposed availability and latency objectives, dashboard queries, operational rules and verification commands. Targets are not measured service guarantees. The optional tracing and local monitoring stack includes OTLP HTTP export, trace-log correlation and dedicated integration checks; production deployment and durable tracing remain unverified.

## API security

See [API security](docs/API_SECURITY.md) for opt-in protected mode, distinct prediction and monitoring credentials, per-process admission limits and regression tests. Default local mode is unauthenticated and must remain isolated. Request body limits, sanitized validation errors, mounted digest files and protected Helm configuration add defense in depth; protected mode is not a substitute for verified TLS or centralized identity management.

## Cloud deployment

See [cloud deployment](docs/CLOUD_DEPLOYMENT.md) for the private EKS and immutable ECR infrastructure contract, managed CPU nodes, Terraform mock plans and protected digest-pinned Helm deployment. The local Kubernetes CI workflow builds CPU images, checks live HPA metrics, exercises protected Helm upgrades and rollback, and retains evidence. No AWS resources are provisioned by CI; cloud-specific verification remains separate.

## HTTP performance engineering

See [HTTP performance](docs/HTTP_PERFORMANCE.md) for concurrent protected API load testing, measured successful throughput, p50/p95/p99 latency, process CPU/RSS and initial CI regression budgets. Results are generated from actual CI runs, not prefilled estimates or production capacity claims.

## Resilience engineering

See [resilience experiments](docs/RESILIENCE.md) for controlled broker interruption, persistent replay and duplicate-event prevention, protected API crash/restart under concurrent traffic, measured recovery intervals and CI evidence. These are isolated single-instance experiments, not production high-availability or safety guarantees.

## Engineering ownership and verified evidence

The [engineering evidence register](docs/ENGINEERING_EVIDENCE.md) links commit-specific CI results, measured HTTP and recovery results, roadmap boundaries and remaining promotion risks. See the [system architecture](docs/architecture.md), [decision records](docs/DECISIONS.md) and [operational runbooks](docs/OPERATIONS.md) for maintenance, rollback, incident response and cost planning. This is a research portfolio, not an operating vehicle safety service.

## Installable package

The core distribution deliberately does **not** compile CUDA code or install Torch. This keeps the prototype package installable on ordinary CPU development hosts.

```bash
python -m pip install .
python -m pip install ".[test]"   # test and benchmark dependencies
python -m pip install ".[full]"   # optional dashboard, ML, streaming, and experiment dependencies
```

Build and inspect the same artifacts published by the release workflow:

```bash
python -m pip install build twine
python -m build
python -m twine check dist/*
sha256sum dist/*
```

The release workflow uploads the source distribution, universal wheel, checksum manifest, JUnit test result, coverage report, and GitHub build provenance attestation. Verify a downloaded artifact with the release `SHA256SUMS` file before use.

Tag release workflows also attempt to publish the API and dashboard images to GitHub Container Registry as `ghcr.io/coreyleath-code/autoguard-api:<tag>` and `ghcr.io/coreyleath-code/autoguard-dashboard:<tag>`. These images are prototype development artifacts, not approved vehicle-deployment images.

## Reproducibility and evidence

Release evidence is evidence for the tagged source and environment only; it is not performance, safety, accuracy, or vehicle-validation evidence.

| Evidence | How it is produced | Where to inspect it |
|---|---|---|
| Unit/integration tests | `PYTHONPATH=. pytest tests --ignore=tests/benchmarks --cov=. --cov-fail-under=85` | Release `pytest-results.xml` and `coverage.xml` |
| Package integrity | `python -m build && python -m twine check dist/*` | Release wheel/source archive and `SHA256SUMS` |
| Build provenance | GitHub Actions attestation on release distributions | GitHub release attestation |
| Geometry microbenchmarks | `pytest tests/benchmarks/test_geofence_benchmark.py --benchmark-only --benchmark-json=benchmarks/latest.json` | Generated raw JSON; no numeric result is committed as a product claim |

The exact release gate, local-validation notes, verification procedure, and current limits are in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md). The [verification scope](docs/VERIFICATION_SCOPE.md) defines claims that must remain `NOT IMPLEMENTED` until code and tests exist.

The historical release-readiness assessment is in [docs/AUDIT_2026-08-21.md](docs/AUDIT_2026-08-21.md). The current [v0.2.0 release preparation](docs/RELEASE_PREPARATION.md) records the completed roadmap, candidate checks and remaining blockers. Version metadata in main is not proof that a new tag has been published.

`metrics.py` produces synthetic demonstration data (random samples, sleeps, and hard-coded values). It is not benchmark, quality, or safety evidence.

## Architecture

```text
telemetry request
      |
      v
FastAPI validation ──> async thread offload ──> local radius predicate
      |                                                   |
      +--> health / readiness / Prometheus metrics         +--> boolean response

independent: Haversine distance + radius predicate <── geometry unit tests / microbenchmarks
```

See [docs/architecture.md](docs/architecture.md) for component-level detail. Infrastructure manifests, Docker files, ML experiments, and dashboards are development assets; their presence does not establish a production deployment or safety capability.

## Configuration and data handling

Copy `.env.example` and set only the values needed for local development. Never commit `.env`, API keys, kubeconfigs, private certificates, or generated datasets. The current API reads geofence centre/radius, logging, and optional service endpoints from environment variables; see [services/api/config.py](services/api/config.py).

The project includes synthetic model cards, not validated real-world datasets. A formal privacy assessment, production retention policy and vehicle-data authorization remain absent. Treat telemetry as potentially sensitive and keep it out of issue text, logs, and public artifacts.

## Safety and intended use

Permitted use is local development, code review, experimentation, and simulation/research with appropriate controls. Excluded use includes vehicle control, braking decisions, claims of real-time operation, safety certification, and claims of geofence/perception quality without independent evidence.

Known limitations include spherical-radius-only HTTP geometry, no integrated GPS uncertainty handling, no real-world geospatial oracle, no vehicle hazard analysis, no safety case, and no independent safety verification. Offline synthetic scenario and service fault-injection experiments are not vehicle safety evidence. The detailed assessment is in [docs/ACADEMIC_AUDIT.md](docs/ACADEMIC_AUDIT.md).

## Development and contribution

Use the focused CI dependency set for repository work:

```bash
python -m pip install -r requirements-ci.txt
PYTHONPATH=. pytest tests --ignore=tests/benchmarks
```

Before opening a change, run tests, build the distribution if package metadata changes, and avoid adding unmeasured capability claims. See [CONTRIBUTING.md](CONTRIBUTING.md), [docs/development.md](docs/development.md), and the open [production-readiness audit](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/issues/14).

## Security

Report suspected credential exposure privately to the repository owner; do not post secrets in a public issue. CI runs formatting, type, and Bandit checks. Dependency, secret, container, and deployment controls still require periodic independent review before any broader use.

## License

This project is released under the [MIT License](LICENSE).


---

## Ownership, promotion, and operational lifecycle

**Accountable owner:** [Corey Leath](https://github.com/CoreyLeath-code) maintains this portfolio repository. Contributions and operational changes should be traceable through GitHub issues, pull requests, review, and a versioned release record.

**Evidence boundary:** this repository documents a reproducible engineering project. It must not be interpreted as a claim of a continuously operated production service, live customer deployment, or managed staging environment unless that evidence is explicitly linked here.

| Lifecycle stage | Ownership and control | Promotion evidence |
|---|---|---|
| **Develop** | The change owner works in an isolated branch or local environment, uses example configuration rather than secrets, and updates tests and documentation with the code. | Local validation plus the repository's automated checks where configured. |
| **Stage** | The maintainer validates the deployable artifact and environment-specific configuration before a production promotion. | No always-on hosted staging environment is asserted by this README; staging must use non-production credentials/data and record validation results. |
| **Produce** | The maintainer approves a versioned release only after required checks, security review, and rollback expectations have been evaluated. | A Git tag, release notes, immutable artifact or image digest where applicable, and a documented rollback target. |
| **Monitor** | The maintainer owns service health, error, latency, data/model-quality, and security signals appropriate to the project. | Logs, metrics, dashboards, alerts, and an incident record where an operational deployment exists. |

### Operating expectations

- Treat configuration, credentials, datasets, model artifacts, and infrastructure state as environment-specific; do not commit secrets or production data.
- Block promotion when automated validation, dependency/security checks, or release evidence is incomplete.
- Record material incidents, remediation, and follow-up work in GitHub so ownership survives handoffs.
- Reassess this lifecycle when the project gains a real hosted environment, service-level objective, on-call rotation, or regulated-use case.

*Lifecycle statement added during the portfolio L6 audit on 2026-11-11.*
