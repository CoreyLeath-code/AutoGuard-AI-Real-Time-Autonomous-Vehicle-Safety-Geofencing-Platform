# Versioned synthetic telemetry, local replay and quarantine

This is a simulation-only developer workflow. It is not connected to vehicle hardware,
the HTTP prediction API, or a validated perception system.

## Run with an existing development Kafka broker

```bash
python -m pip install ".[streaming]"
export KAFKA_BOOTSTRAP_SERVERS=localhost:9092
export TELEMETRY_JOURNAL=telemetry.sqlite3
python -m libs.streaming.kafka_consumer
# Separate terminal, same broker:
python -m libs.streaming.kafka_producer
```

Provision topics `vehicle_telemetry_v1` and `vehicle_telemetry_v1_rejected` before running if auto-creation is disabled.
This versioned topic deliberately does not consume the incompatible legacy payloads.
Use one consumer and one persistent local journal for this experiment; do not use
multiple independent journals as a global deduplication store.

## Delivery contract

- UUID event identity, timezone-aware timestamp, bounded coordinates and explicit m/s.
- Producer waits for acknowledgement; transport failures propagate.
- Consumer validates, inserts atomically into SQLite, then commits the next offset
  for the processed partition. A failed commit can cause replay; a repeated event
  with identical content is a no-op. Conflicting IDs are rejected.
- Invalid schemas and conflicting IDs publish a metadata-only rejection to the
  rejection topic before the source offset is committed. Rejections can repeat if
  the offset commit fails; use the source topic/partition/offset key to deduplicate.
- Storage, broker and quarantine publishing failures propagate without committing
  the affected source record. No raw rejected payload is copied.
- Do not store real vehicle data. Keep the local database outside version control.

## Evidence and limits

`PYTHONPATH=. pytest tests/test_telemetry_streaming.py` tests the local delivery
contract with mocked broker acknowledgements and a real temporary SQLite database.
The opt-in broker test in `tests/integration/test_kafka_delivery.py` requires a fresh,
isolated Kafka broker; the Kafka integration workflow provisions one and runs it.
Set `AUTOGUARD_KAFKA_TEST_BOOTSTRAP=localhost:9092` to reproduce locally against
an empty disposable broker. The test checks actual offset commits, duplicate
persistence and quarantine metadata. It does not establish multi-host consistency,
measured throughput, distributed exactly-once processing, or safety. The separate [resilience experiment](RESILIENCE.md) exercises broker outage/restart and durable replay. Shared storage, bounded retention and API integration remain follow-ups.
