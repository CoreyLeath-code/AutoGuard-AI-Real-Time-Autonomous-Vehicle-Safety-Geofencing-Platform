# Phase 2A — versioned synthetic telemetry and local replay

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

Provision topic `vehicle_telemetry_v1` before running if auto-creation is disabled.
This versioned topic deliberately does not consume the incompatible legacy payloads.
Use one consumer and one persistent local journal for this experiment; do not use
multiple independent journals as a global deduplication store.

## Delivery contract

- UUID event identity, timezone-aware timestamp, bounded coordinates and explicit m/s.
- Producer waits for acknowledgement; transport failures propagate.
- Consumer validates, inserts atomically into SQLite, then commits the next offset
  for the processed partition. A failed commit can cause replay; a repeated event
  with identical content is a no-op. Conflicting IDs are rejected.
- Invalid input or persistence errors stop processing without acknowledging that
  record. Operator intervention is needed; DLQ handling is not implemented.
- Do not store real vehicle data. Keep the local database outside version control.

## Evidence and limits

`PYTHONPATH=. pytest tests/test_telemetry_streaming.py` tests the local delivery
contract with mocked broker acknowledgements and a real temporary SQLite database.
It does not exercise a real Kafka broker, demonstrate multi-host consistency,
or establish measured throughput, distributed exactly-once processing, or safety.
Broker integration, shared storage, bounded retention, dead-letter handling and
API integration remain follow-up work.
