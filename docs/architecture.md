# Architecture — AutoGuard-AI

This repository is a simulation and systems-engineering prototype, not
an autonomous driving system. The verified HTTP path, telemetry journal,
research models, native geometry experiments and infrastructure contracts
are distinct components. The diagrams deliberately do not imply integration
that has not been exercised.

## Runtime HTTP path

```mermaid
flowchart LR
    C[Synthetic client] --> B[Bounded request body]
    B --> V[Schema validation and service role check]
    V --> P[Per-process admission and prediction handler]
    P --> G[Thread-offloaded Python radius predicate]
    G --> R[Boolean result and handler latency]
    P --> M[Bounded Prometheus HTTP metrics]
    P --> L[Structured logs and optional OTel spans]
    M --> S[Prometheus]
    S --> D[Grafana]
    L --> O[Local OTLP collector]
```

The FastAPI process evaluates a configured spherical radius without calling
an external maps service. Protected mode separates prediction and monitoring
credentials. The API has body-size and read-time limits, sanitized validation
and errors, and health endpoints. Authentication is shared-service
credential based, not centralized OIDC or user-level tenancy. HTTP
prediction does not invoke the neural models, native CUDA backend,
supervisor, Kafka consumer or SQLite journal.

## Independent telemetry research path

```mermaid
flowchart LR
    A[Synthetic producer] --> K[Kafka vehicle_telemetry_v1]
    K --> C[Manual-commit consumer]
    C --> V{Valid schema and ID}
    V -->|Valid| J[SQLite event ID primary key]
    V -->|Permanent rejection| Q[Metadata-only quarantine topic]
    J --> O[Commit next partition offset]
    Q --> O
    C -->|Transient error| X[Propagate without acknowledgement]
```

The single-host journal is idempotent for identical events and rejects
conflicting reuse of an ID. Persistence happens before offset commit.
Kafka delivery is at least once, not distributed exactly once.
Quarantine can repeat if its source commit fails. The API is not wired
to this stream. See [streaming contract](telemetry-streaming.md).

## Research and verification tracks

| Track | Implemented verification | Boundary |
|---|---|---|
| ML | Seeded logistic baseline, CNN/LSTM/ViT training and checkpoint reload | Synthetic patterns only |
| Simulation | Prescribed radius trajectories, position uncertainty and telemetry faults | Not a vehicle dynamics or hazard-validation simulator |
| Native geometry | C++ CPU parity and benchmark, optional CUDA radius and polygon code | GPU execution not verified; polygon is not the HTTP geofence |
| Other prototypes | Supervisor rules, dashboard, gRPC, Redis helpers, reinforcement learning and data pipelines | Not exercised as one end-to-end service |

## Deployment model

```mermaid
flowchart TD
    GH[Reviewed source and CI] --> IMG[Local CPU image]
    IMG --> KIND[Disposable kind cluster]
    KIND --> H[Protected Helm deployment]
    H --> P1[API replicas]
    MS[Local metrics-server] --> HPA[HPA]
    HPA --> H
    GH --> TF[Terraform mock plans]
    TF -. target only .-> EKS[Private EKS and managed workers]
    TF -. target only .-> ECR[Immutable ECR]
```

The disposable cluster verifies install, live resource metrics, rolling
upgrade and rollback with CPU images. The AWS topology is a configuration
contract, not a running environment. NetworkPolicy enforcement, real
ingress/TLS, live EKS, image promotion from GHCR to ECR and load-driven
autoscaling require further validation. See [deployment](CLOUD_DEPLOYMENT.md)
and the [evidence register](ENGINEERING_EVIDENCE.md).

## Operational boundaries

Do not use these components for braking, vehicle actuation, safety-critical
decisions or real-world perception claims. Read the
[verification scope](VERIFICATION_SCOPE.md),
[decision records](DECISIONS.md), and [operational runbooks](OPERATIONS.md)
before changing the architecture or promoting an artifact.
