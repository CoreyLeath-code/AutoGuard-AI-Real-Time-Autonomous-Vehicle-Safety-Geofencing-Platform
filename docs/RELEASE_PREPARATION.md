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
3. Require both API and dashboard container security jobs to pass. Full
   Trivy JSON reports are retained, and a separate policy step blocks every
   critical finding and every high-severity finding with an available fix.
   Unfixed high findings remain visible and require explicit review before
   release approval. The tag-triggered container publisher scans the exact
   built images before pushing either one. Dependency audits cover only
   their tested environments. Digest locking and independent review remain
   outstanding.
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

## Container remediation before publication

The post-merge PR #64 API scan reported 237 OS findings (54 high, no
critical) and 10 Python findings (two high, no critical). These counts
are scanner entries, not necessarily unique CVEs. Available fixes included
OpenSSL, zstd, and packaging components. The candidate images now refresh
Debian packages and update pip, setuptools, wheel and jaraco.context to
fixed-version floors indicated by the scan or newer maintained versions.
See the [original post-merge check](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/commit/b38acf0dccea5db1de0395d986f4fd6494c01881/checks) (Trivy job 146295147749).
No claim of zero vulnerabilities is made until fresh reports are inspected.
Vendor-unfixed entries (including util-linux and ncurses in the old report)
are not declared fixed merely because the release policy allows review.
Do not publish the tag without separate approval and review of residual risk.

The first remediation scan found that installed setuptools had upgraded to
84.2.1, but a separate setuptools 70.3.0 entry (CVE-2025-47273) remained
in both images. The bundled ensurepip bootstrap module is unnecessary
for these prebuilt runtime images and is removed in full, including its
embedded wheels, after installation; patched pip remains installed for
runtime inventory. This disables pip bootstrapping and normal venv creation
with pip inside the image; use a builder environment instead. Fresh scans
must confirm the residual entry is gone. The initial API scan after updates
reported 198 findings, 48 high (one fixable), with no critical findings;
remaining vendor-unfixed high findings still require explicit review.
