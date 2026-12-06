# v0.2.0 candidate — roadmap closeout

Status: prepared for review; no new tag or GitHub release created by this
change. The latest observed published release before preparation was
v0.1.2 (November 11, 2026). The package metadata previously remained
0.1.0. Version 0.2.0 is a proposed minor pre-1.0 release, reflecting
substantial research and engineering changes, not a compatibility or
production guarantee.

## Proposed release notes

- Deterministic radius geofence API and bounded synthetic scenario tests.
- Versioned Kafka telemetry, single-host durable replay and quarantine.
- Reproducible synthetic logistic, CNN, LSTM and ViT experiments.
- C++ CPU batch geometry and optional unverified CUDA research code.
- Prometheus/Grafana, optional OpenTelemetry, protected service roles and
  request limits.
- Private EKS/ECR infrastructure contracts, mocked plans, real local
  Kubernetes installation, HPA metrics, upgrade and rollback checks.
- Measured protected HTTP load, raw latency/throughput evidence and
  isolated Kafka/API failure recovery experiments.
- Architecture decisions, operations, ownership and evidence register.

See [engineering evidence](ENGINEERING_EVIDENCE.md) for exact historical
commit/run results, warnings, skipped paths and remaining boundaries.
The ten scoped roadmap phases have merged; final candidate validation
must still pass.

## Release candidate checks

The candidate workflow builds the wheel/source distribution, checks
metadata, installs the wheel into a separate environment, verifies
installed package and API versions, builds both CPU API and dashboard
images and checks their startup on loopback. It does not publish images
or packages. API image tests now use the canonical root Dockerfile with
Python 3.11 and the same observability extra used by the validated local
monitoring image. The compatibility Dockerfile is kept identical by a
test. Dashboard uses Python 3.11 and quoted bounded dependencies.
The legacy CUDA Dockerfile remains separate and is not validated.
Tag workflows reject a tag that does not match package metadata. Container
publish uses version tags rather than updating the mutable latest alias.
Version tags are not a registry immutability guarantee; use verified digests.

## Promotion checklist

1. Require every expected check on the candidate PR, including the
   candidate build and dedicated resilience, Kubernetes and load checks.
2. Merge only after validation and review; verify exact resulting main SHA
   and all expected main workflows, including container and SBOM checks.
3. Inspect scan output and resolve release-blocking findings; the existing
   Trivy workflow is report-only (exit-code 0), not a vulnerability gate.
   Dependency audits cover only their tested environments. Dependency and
   base-image digest locking and independent review remain outstanding.
4. Review release notes and confirm that v0.2.0 is unused. Only after an
   explicit release decision, create the tag on the reviewed commit.
5. Verify tag-triggered release and container publish workflows separately,
   inspect the actual wheel/source artifacts, checksums, provenance and
   image digests. A tag or successful candidate check alone is not evidence
   of successful publication. No PyPI publication is configured here.
6. Keep previous reviewed digest available for rollback; do not deploy to
   AWS without the independent approval and network/state prerequisites in
   [cloud deployment](CLOUD_DEPLOYMENT.md).

This candidate remains simulation-only. Real AWS, GPU parity, distributed
storage, backup restore, real-world model validation, network policy and
TLS enforcement, and vehicle safety are not established. See
[operations](OPERATIONS.md) for maintenance responsibilities.
