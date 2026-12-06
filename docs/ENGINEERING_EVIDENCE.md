# Engineering evidence register — roadmap closeout

Snapshot of observed GitHub Actions results for the specific changes
below, recorded December 6, 2026. Results are historical, not guarantees
for the current HEAD or released package. Workflow artifacts can expire;
the linked PRs and run logs identify the provenance. New changes require
fresh checks, including expected dedicated workflows, rather than only
a green badge. CodeRabbit neutral is informational, not a passing test.

## Verified baseline

PR [#62](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/62), tested head
`3356acfdf8f86f414756419b5eb467184ffad6e1`, merged as
`e3eb3c03414de9c6396b17f8882273ae3868bd50`: 14 workflows successful,
190 core tests passed, 22 skipped, one warning, 91.76% coverage (85%
required). The skipped opt-in or optional paths are not part of the
core coverage claim. Core run [47713737966](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47713737966).
The dedicated [resilience run](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47713738007)
passed both experiments (219 warnings). API stable recovery was 0.6833 s
after restart, 0.8829 s from kill initiation, and all 21 post-recovery
requests in the recorded evidence succeeded. The final assertion race
identified by review is corrected in Phase 10; new validation is required.
The Kafka test verified the final committed offset 4 and exact expected
three journal IDs/payloads, no duplicate rows. No Kafka recovery time is
quoted here without inspecting its generated JSON artifact.
[Resilience artifact](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47713738007/artifacts/16013513853).

## HTTP benchmark snapshot

PR [#61](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/61), tested head
`a24ed137de9974108df5be21dd02683f3ec8788f`, dedicated
[run 47712592652](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47712592652),
[raw evidence](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47712592652/artifacts/16013772948).
Each stage: 512 requests, no failed responses; 20 warm-up requests excluded.
Container limit two CPUs and 1 GiB, tracing disabled, synthetic protected
loopback HTTP, closed-loop traffic. Latencies are nearest-rank successful
request durations; throughput is successful requests per wall-clock second.

| Concurrency | Success/s | p50 ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|
| 1 | 468.00 | 2.08 | 2.56 | 2.81 |
| 8 | 570.99 | 8.49 | 25.97 | 67.42 |
| 32 | 429.06 | 39.33 | 190.58 | 355.39 |

Highest before/after RSS snapshot was 55,574,528 bytes (~53.0 MiB).
The high-concurrency stage had worse tail latency and lower throughput
than concurrency 8 in this run. No relative speedup, peak-memory or
production capacity claim follows. All initial absolute budgets passed.

## Roadmap disposition

| Phase | Evidence | Remaining boundary |
|---|---|---|
| 1 — deterministic radius API | [#44](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/44) | General polygon/index and API GPS uncertainty not delivered |
| 2 — versioned streaming and quarantine | [#45](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/45), [#46](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/46) | No distributed journal or API integration |
| 3 — synthetic ML | [#47](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/47)–[#49](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/49) | Real datasets and independent model validation absent |
| 4 — offline scenarios | [#50](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/50), [#51](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/51) | No vehicle dynamics or CARLA verification |
| 5 — optional native backends | [#52](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/52), [#53](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/53) | CPU parity verified; GPU execution not verified |
| 6 — SRE and tracing | [#54](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/54), [#55](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/55) | No measured 30-day SLO, durable traces or paging |
| 7 — protected API | [#56](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/56), [#57](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/57) | No centralized identity, distributed rate limits or verified cloud TLS |
| 8 — cloud contracts and local Kubernetes | [#58](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/58)–[#60](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/60) | No live EKS, real ingress or load-driven HPA scaling |
| 9 — performance and recovery | [#61](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/61), [#62](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/62) | No production load, multi-host failover or backup restore |
| 10 — engineering ownership | [#63](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/63) | Production operations and safety remain outside scope |

The [Kubernetes run](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47711409379)
on PR #60 confirmed install, HPA CPU/memory metrics, upgrade, failed-image
atomic recovery and explicit rollback. [Evidence artifact](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47711409379/artifacts/16013706870).
No cloud resources were created.

## Promotion checklist and residual risks

- Verify every expected PR workflow and reviewed HEAD, including local
  Kubernetes, HTTP performance, resilience, model and native CPU evidence;
  verify no blocking reviews, unresolved release-critical findings or stale
  base. Recheck main after merge.
- Distinguish core coverage from opt-in integration and GPU results;
  explicitly list skipped checks and warnings.
- Use a reviewed immutable artifact, verify build provenance, dependency
  audit and container scan; publish release notes only for a confirmed tag.
  A merged PR is not a new release or production deployment.
- Resolve provider locking, private runner connectivity, real image
  promotion, IAM, backup/restore, network policy and centralized identity
  before broader deployment. Keep old historical audits dated.
- Treat safety certification, actuator control, real-time deadlines and
  production SLAs as outside the verified scope.

Portfolio assessment: this repository demonstrates senior-oriented
engineering practices across testing, service design, delivery,
observability, security and reliability. It cannot verify a person's
employment history or senior/staff level, production ownership at scale,
or vehicle safety. See [operations](OPERATIONS.md) and
[decision records](DECISIONS.md) for trade-offs and handoff.

## Phase 10 closeout

PR [#63](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/pull/63), tested head
`8980a131cf409d5383761e6c115c04dfa69463fe`, merged as
`05f44bb849c85c6f0280ee1cc8a75b8ecae01c4a`. All 14 PR workflows passed;
[core run](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47714865040): 192 passed,
22 skipped, one warning, 91.76% coverage. The corrected
[resilience run](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47714864942)
passed both tests, including all 20 post-recovery requests after draining
workers. Stable recovery 1.3470 s after restart, 1.4818 s from kill initiation.
[Evidence artifact](https://github.com/CoreyLeath-code/AutoGuard-AI-Real-Time-Autonomous-Vehicle-Safety-Geofencing-Platform/actions/runs/47714864942/artifacts/16015310549).
The ten scoped roadmap phases have merged. This is not a production-readiness
percentage, new release, or safety certification.
