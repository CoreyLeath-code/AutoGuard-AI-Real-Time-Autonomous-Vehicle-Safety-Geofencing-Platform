# Architecture decision records

These records document the decisions embodied in the merged roadmap.
They are a retrospective record, not a claim of an independent
architecture board or production approval.

## ADR-001 — Deterministic offline radius API

Status: accepted for research. Context: external geocoding and an
administrative-place string do not provide a reproducible radius predicate.
Decision: use configured centre/radius and the Python Haversine calculation
behind the HTTP handler. Alternative: hosted geospatial service or a
polygon/spatial-index engine. Consequence: reproducible tests and no external
map dependency, but spherical-radius-only semantics; uncertainty-aware
simulation remains separate. Revisit when polygon data, accuracy
requirements and independent geometry verification are available.
Evidence: [architecture](architecture.md), [scenario verification](SCENARIO_VERIFICATION.md).

## ADR-002 — Persist before acknowledge

Status: accepted for single-host synthetic telemetry. Context: an offset
commit can fail after a durable write. Decision: SQLite event-ID primary key,
exact-payload duplicate handling, per-partition explicit offset commit,
metadata-only quarantine for permanent invalid input. Alternative:
commit before persistence (risks loss) or a distributed transactional
store (larger operational scope). Consequence: replay is safe for identical
events in one journal; conflicting IDs reject, quarantine can repeat,
no global exactly-once guarantee. Revisit for multi-consumer shared state.
Evidence: [streaming](telemetry-streaming.md), [resilience](RESILIENCE.md).

## ADR-003 — Independent synthetic model evidence

Status: accepted for research. Context: no validated real-world dataset or
vehicle safety authorization. Decision: seeded training/holdout experiments
and checkpoint verification rather than real-world inference claims.
Alternative: integrated unvalidated neural inference; rejected for this
scope. Consequence: repeatable learning demonstrations, no performance
claim on actual driving or fatigue. Revisit with lawful representative
datasets, evaluation protocol and independent safety review.
Evidence: [baseline](MODEL_CARD_SYNTHETIC_BASELINE.md),
[neural models](MODEL_CARD_NEURAL_RESEARCH.md).

## ADR-004 — CPU baseline, optional native acceleration

Status: accepted. Context: ordinary CI cannot assume GPUs. Decision:
keep core API CPU installable, test native C++ batch parity, expose CUDA
as a separate opt-in research path. Alternative: mandatory GPU runtime.
Consequence: accessible CPU reproducibility; GPU correctness and speedup
are unverified until hardware execution. Revisit after hardware parity
and profiling on representative inputs.
Evidence: [CPU](NATIVE_RADIUS_RESEARCH.md), [CUDA](CUDA_RESEARCH.md).

## ADR-005 — Bounded telemetry and separate service credentials

Status: accepted for isolated deployments. Context: uncontrolled labels,
credential exposure and unbounded requests compromise observability and
resource use. Decision: bounded metrics, optional OTel, role-separated
hashed bearer tokens, local-mode isolation, request limits and sanitized
errors. Alternative: anonymous exposed API or full identity-provider
integration. Consequence: lower implementation burden but per-process
limits, no OIDC, no distributed tenant controls. Revisit before external
deployment. Evidence: [security](API_SECURITY.md),
[observability](OBSERVABILITY_SRE.md).

## ADR-006 — Infrastructure contracts before cloud provisioning

Status: accepted. Context: cost and security risks of provisioning without
verified access, budget, state management and network design. Decision:
private EKS/ECR Terraform mock plans plus real disposable kind rollout
tests; immutable image digest and atomic Helm promotion contract.
Alternative: immediate AWS deployment. Consequence: concrete local
deployment evidence but no live AWS availability or validated ingress.
Revisit after approved budget, IAM, networking and state controls.
Evidence: [cloud](CLOUD_DEPLOYMENT.md).

## ADR-007 — Measure before promising

Status: accepted. Context: synthetic data and shared runners do not
justify real-world capacity or SLA claims. Decision: closed-loop HTTP
benchmark with raw samples and broad absolute budgets, plus controlled
local crash/replay experiments. Alternative: extrapolating microbenchmarks
into production throughput or promising zero downtime. Consequence:
useful reproducible local evidence, limited external validity. Revisit
with repeated controlled-host baselines, open-loop loads and multi-replica
failover. Evidence: [performance](HTTP_PERFORMANCE.md),
[recovery](RESILIENCE.md), [evidence register](ENGINEERING_EVIDENCE.md).
