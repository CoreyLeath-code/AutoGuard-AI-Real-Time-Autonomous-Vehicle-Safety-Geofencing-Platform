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
embedded wheels, after installation. The subsequent API report still
identified setuptools 70.3.0 as an SBOM-analyzed component, with no file
path, while filesystem metadata identified installed setuptools 84.2.1.
See [full scan artifact](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47718594561/artifacts/16016423006).
Remove the unused installer and build packages themselves (pip, setuptools
and wheel) after application installation, check dependencies before
removing pip, and verify that the modules cannot be imported. Do not edit
SBOM contents or ignore the CVE. Runtime inventory uses importlib.metadata
instead of pip freeze. These are prebuilt runtime images; use a builder
environment for package installation or virtual environments. Fresh scans
must confirm the residual entry is gone.

The preceding API report recorded 198 findings: no critical, 48 high
including one fixable setuptools entry and 47 vendor-unfixed entries
representing 11 distinct high-severity CVEs. The latter affect util-linux,
ncurses, SQLite, systemd, ACL and Perl. Nonroot runtime and the Helm
capability restrictions reduce exposure but are not proof of
non-exploitability; SQLite is used by research components. Do not process
untrusted databases, grant elevated container privileges or expose this
research system to untrusted networks. Reassess the exact fresh reports
for both images and obtain explicit approval of remaining risk before
publication. No vendor-unfixed issue has been suppressed or marked fixed.
