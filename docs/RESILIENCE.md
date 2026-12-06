# Phase 9B — Local failure and recovery experiments

The dedicated CI workflow creates a fresh, isolated Kafka 3.9.1 broker
and protected CPU API container with loopback-only ports. The tests are
opt-in, verify a disposable-container label before issuing Docker kill
or start commands, use independent synthetic credentials and data,
and remove both containers after the experiment. No cloud resources
or live vehicle data are used.

## Kafka interruption and journal replay

Publish two distinct events and commit the first offset. Persist the
second event but inject a failure before its offset commit. Verify that
the durable SQLite journal contains both events and the real committed
offset is still 1. Kill the broker, assert a publish fails without a
successful acknowledgement using a fresh client without cached metadata or
buffered sends, restart the same container, and publish a
duplicate of the pending event plus a new event. Reopen the journal
and consume from the committed group offset. Require exact payload and
ID equality with the three expected events and final offset 4.

The failure between the durable write and commit is explicitly injected;
it is not a claim that the broker crash itself occurs at that exact
instruction. The consumer is restarted by the experiment, not an
automatic supervision system. Broker recovery time is measured from
the restart command to acknowledged publication; replay recovery also
includes catch-up and journal verification. Initial local budgets are
120 and 150 seconds respectively. This single-broker, single-journal
test does not establish distributed exactly-once processing or
multi-broker high availability.

## API crash under traffic

Four concurrent closed-loop workers continuously submit valid protected
synthetic requests. Confirm baseline success, kill the container,
require at least eight failed requests during the outage, restart the
same container, and require a tail of 20 successful completed requests
within a 60-second recovery budget. A further stable post-recovery
sample must be entirely successful, including in-flight requests drained
before the final assertion. Record every attempt with its start
phase, completion timestamp, status and latency. The reported recovery
time is time from the restart command to an observed successful tail,
not a production RTO or SLA. The single-instance outage intentionally
causes errors; zero downtime is not claimed.

Both reports are written in finally blocks, including partial evidence
if an assertion fails. CI uploads JSON evidence and source commit.
Failures remain release-blocking. The harness does not measure live
EKS failover, data replication, sustained soak behavior, coordinated
Kafka/API integration (the HTTP API is independent of the journal),
or real vehicle safety. No measurements are claimed before CI executes.
