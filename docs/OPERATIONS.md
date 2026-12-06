# Operational runbooks and ownership

Accountable repository maintainer: [Corey Leath](https://github.com/CoreyLeath-code).
The responsibilities below describe a proposed operating process for
research deployments, not a staffed on-call service or contracted SLA.
Only an authorized operator may act against a real environment. Do not
run destructive resilience tests on shared or production systems.

## Triage and incident management

| Severity | Example in the research environment | Action |
|---|---|---|
| SEV-1 | Suspected credential exposure, unexpected public access, data-integrity failure | Stop exposure/ingestion, preserve evidence, notify maintainer immediately |
| SEV-2 | Sustained failed predictions, broker unavailable, failed rollout | Halt promotion, diagnose and restore known-good configuration |
| SEV-3 | Slow requests, isolated test regression, dashboard issue | Record issue, reproduce, prioritize corrective PR |

Capture UTC timestamps, source commit, image digest, environment,
symptoms, affected endpoints, trace/request IDs and redacted evidence.
Use a private security report for credentials or vulnerabilities.
Record decisions, mitigation, verification and accountable follow-up.
Do not post raw telemetry, bearer tokens, secret manifests or kubeconfigs.

## API errors, latency or missing metrics

1. Verify target environment and authorization. Check /health/live and
   /health/ready; distinguish an unavailable process from failing predictions.
2. Inspect bounded route/status metrics and successful latency quantiles,
   request volume, CPU/RSS and recent rollout history. No samples means
   unknown, not healthy. See [SLI definitions](OBSERVABILITY_SRE.md).
3. Check configuration, mounted digest files and role separation. For
   401/403 investigate credentials; for 429 inspect per-process admission;
   413/415/422 indicate request contract issues. Do not loosen controls
   simply to restore traffic. For 502/5xx inspect correlated redacted logs.
4. Revert a confirmed bad change to the last known-good image/configuration
   using the deployment runbook. Confirm readiness, protected prediction,
   monitoring authorization and new metrics before declaring recovery.
5. Preserve failed and successful measurements and open a follow-up PR.

## Deployment or rollback

Use the private cluster access and protected image requirements in
[CLOUD_DEPLOYMENT.md](CLOUD_DEPLOYMENT.md). The following read-only
commands use an explicitly selected, authorized context:

```bash
kubectl config current-context
kubectl -n autoguard get deploy,pods,hpa,svc,endpointslices
kubectl -n autoguard rollout status deployment/autoguard --timeout=120s
helm history autoguard -n autoguard
```

Compare the intended image digest, ready replicas, observed generation,
service endpoints and HPA metrics. Halt if image or target does not match.
The manual workflow uses atomic upgrades; if recovery requires an explicit
rollback, the operator reviews the known-good Helm revision and confirms
the target before running `helm rollback autoguard REVISION -n autoguard
--wait --timeout 5m` (replace REVISION with the reviewed number).
Revalidate authentication, readiness and synthetic predictions after the
rollback. A Helm revision does not restore external data or secrets.
The kind test uses a disposable cluster and does not prove continuous
service availability.

## Kafka outage, journal replay and disaster recovery

Pause the consumer or producer if errors indicate uncertain integrity.
Record group and partition offsets, journal location, broker status and
last acknowledged event identity. Preserve the SQLite database; never
delete it or reset offsets to make tests green. Restore the broker or
approved replacement, verify topics and offsets, reopen the same journal,
and resume from the durable group offset with auto-commit off. A repeated
identical ID is a no-op; a conflict goes to metadata-only quarantine.
Reconcile expected IDs and payloads; a failed publication acknowledgement
does not necessarily prove a record was never appended.

For backup, quiesce the single writer or use SQLite's supported backup
API to an access-controlled destination outside the repository. Record
associated Kafka partition offsets and commit/backup times; protect
broker retention and credentials separately. Validate a restored copy
in an isolated environment before any restart. An independently restored
database and offset can be inconsistent: if the offset is ahead of the
journal, stop and recover missing records from retained broker data with
an explicitly reviewed rewind. Never assume RPO zero. If retained records
or a consistent backup are unavailable, report potential loss and do
not claim successful recovery. The tested same-container restart and
same-journal replay are not a backup restore or multi-host disaster
recovery exercise. Cloud RTO/RPO remain undefined.

## Credential incident

Restrict exposure, revoke affected clients, generate independent new
high-entropy tokens outside source control, mount only their digests,
restart protected replicas and verify old credentials fail and new
roles work. See [API security](API_SECURITY.md) for the rotation contract.
Review logs and repository history privately; never include secrets in
the incident report. Rotation requires coordination and may interrupt
clients; do not advertise seamless rotation.

## Incident record template

- Incident ID, severity, UTC start/detection/recovery, environment, owner.
- Observed impact and evidence links (redacted); hypotheses versus facts.
- Timeline, mitigation, rollback revision and verification results.
- Recovery measurement definition and unresolved data-integrity risk.
- Root cause, corrective PR, regression test, follow-up owner and due date.

## Cost and capacity review before AWS

The Terraform default is two CPU nodes, maximum four, plus EKS and ECR.
Estimate monthly charges using the approved region's current pricing:
cluster hourly rate times running hours; worker instance rate times
node-hours; EBS volume size and I/O; NAT gateways/VPC endpoints and data
processing; registry storage; log ingestion/retention; network transfer;
load balancer and any monitoring services. Include idle, expected and
maximum-node scenarios. No actual price quote or cloud bill is available.
Before apply: configure remote state and locking, provider lockfile,
IAM and private connectivity, approved budget/alerts, retention limits,
resource tags and a reviewed teardown plan. Confirm owners and billing
authority; cost alerts are not hard spending caps.

See [cloud deployment](CLOUD_DEPLOYMENT.md) for additional blockers.
